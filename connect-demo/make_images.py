"""Render all card images used by the Connect demo into site/cards/ (published via GitHub Pages)."""
import itertools
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from vehicles import MODELS, WHEELS, compare_image_name  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "site" / "cards"
OUT.mkdir(parents=True, exist_ok=True)
BLUE = (26, 77, 143)
INK = (25, 25, 28)


def font(size, bold=False):
    for name in (["segoeuib.ttf", "arialbd.ttf"] if bold else ["segoeui.ttf", "arial.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def car(d, x, y, w, color, suv=True):
    h = w * (0.46 if suv else 0.38)
    top = y + h * 0.36
    d.rounded_rectangle([x, top, x + w, y + h * 0.82], radius=w * 0.06, fill=color)
    roof_end = 0.86 if suv else 0.78
    d.polygon([(x + w * 0.16, top), (x + w * 0.28, y), (x + w * roof_end - 0.08 * w, y),
               (x + w * roof_end, top)], fill=color)
    glass = (200, 220, 240)
    d.polygon([(x + w * 0.22, top - 4), (x + w * 0.31, y + h * 0.07), (x + w * 0.50, y + h * 0.07),
               (x + w * 0.50, top - 4)], fill=glass)
    d.polygon([(x + w * 0.53, top - 4), (x + w * 0.53, y + h * 0.07),
               (x + w * roof_end - 0.10 * w, y + h * 0.07), (x + w * roof_end - 0.03 * w, top - 4)], fill=glass)
    r = w * 0.095
    for cx in (x + w * 0.22, x + w * 0.78):
        cy = y + h * 0.82
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(30, 30, 32))
        d.ellipse([cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55], fill=(190, 190, 195))


def model_image(key, m):
    img = Image.new("RGB", (800, 500), (240, 243, 248))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 400, 800, 500], fill=(222, 227, 235))
    outline = m["color"] if sum(m["color"]) < 600 else (150, 150, 158)
    car(d, 110, 120, 580, outline, suv="SUV" in m["type"])
    d.text((30, 20), m["name"], font=font(54, True), fill=INK)
    d.text((32, 88), m["type"], font=font(30), fill=(90, 90, 95))
    img.save(OUT / f"model_{key}.png", optimize=True)


def wheel(img, cx, cy, r, rim, spokes, style):
    d = ImageDraw.Draw(img)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(28, 28, 30))
    rr = r * 0.72
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=rim)
    dark = tuple(max(0, c - 70) for c in rim)
    for i in range(spokes):
        a = 2 * math.pi * i / spokes
        if style == "split":
            for off in (-0.09, 0.09):
                b = a + off
                d.line([cx + math.cos(b) * rr * 0.25, cy + math.sin(b) * rr * 0.25,
                        cx + math.cos(b) * rr * 0.97, cy + math.sin(b) * rr * 0.97], fill=dark, width=max(3, int(r / 20)))
        elif style == "turbine":
            d.polygon([(cx + math.cos(a) * rr * 0.25, cy + math.sin(a) * rr * 0.25),
                       (cx + math.cos(a + 0.5) * rr * 0.97, cy + math.sin(a + 0.5) * rr * 0.97),
                       (cx + math.cos(a + 0.75) * rr * 0.97, cy + math.sin(a + 0.75) * rr * 0.97)], fill=dark)
        else:
            b1, b2 = a + 0.18, a + 2 * math.pi / spokes - 0.18
            d.polygon([(cx + math.cos(b1) * rr * 0.35, cy + math.sin(b1) * rr * 0.35),
                       (cx + math.cos(b1) * rr * 0.92, cy + math.sin(b1) * rr * 0.92),
                       (cx + math.cos(b2) * rr * 0.92, cy + math.sin(b2) * rr * 0.92),
                       (cx + math.cos(b2) * rr * 0.35, cy + math.sin(b2) * rr * 0.35)], fill=(40, 40, 44))
    hub = rr * 0.22
    d.ellipse([cx - hub, cy - hub, cx + hub, cy + hub], fill=(210, 210, 214), outline=dark, width=3)


WHEEL_STYLE = {  # keyed by catalog wheel chips (2027 Atlas)
    '18" Two-tone': ((200, 200, 205), 5, "split"),
    '20" Machined': ((190, 192, 198), 10, "spoke"),
    '20" R-Line': ((55, 55, 60), 10, "spoke"),
    '21" Machined': ((225, 225, 228), 6, "turbine"),
}


def wheel_slug(name):
    return name.lower().replace('"', "in").replace(" ", "-")


def wheels():
    for name in WHEELS:
        img = Image.new("RGB", (400, 400), (246, 246, 248))
        wheel(img, 200, 200, 175, *WHEEL_STYLE[name])
        img.save(OUT / f"wheel_{wheel_slug(name)}.png", optimize=True)
    # grid (screenshot style)
    img = Image.new("RGB", (900, 620), (246, 246, 248))
    d = ImageDraw.Draw(img)
    slots = [(245, 150), (655, 150), (245, 430), (655, 430)]
    for name, (cx, cy) in zip(WHEELS, slots):
        wheel(img, cx, cy, 110, *WHEEL_STYLE[name])
        f = font(30)
        tw = d.textlength(name, font=f)
        d.text((cx - tw / 2, cy + 118), name, font=f, fill=INK)
    img.save(OUT / "wheels_grid.png", optimize=True)


def compare(a, b):
    ma, mb = MODELS[a], MODELS[b]
    img = Image.new("RGB", (900, 620), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 900, 90], fill=BLUE)
    title = f"{ma['name']}  vs  {mb['name']}"
    d.text((30, 18), title, font=font(46, True), fill=(255, 255, 255))
    for i, m in enumerate((ma, mb)):
        col = m["color"] if sum(m["color"]) < 600 else (150, 150, 158)
        car(d, 330 + i * 290, 110, 240, col, suv="SUV" in m["type"])
    rows = [("Type", "type"), ("Seats", "seats"), ("Power", "power"), ("Year", "year"), ("From", "price")]
    y = 240
    for label, k in rows:
        d.line([30, y - 8, 870, y - 8], fill=(230, 230, 235), width=2)
        d.text((30, y), label, font=font(30, True), fill=(80, 80, 88))
        for i, m in enumerate((ma, mb)):
            v = m[k]
            v = f"${v:,}" if k == "price" else str(v)
            d.text((330 + i * 290, y), v, font=font(32), fill=INK)
        y += 72
    d.text((30, 590), "vw.com, Dec 2026 · MSRP excl. destination · demo", font=font(20), fill=(140, 140, 145))
    img.save(OUT / compare_image_name(a, b), optimize=True)


if __name__ == "__main__":
    for k, m in MODELS.items():
        model_image(k, m)
    wheels()
    for a, b in itertools.combinations(MODELS, 2):
        compare(a, b)
    files = sorted(p.name for p in OUT.glob("*.png"))
    print(len(files), "images:", ", ".join(files))
