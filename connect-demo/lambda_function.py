"""Lex V2 code hook for Amazon Connect chat: returns a different interactive card per question.

Cards use Amazon Connect interactive message templates (ListPicker, Panel, QuickReply,
TimePicker, Carousel), sent back to Lex as CustomPayload messages.

Intent detection here is simple keyword matching so the demo works without Bedrock.
Swap `route()` for a Bedrock call later; the card builders stay the same.
"""
import json
import re
from datetime import datetime, timedelta, timezone

from vehicles import ALIASES, MODELS, WHEELS, compare_image_name, image

DEFAULT_PAIR = ("atlas", "tiguan")


# ---------- card builders (Connect interactive message templates) ----------

def list_picker(title, subtitle, elements, header_image=None):
    content = {"title": title, "subtitle": subtitle, "elements": elements}
    if header_image:
        content.update(imageType="URL", imageData=header_image)
    return {"templateType": "ListPicker", "version": "1.0",
            "data": {"replyMessage": {"title": "Thanks for selecting!"}, "content": content}}


def panel(title, subtitle, buttons, img=None):
    content = {"title": title, "subtitle": subtitle,
               "elements": [{"title": b} for b in buttons]}
    if img:
        content.update(imageType="URL", imageData=img, imageDescription=title[:50])
    return {"templateType": "Panel", "version": "1.0",
            "data": {"replyMessage": {"title": "Thanks for selecting!"}, "content": content}}


def quick_reply(title, options):
    return {"templateType": "QuickReply", "version": "1.0",
            "data": {"replyMessage": {"title": "Thanks!"},
                     "content": {"title": title, "elements": [{"title": o} for o in options]}}}


def time_picker(model_name):
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    slots = []
    for day in range(1, 4):
        for hour in (15, 18, 21):  # 10am / 1pm / 4pm US Central
            t = (now + timedelta(days=day)).replace(hour=hour)
            slots.append({"date": t.strftime("%Y-%m-%dT%H:%M+00:00"), "duration": 60})
    return {"templateType": "TimePicker", "version": "1.0",
            "data": {"replyMessage": {"title": "Test drive requested"},
                     "content": {"title": f"Test drive: {model_name}",
                                 "subtitle": "Pick a time that works for you",
                                 "timeZoneOffset": -360, "timeslots": slots}}}


# ---------- the different cards ----------

def card_menu():
    return [text("Hi! I'm the Venu Auto Demo assistant. Try one of these:"),
            custom(quick_reply("What would you like to do?", [
                "Show my VW models", "Compare Atlas and Tiguan",
                "Atlas wheel options", "Book a test drive"]))]


def card_model_list():
    elements = [{"title": m["name"],
                 "subtitle": f"{m['type']} · {m['seats']} seats · from ${m['price']:,}",
                 "imageType": "URL", "imageData": image(f"model_{k}.png"),
                 "imageDescription": m["name"]} for k, m in MODELS.items()]
    return [custom(list_picker("Your VW models", "Tap a model for details", elements))]


def card_detail(key):
    m = MODELS[key]
    other = "tiguan" if key != "tiguan" else "atlas"
    sub = f"{m['year']} · from ${m['price']:,} · {m['desc']}"
    return [custom(panel(m["name"], sub, [
        f"Compare {m['name']} and {MODELS[other]['name']}",
        f"{m['name']} wheel options", f"Book a {m['name']} test drive", "Show my VW models"],
        img=image(f"model_{key}.png")))]


def card_compare(a, b):
    ma, mb = MODELS[a], MODELS[b]
    cheaper = ma if ma["price"] < mb["price"] else mb
    sub = f"{cheaper['name']} is ${abs(ma['price'] - mb['price']):,} cheaper; " \
          f"{ma['name']} seats {ma['seats']}, {mb['name']} seats {mb['seats']}."
    return [custom(panel(f"{ma['name']} vs {mb['name']}", sub, [
        f"{ma['name']} details", f"{mb['name']} details", "Show my VW models"],
        img=image(compare_image_name(a, b))))]


def card_wheels(key="atlas"):
    name = MODELS[key]["name"]
    return [text(f"Here are the factory wheel options for the {MODELS[key]['year']} {name}."),
            custom(panel(f"{name} Wheel Options", "Tap a wheel to choose it", WHEELS,
                         img=image("wheels_grid.png")))]


def card_wheel_chosen(wheel):
    return [text(f"Great choice: {wheel} wheels."),
            custom(quick_reply("What next?", ["Book a test drive", "Atlas wheel options", "Show my VW models"]))]


def card_test_drive(key="atlas"):
    return [custom(time_picker(MODELS[key]["name"]))]


# ---------- routing ----------

def find_models(t):
    found = []
    for alias, key in ALIASES.items():
        for m in re.finditer(re.escape(alias), t):
            found.append((m.start(), key))
    ordered = []
    for _, key in sorted(found):
        if key not in ordered:
            ordered.append(key)
    return ordered


def route(utterance):
    t = (utterance or "").lower().strip()
    models = find_models(t)
    if t.startswith("{") or re.search(r"\d{4}-\d{2}-\d{2}t", t):  # time-picker selection comes back as JSON/date
        return [text("You're booked! We'll text you a reminder before your test drive.")]
    for w in WHEELS:
        if t == w.lower():
            return card_wheel_chosen(w)
    if "compare" in t or " vs" in t or "versus" in t:
        a, b = (models + [k for k in DEFAULT_PAIR if k not in models])[:2]
        return card_compare(a, b)
    if "wheel" in t or "rim" in t:
        return card_wheels(models[0] if models else "atlas")
    if "test drive" in t or "book" in t:
        return card_test_drive(models[0] if models else "atlas")
    if any(w in t for w in ("models", "have", "list", "lineup", "all")):
        return card_model_list()
    if models:
        return card_detail(models[0])
    return card_menu()


# ---------- Lex V2 plumbing ----------

def text(msg):
    return {"contentType": "PlainText", "content": msg}


def custom(template):
    return {"contentType": "CustomPayload", "content": json.dumps(template)}


ALLOWED_ORIGIN = "https://venumittapalli576.github.io"  # only the published chat page may call the web endpoint


def web_handler(event):
    """Lambda Function URL: POST {"text": "..."} -> {"messages": [{type: text|card, ...}]}."""
    import base64
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    if headers.get("origin") != ALLOWED_ORIGIN:
        return {"statusCode": 403, "body": "forbidden"}
    body = event.get("body") or "{}"
    if len(body) > 2000:
        return {"statusCode": 413, "body": "too large"}
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    try:
        utterance = str(json.loads(body).get("text", ""))[:500]
    except (ValueError, AttributeError):
        utterance = ""
    print(json.dumps({"channel": "web", "utterance": utterance}))
    out = []
    for m in route(utterance):
        if m["contentType"] == "CustomPayload":
            out.append({"type": "card", "card": json.loads(m["content"])})
        else:
            out.append({"type": "text", "text": m["content"]})
    return {"statusCode": 200, "headers": {"content-type": "application/json"},
            "body": json.dumps({"messages": out})}


def lambda_handler(event, context):
    if "http" in event.get("requestContext", {}):
        return web_handler(event)
    utterance = event.get("inputTranscript", "")
    intent = event.get("sessionState", {}).get("intent", {})
    print(json.dumps({"utterance": utterance, "intent": intent.get("name")}))
    messages = route(utterance)
    return {
        # ElicitIntent keeps the conversation open so the customer can keep asking.
        "sessionState": {"dialogAction": {"type": "ElicitIntent"},
                         "sessionAttributes": event.get("sessionState", {}).get("sessionAttributes", {})},
        "messages": messages,
    }
