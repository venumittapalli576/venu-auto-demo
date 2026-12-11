"""Build RCS message payloads (AWS End User Messaging SendRcsMessage format) from catalog.json.

Pure functions: no AWS calls. `image_url(name)` is injected so the same code works with
presigned S3 URLs (Lambda), local files (tests) or a CDN later.
RCS limits enforced here: reply/link text <= 25 chars, <= 4 buttons per card, carousel 2-10 cards.
"""
VW = "https://www.vw.com/en/models/{}.html"
MAX_CHIP = 25


def _clip(text):
    if len(text) > MAX_CHIP:
        raise ValueError(f"suggestion text over {MAX_CHIP} chars: {text!r}")
    return text


def reply(text):
    return {"Reply": {"Text": _clip(text), "PostbackData": text[:100]}}


def link(text, url):
    return {"OpenUrl": {"Text": _clip(text), "PostbackData": "open", "Url": url}}


def text(body, chips=()):
    return {"Content": {"TextMessage": {"Body": body}}, "Suggestions": list(chips)}


def rich_card(title, desc, img, buttons=(), chips=(), height="TALL"):
    if len(buttons) > 4:
        raise ValueError("a rich card allows at most 4 buttons")
    return {"Content": {"RichCard": {"CardOrientation": "VERTICAL", "CardContent": {
        "Title": title, "Description": desc, "Media": {"FileUrl": img, "Height": height},
        "Suggestions": list(buttons)}}}, "Suggestions": list(chips)}


def wheels(cat, image_url):
    w = cat["wheels"]
    m = cat["models"][w["model"]]
    opts = w["options"]
    lines = "\n".join(f"{o['size']} {o['finish']}, {o['trim']}" for o in opts)
    return [
        text(f"The {m['year']} {m['name']} comes with {len(opts)} factory wheel choices, "
             f"from {opts[0]['size']} to {opts[-1]['size']}."),
        rich_card(f"{m['year']} {m['name']} wheels", lines,
                  image_url(f"{w['model']}_wheels.jpg"),
                  buttons=[link(f"Build your {m['name']}", VW.format(m["slug"]))],
                  chips=[reply(o["chip"]) for o in opts]),
    ]


def models(cat, image_url):
    ordered = sorted(cat["models"].items(), key=lambda kv: kv[1]["msrp"])   # cheapest first
    cards = [{"Title": f"{m['year']} {m['name']}, from ${m['msrp']:,}",
              "Description": m["short"],
              "Media": {"FileUrl": image_url(f"model_{k}.jpg"), "Height": "MEDIUM"},
              "Suggestions": [link("View on vw.com", VW.format(m["slug"])), reply(f"Compare {m['name']}")]}
             for k, m in ordered]
    if not 2 <= len(cards) <= 10:
        raise ValueError("a carousel needs 2-10 cards")
    return [text(f"Here are {len(cards)} VW models, lowest starting price first."),
            {"Content": {"Carousel": {"CardWidth": "MEDIUM", "CardContents": cards}},
             "Suggestions": [reply("Compare Atlas and Tiguan"), reply("Atlas wheel options")]}]


def compare(cat, image_url, pair="atlas_tiguan"):
    c = cat["compare"][pair]
    a, b = cat["models"][c["a"]], cat["models"][c["b"]]
    desc = (f"{a['name']} from ${a['msrp']:,}, {b['name']} from ${b['msrp']:,}.\n{c['summary']}")
    return [rich_card(f"{a['year']} {a['name']} vs {b['year']} {b['name']}", desc,
                      image_url(f"compare_{pair}.jpg"),
                      buttons=[link(f"{a['name']} on vw.com", VW.format(a["slug"])),
                               link(f"{b['name']} on vw.com", VW.format(b["slug"]))],
                      chips=[reply("Show VW lineup"), reply("Atlas wheel options")])]


BUILDERS = {"wheels": wheels, "models": models, "compare": compare}


def images_needed(card_names, cat):
    """Which image files a set of cards will reference (lets the Lambda check S3 before sending)."""
    seen = []
    for name in card_names:
        for msg in BUILDERS[name](cat, lambda f: seen.append(f) or f):
            pass
    return seen
