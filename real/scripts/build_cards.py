"""Render the RCS card images from VW press photos (media.vw.com) + catalog.json.

python build_cards.py <downloads_dir> <out_dir>

Design: each card sits on a pale tint of the car's own factory paint ("paint chip"), with the
paint's deep tone for type. One family (Barlow Semi Condensed, OFL, bundled in ../fonts).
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

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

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


def text_c(d, cx, y, txt, f, fill):
    d.text((cx - d.textlength(txt, font=f) / 2, y), txt, font=f, fill=fill)


def save(im, name):
    p = OUT / name
    im.convert("RGB").save(p, "JPEG", quality=88, optimize=True, progressive=True)
    print(f"{p.name:28} {im.size[0]}x{im.size[1]} {p.stat().st_size // 1024} KB")


def model_card(key):
    """Carousel card (MEDIUM width 296dp x MEDIUM height 168dp, ~1.76:1): the car on its paint chip,
    plus the paint's name. Model name and price are card text, so they are not repeated here."""
    m, pal = MODELS[key], palette(key)
    W, H = 1184, 672
    c = backdrop(W, H, pal, horizon=500)
    place_car(c, cutout(m["cut"], 860, 470), W / 2 + 120, 540)
    d = ImageDraw.Draw(c)
    # swatch + paint name, bottom-left, clear of the car
    d.ellipse([56, 584, 104, 632], fill=pal["paint"] + (255,), outline=pal["deep"] + (255,), width=3)
    d.text((124, 576), m["paint"], font=font(50, "Medium"), fill=pal["deep"])
    save(c, f"model_{key}.jpg")


def compare_card(a="atlas", b="tiguan"):
    """Top: each car on its own paint chip. Bottom: one shared spec sheet, values in each paint's deep tone."""
    pa, pb = palette(a), palette(b)
    W, H = STD_W, STD_H
    top = 470
    c = Image.new("RGBA", (W, H), (250, 250, 248, 255))
    c.paste(backdrop(W // 2, top, pa, 380), (0, 0))
    c.paste(backdrop(W - W // 2, top, pb, 380), (W // 2, 0))
    col_l, col_r = SAFE_X0 + 245, SAFE_X0 + SAFE_W - 245
    for k, cx in ((a, col_l), (b, col_r)):
        place_car(c, cutout(MODELS[k]["cut"], 600, 300), cx + (-30 if k == a else 30), 420)
    d = ImageDraw.Draw(c)
    for k, cx, pal in ((a, col_l, pa), (b, col_r, pb)):
        text_c(d, cx, 500, MODELS[k]["name"], font(72, "Bold"), pal["deep"])
    rows = [r for r in CATALOG["compare"][f"{a}_{b}"]["rows"] if r[0] in ("Seating", "Max cargo", "Towing")]
    labels = {"Seating": "Seats", "Max cargo": "Cargo", "Towing": "Towing"}
    y = 625
    for label, va, vb in rows:
        va, vb = (v.replace(" lbs", " lb") for v in (va, vb))
        d.line([SAFE_X0 + 20, y - 16, SAFE_X0 + SAFE_W - 20, y - 16], fill=(222, 224, 222), width=2)
        text_c(d, col_l, y, va, font(78, "SemiBold"), pa["deep"])
        text_c(d, col_r, y, vb, font(78, "SemiBold"), pb["deep"])
        text_c(d, W / 2, y + 22, labels[label], font(46, "Medium"), (96, 100, 104))
        y += 118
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
    d = ImageDraw.Draw(c)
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
