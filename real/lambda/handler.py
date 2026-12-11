"""Lambda: send vehicle cards to a phone over RCS (AWS End User Messaging).

Event: {"cards": ["wheels", "models", "compare"], "phone": "+15551234567" | "to": "presentation"}
- No phone/to: sends to DEFAULT_PHONE (the owner's test phone).
- "to": "presentation": sends to every number in PRESENTATION_PHONES (comma-separated).
  Phone numbers live only in Lambda environment variables, never in the repo.
- Images are pre-rendered in a private S3 bucket (key: cards/<file>) and shared via presigned URLs.
- Fails fast (before sending anything) if an image is missing, so a customer never gets half a set.
- Continues past a single failed message and reports per-message results.
- Logs never contain the full phone number.
"""
import json
import os
import re
from pathlib import Path

import boto3
from botocore.config import Config

import rcs_cards

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
BUCKET = os.environ["CARDS_BUCKET"]
AGENT = os.environ["RCS_AGENT_ARN"]
URL_TTL = int(os.environ.get("URL_TTL_SECONDS", "3600"))
CONFIG_SET = os.environ.get("CONFIGURATION_SET")  # delivery/read events -> CloudWatch Logs
E164 = re.compile(r"^\+[1-9]\d{7,14}$")
DEFAULT_PHONE = os.environ.get("DEFAULT_PHONE", "")
PRESENTATION = [p.strip() for p in os.environ.get("PRESENTATION_PHONES", "").split(",") if p.strip()]
MAX_RECIPIENTS = 10

_cfg = Config(retries={"max_attempts": 4, "mode": "standard"})
s3 = boto3.client("s3", config=_cfg)
sms = boto3.client("pinpoint-sms-voice-v2", config=_cfg)


def _mask(phone):
    return phone[:2] + "*" * (len(phone) - 6) + phone[-4:]


def _image_url(name):
    return s3.generate_presigned_url("get_object", Params={"Bucket": BUCKET, "Key": f"cards/{name}"},
                                     ExpiresIn=URL_TTL)


def lambda_handler(event, context):
    if event.get("to") == "presentation":
        phones = PRESENTATION
    else:
        phones = [str(event.get("phone") or DEFAULT_PHONE)]
    cards = event.get("cards") or ["wheels", "models", "compare"]
    if not phones or len(phones) > MAX_RECIPIENTS or not all(E164.match(p) for p in phones):
        return {"ok": False, "error": "phone must be E.164, e.g. +15551234567 (check DEFAULT_PHONE / PRESENTATION_PHONES)"}
    unknown = [c for c in cards if c not in rcs_cards.BUILDERS]
    if unknown:
        return {"ok": False, "error": f"unknown cards {unknown}; choose from {sorted(rcs_cards.BUILDERS)}"}

    missing = []
    for f in rcs_cards.images_needed(cards, CATALOG):
        try:
            s3.head_object(Bucket=BUCKET, Key=f"cards/{f}")
        except s3.exceptions.ClientError:
            missing.append(f)
    if missing:
        return {"ok": False, "error": f"images missing in s3://{BUCKET}/cards/: {missing}"}

    results = []
    for phone in phones:
        for card in cards:
            for i, content in enumerate(rcs_cards.BUILDERS[card](CATALOG, _image_url)):
                try:
                    extra = {"ConfigurationSetName": CONFIG_SET} if CONFIG_SET else {}
                    r = sms.send_rcs_message(DestinationPhoneNumber=phone, OriginationIdentity=AGENT,
                                             RcsMessageContent=content, **extra)
                    results.append({"to": _mask(phone), "card": card, "part": i, "messageId": r["MessageId"]})
                except Exception as e:  # report and keep going
                    results.append({"to": _mask(phone), "card": card, "part": i,
                                    "error": f"{type(e).__name__}: {e}"[:300]})
    ok = all("messageId" in r for r in results)
    print(json.dumps({"to": [_mask(p) for p in phones], "cards": cards, "ok": ok, "results": results}))
    return {"ok": ok, "sent": sum("messageId" in r for r in results), "results": results}
