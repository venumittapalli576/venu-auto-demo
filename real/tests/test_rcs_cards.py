"""Local tests for RCS payloads and the Lambda handler (AWS calls stubbed). Run: python -m pytest -q real/tests"""
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lambda"))
import rcs_cards  # noqa: E402

CAT = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
URL = lambda f: f"https://example.test/cards/{f}"  # noqa: E731


def suggestions(msg):
    out = list(msg.get("Suggestions", []))
    c = msg["Content"]
    if "RichCard" in c:
        out += c["RichCard"]["CardContent"]["Suggestions"]
    for card in c.get("Carousel", {}).get("CardContents", []):
        out += card["Suggestions"]
    return out


@pytest.mark.parametrize("name", sorted(rcs_cards.BUILDERS))
def test_payloads_respect_rcs_limits(name):
    msgs = rcs_cards.BUILDERS[name](CAT, URL)
    assert msgs
    for m in msgs:
        assert len(m["Content"]) == 1
        for s in suggestions(m):
            kind, body = next(iter(s.items()))
            assert kind in ("Reply", "OpenUrl")
            assert 1 <= len(body["Text"]) <= 25
            if kind == "OpenUrl":
                assert body["Url"].startswith("https://www.vw.com/")
        rc = m["Content"].get("RichCard")
        if rc:
            assert len(rc["CardContent"]["Suggestions"]) <= 4
            assert rc["CardContent"]["Media"]["FileUrl"].startswith("https://")
        car = m["Content"].get("Carousel")
        if car:
            assert 2 <= len(car["CardContents"]) <= 10
            # AWS rejects TALL media inside carousels (FIELD_VALIDATION_FAILED on Media.Height)
            assert all(cc["Media"]["Height"] in ("SHORT", "MEDIUM") for cc in car["CardContents"])
        assert len(json.dumps(m)) < 8000


def test_prices_come_from_catalog():
    carousel = rcs_cards.models(CAT, URL)[1]["Content"]["Carousel"]["CardContents"]
    atlas = next(c for c in carousel if "Atlas" in c["Title"])
    assert "$41,610" in atlas["Title"]
    prices = [int(c["Title"].split("$")[1].replace(",", "")) for c in carousel]
    assert prices == sorted(prices)  # cheapest first


def test_images_needed_lists_every_file():
    files = rcs_cards.images_needed(["wheels", "models", "compare"], CAT)
    assert "atlas_wheels.jpg" in files and "compare_atlas_tiguan.jpg" in files
    assert sum(f.startswith("model_") for f in files) == len(CAT["models"])


def test_long_chip_text_is_rejected():
    with pytest.raises(ValueError):
        rcs_cards.reply("x" * 26)


@pytest.fixture
def handler(monkeypatch):
    sent, heads = [], []

    class S3:
        class exceptions:
            ClientError = KeyError

        def head_object(self, Bucket, Key):
            heads.append(Key)
            if Key.endswith("missing.jpg"):
                raise KeyError(Key)

        def generate_presigned_url(self, op, Params, ExpiresIn):
            return f"https://s3.test/{Params['Key']}?sig"

    class SMS:
        def send_rcs_message(self, **kw):
            sent.append(kw)
            return {"MessageId": f"m{len(sent)}"}

    fake = types.SimpleNamespace(client=lambda name, config=None: S3() if name == "s3" else SMS())
    monkeypatch.setitem(sys.modules, "boto3", fake)
    bc = types.ModuleType("botocore")
    bc.config = types.SimpleNamespace(Config=lambda **kw: kw)
    monkeypatch.setitem(sys.modules, "botocore", bc)
    monkeypatch.setitem(sys.modules, "botocore.config", bc.config)
    monkeypatch.setenv("CARDS_BUCKET", "b")
    monkeypatch.setenv("RCS_AGENT_ARN", "arn:agent")
    monkeypatch.setenv("CONFIGURATION_SET", "cs-test")
    monkeypatch.setenv("DEFAULT_PHONE", "+15550000001")
    monkeypatch.setenv("PRESENTATION_PHONES", "+15550000001, +15550000002")
    import shutil
    shutil.copy(ROOT / "catalog.json", ROOT / "lambda" / "catalog.json")
    sys.modules.pop("handler", None)
    import handler as h
    yield h, sent, heads
    (ROOT / "lambda" / "catalog.json").unlink()


def test_handler_sends_all_parts(handler):
    h, sent, _ = handler
    r = h.lambda_handler({"phone": "+15551234567", "cards": ["wheels", "compare"]}, None)
    assert r["ok"] and r["sent"] == 3 and len(sent) == 3
    assert all(s["OriginationIdentity"] == "arn:agent" for s in sent)
    assert all(s["ConfigurationSetName"] == "cs-test" for s in sent)  # tracking on every send


def test_handler_rejects_bad_input(handler):
    h, sent, _ = handler
    assert not h.lambda_handler({"phone": "5551234567"}, None)["ok"]
    assert not h.lambda_handler({"phone": "+15551234567", "cards": ["nope"]}, None)["ok"]
    assert sent == []


def test_handler_sends_nothing_if_image_missing(handler, monkeypatch):
    h, sent, _ = handler
    monkeypatch.setattr(rcs_cards, "images_needed", lambda cards, cat: ["missing.jpg"])
    r = h.lambda_handler({"phone": "+15551234567", "cards": ["compare"]}, None)
    assert not r["ok"] and "missing" in r["error"] and sent == []


def test_default_phone_used_when_none_given(handler):
    h, sent, _ = handler
    r = h.lambda_handler({"cards": ["compare"]}, None)
    assert r["ok"] and [s["DestinationPhoneNumber"] for s in sent] == ["+15550000001"]


def test_presentation_sends_to_every_number(handler):
    h, sent, _ = handler
    r = h.lambda_handler({"to": "presentation", "cards": ["compare"]}, None)
    assert r["ok"] and sorted(s["DestinationPhoneNumber"] for s in sent) == ["+15550000001", "+15550000002"]
    assert all("+1555" not in x["to"] for x in r["results"])  # masked in results
