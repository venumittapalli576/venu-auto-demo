"""Upload rendered card images to a PRIVATE S3 bucket, presign them, and send RCS cards.

python3 send_real.py <cards_dir> <phone> [wheels|models|compare|all]
Runs in AWS CloudShell (uses the aws CLI). Images are never public: presigned URLs expire in 1 hour,
RCS (Google RBM) fetches the media at send time.
"""
import json
import subprocess
import sys
from pathlib import Path

CARDS, PHONE = Path(sys.argv[1]), sys.argv[2]
WHICH = sys.argv[3] if len(sys.argv) > 3 else "all"
REGION = "us-east-1"


def aws(*args):
    r = subprocess.run(["aws", *args, "--region", REGION], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return r.stdout.strip()


ACCOUNT = aws("sts", "get-caller-identity", "--query", "Account", "--output", "text")
BUCKET = f"venu-auto-demo-private-{ACCOUNT}"


def ensure_bucket():
    try:
        aws("s3api", "head-bucket", "--bucket", BUCKET)
    except RuntimeError:
        aws("s3api", "create-bucket", "--bucket", BUCKET)
    aws("s3api", "put-public-access-block", "--bucket", BUCKET, "--public-access-block-configuration",
        "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true")


def url(name):
    key = f"cards/{name}"
    aws("s3", "cp", str(CARDS / name), f"s3://{BUCKET}/{key}", "--content-type", "image/jpeg", "--only-show-errors")
    return aws("s3", "presign", f"s3://{BUCKET}/{key}", "--expires-in", "3600")


def reply(t):
    return {"Reply": {"Text": t[:25], "PostbackData": t[:100]}}


def link(t, u):
    return {"OpenUrl": {"Text": t[:25], "PostbackData": "open", "Url": u}}


def text(body, chips=()):
    return {"Content": {"TextMessage": {"Body": body}}, "Suggestions": list(chips)}


def card(title, desc, img, buttons=(), chips=(), height="TALL"):
    return {"Content": {"RichCard": {"CardOrientation": "VERTICAL", "CardContent": {
        "Title": title, "Description": desc, "Media": {"FileUrl": img, "Height": height},
        "Suggestions": list(buttons)[:4]}}}, "Suggestions": list(chips)[:11]}


VW = "https://www.vw.com/en/models/{}.html"
MODELS = [  # (key, slug, title, description) - vw.com, Dec 2026
    ("atlas", "atlas", "2027 Atlas", "3-row SUV · 7 seats · 282 hp · 29 hwy mpg · up to 5,000 lbs towing"),
    ("tiguan", "tiguan", "2027 Tiguan", "Compact SUV · up to 268 hp · 69.8 cu ft cargo · 15\" touchscreen"),
    ("taos", "taos", "2027 Taos", "Small SUV · 174 hp · 27 city / 35 hwy mpg · 65.9 cu ft cargo"),
    ("id4", "id-4", "2026 ID.4", "Electric SUV · 291-mile EPA range (Pro) · 2-yr Electrify America Pass+"),
    ("jetta", "jetta", "2027 Jetta", "Compact sedan · 158 hp · 29 city / 40 hwy mpg · 14.1 cu ft trunk"),
]


def msgs_wheels():
    return [
        text("Here's the 2027 Atlas and its factory wheel options."),
        card("2027 Atlas Wheel Options", "Four wheel choices by trim, from 18\" to 21\". Specs from the 2027 Atlas press kit.",
             url("atlas_wheels.jpg"), buttons=[link("Build your Atlas", VW.format("atlas"))],
             chips=[reply('18" Two-tone'), reply('20" Machined'), reply('20" R-Line'), reply('21" Machined')]),
    ]


def msgs_models():
    cards = [{"Title": t, "Description": d, "Media": {"FileUrl": url(f"model_{k}.jpg"), "Height": "MEDIUM"},
              "Suggestions": [link("View on vw.com", VW.format(s)), reply(f"Compare {t.split()[-1]}")]}
             for k, s, t, d in MODELS]
    return [text("Here's the current VW lineup with starting prices:"),
            {"Content": {"Carousel": {"CardWidth": "MEDIUM", "CardContents": cards}},
             "Suggestions": [reply("Compare Atlas and Tiguan"), reply("Atlas wheel options")]}]


def msgs_compare():
    return [card("2027 Atlas vs 2027 Tiguan",
                 "Atlas: $10,405 more, 2 extra seats, +25.6 cu ft cargo and 3,200 lbs more towing. Tiguan saves $10,405 if 5 seats is enough.",
                 url("compare_atlas_tiguan.jpg"),
                 buttons=[link("Atlas on vw.com", VW.format("atlas")), link("Tiguan on vw.com", VW.format("tiguan"))],
                 chips=[reply("Show VW lineup"), reply("Atlas wheel options")])]


def send(content):
    agent = aws("pinpoint-sms-voice-v2", "describe-rcs-agents", "--query", "RcsAgents[0].RcsAgentArn", "--output", "text")
    out = aws("pinpoint-sms-voice-v2", "send-rcs-message", "--destination-phone-number", PHONE,
              "--origination-identity", agent, "--rcs-message-content", json.dumps(content), "--output", "json")
    print("OK  ", json.loads(out)["MessageId"])


if __name__ == "__main__":
    ensure_bucket()
    groups = {"wheels": msgs_wheels, "models": msgs_models, "compare": msgs_compare}
    for g in (list(groups) if WHICH == "all" else [WHICH]):
        print(f"--- {g}")
        for m in groups[g]():
            send(m)
