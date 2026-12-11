"""Render demo RCS card images from VW press photos (media.vw.com) + vw.com specs.

python build_cards.py <downloads_dir> <out_dir>
Outputs JPEGs sized for RCS rich cards / carousels.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)

# Data scraped from vw.com model pages and the 2027 Atlas press kit (media.vw.com), Dec 2026.
MODELS = {
    "atlas":  dict(name="Atlas",  year=2027, msrp=41610, cut="20064-27-atlas-sel-premium-sacramentogreen-driverfront1.png",
                   stats=[("282 hp", "turbo engine"), ("7", "seats"), ("29", "hwy mpg")]),
    "tiguan": dict(name="Tiguan", year=2027, msrp=31205, cut="19676-26-tiguan-selr-lineturbo-avocadogreenmetallicdeepblackpearl-driverfront-jelly.png",
                   stats=[("268 hp", "available"), ("69.8", "cu ft cargo"), ("15\"", "touchscreen")]),
    "taos":   dict(name="Taos",   year=2027, msrp=26500, cut="19675-26-taos-seblack-4motion-brightmossgreenmetallicdeepblackpearl-driverfront-jelly.png",
                   stats=[("174 hp", "turbo engine"), ("27/35", "city/hwy mpg"), ("65.9", "cu ft cargo")]),
    "id4":    dict(name="ID.4",   year=2026, msrp=45095, cut="19679-26-id-4-awdprosplus-mountainlakebluemetallicwithblackroof-driverfront-jelly.png",
                   stats=[("291 mi", "EPA range (Pro)"), ("Electric", "SUV"), ("2 yr", "EA Pass+")]),
    "jetta":  dict(name="Jetta",  year=2027, msrp=23995, cut="19672-26-jetta-sel-montereybluepearl-driverfront-jelly.png",
                   stats=[("158 hp", "turbo engine"), ("29/40", "city/hwy mpg"), ("14.1", "cu ft trunk")]),
}
COMPARE = [  # Atlas vs Tiguan, 2027, vw.com
    ("Starting MSRP", "$41,610", "$31,205"),
    ("Horsepower", "282 hp", "up to 268 hp"),
    ("Seating", "7", "5"),
    ("Max cargo", "95.4 cu ft", "69.8 cu ft"),
    ("Towing", "5,000 lbs", "1,800 lbs"),
]
WHEELS = [  # 2027 Atlas press kit
    ("18\"", "Two-tone machined alloy", "SE  ·  245/60 all-season"),
    ("20\"", "Machined alloy", "SE w/ Tech  ·  255/50"),
    ("20\"", "R-Line design", "SEL R-Line  ·  255/50"),
    ("21\"", "Machined alloy", "SEL Premium R-Line  ·  265/45"),
]
SOURCE = "Source: vw.com & media.vw.com, Dec 2026. MSRP excludes destination. Demo only."

INK, MUTED, ACCENT, BG = (18, 24, 38), (98, 108, 124), (0, 30, 80), (244, 246, 249)


def font(size, bold=False):
    names = (["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"] if bold
             else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"])
    dirs = ["C:/Windows/Fonts", "/usr/share/fonts/dejavu-sans-fonts", "/usr/share/fonts/dejavu", "/usr/share/fonts/truetype/dejavu",
            "/usr/share/fonts/liberation-sans", "/usr/share/fonts/truetype/liberation", ""]
    for n in names:
        for d in dirs:
            try:
                return ImageFont.truetype(str(Path(d) / n) if d else n, size)
            except OSError:
                pass
    return ImageFont.load_default(size=size)


def cutout(name, max_w, max_h):
    """Load a press 'jelly' PNG, trim transparent margins, fit inside a box, add a soft floor shadow."""
    im = Image.open(SRC / name).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    im.thumbnail((max_w, max_h), Image.LANCZOS)
    return im


def paste_with_shadow(canvas, car, x, y):
    sh = Image.new("RGBA", (car.width, max(12, car.height // 9)), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([car.width * .06, 0, car.width * .94, sh.height], fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(sh.height / 3))
    canvas.alpha_composite(sh, (x, y + car.height - sh.height // 2))
    canvas.alpha_composite(car, (x, y))


def gradient(w, h, top=(250, 251, 253), bottom=(226, 231, 238)):
    g = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(g)
    for i in range(h):
        t = i / (h - 1)
        d.line([(0, i), (w, i)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    return g


def center_text(d, cx, y, txt, f, fill):
    w = d.textlength(txt, font=f)
    d.text((cx - w / 2, y), txt, font=f, fill=fill)


def save(im, name):
    p = OUT / name
    im.convert("RGB").save(p, "JPEG", quality=88, optimize=True, progressive=True)
    print(f"{p.name:28} {im.size[0]}x{im.size[1]} {p.stat().st_size // 1024} KB")


def model_card(key):
    m = MODELS[key]
    # Carousel card (MEDIUM width, MEDIUM height) is ~1.38:1; keep text inside a safe margin.
    W, H = 1104, 800
    c = gradient(W, H)
    d = ImageDraw.Draw(c)
    car = cutout(m["cut"], 930, 500)
    paste_with_shadow(c, car, (W - car.width) // 2, 175 + (500 - car.height))
    center_text(d, W / 2, 52, f"{m['year']} {m['name']}", font(64, True), INK)
    price = f"From ${m['msrp']:,}"
    f = font(36, True)
    pw = d.textlength(price, font=f)
    d.rounded_rectangle([(W - pw) / 2 - 26, 700, (W + pw) / 2 + 26, 760], radius=30, fill=ACCENT + (255,))
    center_text(d, W / 2, 706, price, f, (255, 255, 255))
    save(c, f"model_{key}.jpg")


def compare_card(a="atlas", b="tiguan"):
    W, H = 1200, 1000
    c = gradient(W, H)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 96], fill=ACCENT + (255,))
    center_text(d, W / 2, 20, f"{MODELS[a]['year']} {MODELS[a]['name']}  vs  {MODELS[b]['year']} {MODELS[b]['name']}",
                font(46, True), (255, 255, 255))
    for i, k in enumerate((a, b)):
        car = cutout(MODELS[k]["cut"], 520, 260)
        x = (W // 2) * i + (W // 2 - car.width) // 2
        paste_with_shadow(c, car, x, 130 + (260 - car.height))
        center_text(d, W / 4 + W / 2 * i, 410, MODELS[k]["name"], font(40, True), INK)
    y = 490
    rowh = 84
    for j, (label, va, vb) in enumerate(COMPARE):
        if j % 2 == 0:
            d.rectangle([40, y - 10, W - 40, y + rowh - 14], fill=(255, 255, 255, 255))
        center_text(d, W / 2, y + 8, label, font(26), MUTED)
        center_text(d, W / 4, y + 2, va, font(38, True), INK)
        center_text(d, W * 3 / 4, y + 2, vb, font(38, True), INK)
        y += rowh
    center_text(d, W / 2, H - 46, SOURCE, font(22), MUTED)
    save(c, f"compare_{a}_{b}.jpg")


def wheels_card():
    W, H = 1200, 1000
    c = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    d = ImageDraw.Draw(c)
    # Real 2027 Atlas wheel close-up (press photo), square crop around the front wheel.
    photo = Image.open(SRC / "20254-my27-atlas-sacramento-green-cotu-alf2814-1.jpg").convert("RGB")
    pw, ph = photo.size
    s = int(ph * 0.70)
    cx, cy = int(pw * 0.60), int(ph * 0.69)
    box = [cx - s // 2, cy - s // 2, cx + s // 2, cy + s // 2]
    if box[3] > ph:
        box[1] -= box[3] - ph
        box[3] = ph
    hero = ImageOps.fit(photo.crop(box), (W, 470), Image.LANCZOS, centering=(0.5, 0.55))
    c.paste(hero, (0, 0))
    shade = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(120):
        sd.line([(0, i), (W, i)], fill=(0, 0, 0, int(150 * i / 119)))
    c.alpha_composite(shade, (0, 350))
    d.text((44, 398), "2027 Atlas Wheel Options", font=font(48, True), fill=(255, 255, 255))
    y = 500
    for size, finish, trim in WHEELS:
        d.rounded_rectangle([40, y, W - 40, y + 96], radius=18, fill=BG + (255,))
        d.ellipse([62, y + 14, 130, y + 82], outline=ACCENT, width=6)
        d.ellipse([86, y + 38, 106, y + 58], fill=ACCENT)
        d.text((158, y + 14), size, font=font(44, True), fill=ACCENT)
        d.text((270, y + 12), finish, font=font(34, True), fill=INK)
        d.text((270, y + 54), trim, font=font(26), fill=MUTED)
        y += 112
    center_text(d, W / 2, H - 40, "Wheel specs: 2027 Atlas press kit (media.vw.com). Demo only.", font(22), MUTED)
    save(c, "atlas_wheels.jpg")


def atlas_hero():
    photo = Image.open(SRC / "20262-my27-atlas-sacramento-green-cotu-alf2641-1.jpg").convert("RGB")
    save(ImageOps.fit(photo, (1200, 750), Image.LANCZOS, centering=(0.5, 0.62)).convert("RGBA"), "atlas_hero.jpg")


if __name__ == "__main__":
    for k in MODELS:
        model_card(k)
    compare_card()
    wheels_card()
    atlas_hero()
