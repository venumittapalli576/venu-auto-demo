"""Send the vehicle cards to a phone as real RCS text messages (AWS End User Messaging).

Usage (CloudShell):  python3 send_rcs.py +15551234567 [wheels|models|compare|all]
The phone must be an accepted RBM tester of the RCS test agent.
"""
import json
import subprocess
import sys

from vehicles import MODELS, WHEELS, compare_image_name, image

CHAT = "https://venumittapalli576.github.io/venu-auto-demo/chat.html"


def reply(text):
    return {"Reply": {"Text": text[:25], "PostbackData": text[:100]}}


def open_url(text, url):
    return {"OpenUrl": {"Text": text[:25], "PostbackData": "open", "Url": url}}


def rich_card(title, desc, img, card_suggestions=(), chips=(), height="TALL"):
    return {
        "Content": {"RichCard": {
            "CardOrientation": "VERTICAL",
            "CardContent": {
                "Title": title, "Description": desc,
                "Media": {"FileUrl": img, "Height": height},
                "Suggestions": list(card_suggestions)[:4],
            }}},
        "Suggestions": list(chips)[:11],
    }


def text(body, chips=()):
    return {"Content": {"TextMessage": {"Body": body}}, "Suggestions": list(chips)[:11]}


def msg_wheels():
    return [
        text("Here's your Atlas with the black and chrome wheels."),
        rich_card("Atlas Wheel Options", "Tap a wheel to choose it.", image("wheels_grid.png"),
                  card_suggestions=[open_url("Open", CHAT)],
                  chips=[reply(w) for w in WHEELS]),
    ]


def msg_models():
    cards = []
    for key, m in MODELS.items():
        cards.append({
            "Title": m["name"],
            "Description": f"{m['type']} · {m['seats']} seats · from ${m['price']:,}",
            "Media": {"FileUrl": image(f"model_{key}.png"), "Height": "MEDIUM"},
            "Suggestions": [reply(f"{m['name']} details"), reply(f"{m['name']} wheel options")],
        })
    return [
        text("Here are your VW models:"),
        {"Content": {"Carousel": {"CardWidth": "MEDIUM", "CardContents": cards}},
         "Suggestions": [reply("Compare Atlas and Tiguan"), reply("Book a test drive")]},
    ]


def msg_compare(a="atlas", b="tiguan"):
    ma, mb = MODELS[a], MODELS[b]
    diff = abs(ma["price"] - mb["price"])
    cheaper = ma if ma["price"] < mb["price"] else mb
    return [rich_card(f"{ma['name']} vs {mb['name']}",
                      f"{cheaper['name']} is ${diff:,} cheaper. {ma['name']} seats {ma['seats']}, "
                      f"{mb['name']} seats {mb['seats']}.",
                      image(compare_image_name(a, b)),
                      card_suggestions=[reply(f"{ma['name']} details"), reply(f"{mb['name']} details"),
                                        open_url("Open full compare", CHAT)],
                      chips=[reply("Show my VW models"), reply("Book a test drive")])]


def agent_id():
    out = subprocess.run(["aws", "pinpoint-sms-voice-v2", "describe-rcs-agents",
                          "--query", "RcsAgents[0].RcsAgentArn", "--output", "text"],
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


def send(phone, origin, content):
    r = subprocess.run(["aws", "pinpoint-sms-voice-v2", "send-rcs-message",
                        "--destination-phone-number", phone,
                        "--origination-identity", origin,
                        "--rcs-message-content", json.dumps(content),
                        "--output", "json"], capture_output=True, text=True)
    print(("OK   " + json.loads(r.stdout).get("MessageId", "")) if r.returncode == 0 else ("FAIL " + r.stderr.strip()))
    return r.returncode == 0


if __name__ == "__main__":
    phone = sys.argv[1]
    which = sys.argv[2] if len(sys.argv) > 2 else "all"
    groups = {"wheels": msg_wheels, "models": msg_models, "compare": msg_compare}
    picks = list(groups) if which == "all" else [which]
    if "--dry" in sys.argv:
        for p in picks:
            for c in groups[p]():
                print(json.dumps(c)[:300])
        sys.exit(0)
    origin = agent_id()
    ok = all(send(phone, origin, c) for p in picks for c in groups[p]())
    sys.exit(0 if ok else 1)
