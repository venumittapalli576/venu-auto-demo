"""Local checks: each question returns the expected card type and valid template sizes."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lambda_function import lambda_handler  # noqa: E402

CASES = [
    ("hi", "QuickReply"),
    ("what models do I have in VW", "ListPicker"),
    ("Tiguan", "Panel"),
    ("compare VW Atlas and Tiguan", "Panel"),
    ("compare jetta vs id.4", "Panel"),
    ("Atlas wheel options", "Panel"),
    ("Matte Black", "QuickReply"),
    ("Book a test drive", "TimePicker"),
    ("Tiguan details", "Panel"),
]

ok = True
for utt, expected in CASES:
    resp = lambda_handler({"inputTranscript": utt, "sessionState": {"intent": {"name": "FallbackIntent"}}}, None)
    payloads = [json.loads(m["content"]) for m in resp["messages"] if m["contentType"] == "CustomPayload"]
    got = payloads[-1]["templateType"] if payloads else None
    els = payloads[-1]["data"]["content"].get("elements", []) if payloads else []
    size_ok = all(len(m["content"]) < 20000 for m in resp["messages"])
    count_ok = len(els) <= 10 and (got != "QuickReply" or 2 <= len(els) <= 10)
    status = "PASS" if got == expected and size_ok and count_ok else "FAIL"
    ok &= status == "PASS"
    title = payloads[-1]["data"]["content"]["title"] if payloads else "-"
    print(f"{status}  {utt!r:36} -> {got:11} '{title}' ({len(els)} options)")
assert resp["sessionState"]["dialogAction"]["type"] == "ElicitIntent"
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
