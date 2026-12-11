"""Sample vehicle data for the demo (approximate, for illustration only)."""

BASE_URL = "https://venumittapalli576.github.io/venu-auto-demo/cards"

MODELS = {
    "atlas":  {"name": "Atlas",  "type": "3-row SUV",    "seats": 7, "hp": 269, "mpg": "20/25",   "price": 38000, "color": (40, 60, 90)},
    "tiguan": {"name": "Tiguan", "type": "Compact SUV",  "seats": 5, "hp": 201, "mpg": "24/31",   "price": 30000, "color": (150, 30, 40)},
    "taos":   {"name": "Taos",   "type": "Small SUV",    "seats": 5, "hp": 174, "mpg": "28/36",   "price": 25000, "color": (30, 110, 90)},
    "jetta":  {"name": "Jetta",  "type": "Sedan",        "seats": 5, "hp": 158, "mpg": "29/40",   "price": 22000, "color": (90, 90, 95)},
    "id4":    {"name": "ID.4",   "type": "Electric SUV", "seats": 5, "hp": 282, "mpg": "291 mi range", "price": 40000, "color": (230, 230, 235)},
}

WHEELS = ["19-inch", "20-inch", "21-inch", "Matte Black", "Chrome"]

# Aliases people may type -> model key
ALIASES = {"atlas": "atlas", "tiguan": "tiguan", "taos": "taos", "jetta": "jetta",
           "id.4": "id4", "id4": "id4", "id 4": "id4"}


def image(name):
    return f"{BASE_URL}/{name}"


def compare_image_name(a, b):
    a, b = sorted([a, b])
    return f"compare_{a}_{b}.png"
