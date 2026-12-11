"""Render the RCS card images from VW press photos (media.vw.com) + catalog.json.

python build_cards.py <downloads_dir> <out_dir>

Design ("bold showroom"): a dark studio with a lit, glossy floor; the car stands in a spotlight with
its reflection, model name and price set large in white. The paint name is a quiet detail. One family (Barlow Semi Condensed, OFL, bundled in ../fonts).
Sizes follow Google RCS card geometry: the phone zooms and centre-crops media to the card box,
so every canvas matches its box and keeps content inside the crop-safe area.
  - carousel card  MEDIUM width (296dp) x MEDIUM (168dp) -> 1184 x 672 (4 px per dp);
    AWS rejects TALL media in carousels
  - standalone card TALL, recommended 3:2                -> 1500 x 1000; narrow phones crop the
    sides, so content stays inside the central SAFE_W.
Minimum type size ~44 px (about 12pt on the phone).
"""
import colorsys
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
MODELS = CATALOG["models"]
FONTS = ROOT / "fonts"

STD_W, STD_H = 1500, 1000
SAFE_W = 1110                      # central width that survives a ~1.1:1 crop
SAFE_X0 = (STD_W - SAFE_W) // 2


def font(size, weight="SemiBold"):
    return ImageFont.truetype(str(FONTS / f"BarlowSemiCondensed-{weight}.ttf"), size)


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def tone(hexv, light, sat_scale=1.0):
    """Same hue as the paint at a chosen lightness (0-1)."""
    r, g, b = (c / 255 for c in hex_rgb(hexv))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb(h, light, min(1, s * sat_scale))
    return tuple(round(c * 255) for c in (r, g, b))


def palette(key):
    p = MODELS[key]["paint_hex"]
    return {"tint": tone(p, 0.90, 0.75), "floor": tone(p, 0.82, 0.7), "deep": tone(p, 0.20, 0.9),
            "paint": hex_rgb(p)}


def cutout(name, max_w, max_h):
    """Press 'jelly' PNG -> car only. The PNGs carry a baked grey ground shadow with a hard edge;
    drop semi-transparent near-grey pixels in the bottom band, then trim and fit."""
    im = Image.open(SRC / name).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    w, h = im.size
    px = im.load()
    for y in range(int(h * 0.72), h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 250 and max(r, g, b) - min(r, g, b) < 24:
                px[x, y] = (r, g, b, 0)
    solid = im.getchannel("A").point(lambda a: 255 if a > 200 else 0)   # ignore faint leftovers
    im = im.crop(solid.getbbox())
    im.thumbnail((max_w, max_h), Image.LANCZOS)
    return im


def place_car(canvas, car, cx, ground_y, color=(0, 0, 0)):
    """Contact shadow: a tight dark core plus a wide soft spread, so the car sits on the floor."""
    x, y = int(cx - car.width / 2), int(ground_y - car.height)
    for spread, alpha, blur in ((0.98, 70, 26), (0.84, 120, 9)):
        sw, sh = int(car.width * spread), max(10, car.height // 14)
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - sw / 2, ground_y - sh / 2, cx + sw / 2, ground_y + sh / 2],
                                      fill=color + (alpha,))
        canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))
    canvas.alpha_composite(car, (x, y))


def backdrop(w, h, pal, horizon):
    """Paint tint above the horizon, a slightly deeper floor below it, soft transition."""
    c = Image.new("RGBA", (w, h), pal["tint"] + (255,))
    d = ImageDraw.Draw(c)
    band = 140
    for i in range(h - horizon + band):
        y = horizon - band + i
        t = min(1, i / band)
        col = tuple(int(a + (b - a) * t) for a, b in zip(pal["tint"], pal["floor"]))
        d.line([(0, y), (w, y)], fill=col + (255,))
    return c


STUDIO_TOP, STUDIO_MID, FLOOR_LIT, FLOOR_DARK = (20, 22, 25), (44, 48, 53), (78, 83, 89), (16, 18, 20)
WHITE, SOFT = (245, 246, 247), (170, 177, 184)


def studio(w, h, horizon, spot_x=None):
    """Charcoal wall with a soft spotlight, glossy floor that is brightest at the horizon."""
    c = Image.new("RGBA", (w, h), STUDIO_TOP + (255,))
    d = ImageDraw.Draw(c)
    for y in range(horizon):
        t = (y / horizon) ** 1.6
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(STUDIO_TOP, STUDIO_MID)) + (255,))
    for y in range(horizon, h):
        t = ((y - horizon) / max(1, h - horizon)) ** 0.7
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(FLOOR_LIT, FLOOR_DARK)) + (255,))
    spot = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sx = w / 2 if spot_x is None else spot_x
    ImageDraw.Draw(spot).ellipse([sx - w * 0.42, horizon - h * 0.55, sx + w * 0.42, horizon + h * 0.12],
                                 fill=(255, 255, 255, 34))
    c.alpha_composite(spot.filter(ImageFilter.GaussianBlur(w * 0.08)))
    return c


def place_car_studio(canvas, car, cx, ground_y):
    """Car on a glossy floor: faded mirror reflection, then a tight contact shadow, then the car."""
    x, y = int(cx - car.width / 2), int(ground_y - car.height)
    refl = ImageOps.flip(car)
    fade = Image.new("L", refl.size, 0)
    fd = ImageDraw.Draw(fade)
    depth = int(refl.height * 0.45)
    for i in range(depth):
        fd.line([(0, i), (refl.width, i)], fill=int(70 * (1 - i / depth) ** 2))
    refl.putalpha(ImageChops.multiply(refl.getchannel("A"), fade))
    canvas.alpha_composite(refl, (x, int(ground_y) - 4))
    sw, sh = int(car.width * 0.86), max(10, car.height // 16)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - sw / 2, ground_y - sh / 2, cx + sw / 2, ground_y + sh / 2], fill=(0, 0, 0, 170))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(8)))
    canvas.alpha_composite(car, (x, y))


def text_c(d, cx, y, txt, f, fill):
    d.text((cx - d.textlength(txt, font=f) / 2, y), txt, font=f, fill=fill)


def save(im, name):
    p = OUT / name
    im.convert("RGB").save(p, "JPEG", quality=88, optimize=True, progressive=True)
    print(f"{p.name:28} {im.size[0]}x{im.size[1]} {p.stat().st_size // 1024} KB")


def model_card(key):
    """Carousel card, MEDIUM width x MEDIUM height (296 x 168dp, ~1.76:1)."""
    m, pal = MODELS[key], palette(key)
    W, H = 1184, 672
    c = studio(W, H, horizon=560, spot_x=W * 0.62)
    place_car_studio(c, cutout(m["cut"], 820, 400), W * 0.62, 590)
    d = ImageDraw.Draw(c)
    d.text((60, 40), m["name"], font=font(118, "Bold"), fill=WHITE)
    d.text((64, 176), f"from ${m['msrp']:,}", font=font(58, "Medium"), fill=SOFT)
    # paint name, bottom-left on the floor, with a swatch of the real colour
    d.ellipse([62, 604, 94, 636], fill=pal["paint"] + (255,), outline=(120, 126, 132, 255), width=2)
    d.text((110, 598), m["paint"], font=font(40, "Medium"), fill=SOFT)
    save(c, f"model_{key}.jpg")


def compare_card(a="atlas", b="tiguan"):
    """Both cars on one studio floor; names and prices above, the three deciding specs below."""
    W, H = STD_W, STD_H
    c = studio(W, H, horizon=470)
    col_l, col_r = SAFE_X0 + 255, SAFE_X0 + SAFE_W - 255
    for k, cx in ((a, col_l), (b, col_r)):
        place_car_studio(c, cutout(MODELS[k]["cut"], 470, 260), cx, 500)
    d = ImageDraw.Draw(c)
    for k, cx in ((a, col_l), (b, col_r)):
        text_c(d, cx, 46, MODELS[k]["name"], font(92, "Bold"), WHITE)
        text_c(d, cx, 150, f"from ${MODELS[k]['msrp']:,}", font(52, "Medium"), SOFT)
    rows = [r for r in CATALOG["compare"][f"{a}_{b}"]["rows"] if r[0] in ("Seating", "Max cargo", "Towing")]
    labels = {"Seating": "Seats", "Max cargo": "Cargo", "Towing": "Towing"}
    y = 640
    for label, va, vb in rows:
        va, vb = (v.replace(" lbs", " lb") for v in (va, vb))
        d.line([SAFE_X0 + 20, y - 18, SAFE_X0 + SAFE_W - 20, y - 18], fill=(70, 75, 80), width=2)
        text_c(d, col_l, y, va, font(80, "SemiBold"), WHITE)
        text_c(d, col_r, y, vb, font(80, "SemiBold"), WHITE)
        text_c(d, W / 2, y + 22, labels[label], font(46, "Medium"), SOFT)
        y += 116
    save(c, f"compare_{a}_{b}.jpg")


def wheels_card():
    """Real wheel close-up, full bleed; four sizes along the bottom in white."""
    w = CATALOG["wheels"]
    photo = Image.open(SRC / w["photo"]).convert("RGB")
    pw, ph = photo.size
    bh = int(ph * 0.70)
    bw = int(bh * 1.5)
    cx, cy = int(pw * 0.50), int(ph * 0.62)
    box = [max(0, cx - bw // 2), max(0, cy - bh // 2)]
    box = [min(box[0], pw - bw), min(box[1], ph - bh)]
    hero = photo.crop((box[0], box[1], box[0] + bw, box[1] + bh)).resize((STD_W, STD_H), Image.LANCZOS)
    c = hero.convert("RGBA")
    shade = Image.new("RGBA", (STD_W, 420), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(420):
        sd.line([(0, i), (STD_W, i)], fill=(8, 12, 14, int(215 * min(1, i / 300) ** 1.4)))
    c.alpha_composite(shade, (0, STD_H - 420))
    top = Image.new("RGBA", (STD_W, 260), (0, 0, 0, 0))
    td = ImageDraw.Draw(top)
    for i in range(260):
        td.line([(0, i), (STD_W, i)], fill=(8, 12, 14, int(170 * (1 - i / 260) ** 1.5)))
    c.alpha_composite(top, (0, 0))
    d = ImageDraw.Draw(c)
    m = MODELS[w["model"]]
    d.text((SAFE_X0 + 36, 44), f"{m['name']} wheels", font=font(92, "Bold"), fill=WHITE)
    opts = w["options"]
    step = SAFE_W / len(opts)
    for i, o in enumerate(opts):
        cx = SAFE_X0 + step * (i + 0.5)
        text_c(d, cx, 790, o["size"], font(112, "Bold"), (255, 255, 255))
        text_c(d, cx, 912, o["trim_short"], font(44, "Medium"), (214, 220, 222))
    save(c, f"{w['model']}_wheels.jpg")


if __name__ == "__main__":
    for k in MODELS:
        model_card(k)
    compare_card()
    wheels_card()
