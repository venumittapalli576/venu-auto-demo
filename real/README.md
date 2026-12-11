# Venu Auto Demo: vehicle cards over RCS (AWS)

One-way **rich vehicle cards** (carousel, comparison, wheel options) delivered to a phone's built-in
Messages app with **RCS** through **AWS End User Messaging**. Real data from vw.com and photos from
VW's press site (media.vw.com).

## How a send works

```
caller (CLI today; API Gateway / EventBridge / Salesforce Event Relay later)
   │  {"phone": "+1...", "cards": ["wheels", "models", "compare"]}
   ▼
Lambda  venu-auto-demo-rcs-sender   (lambda/handler.py)
   ├─ validates phone (E.164) and card names
   ├─ checks every image exists in S3 before sending anything
   ├─ builds RCS payloads from catalog.json          (lambda/rcs_cards.py)
   ├─ creates 1-hour presigned URLs for the images   (private bucket, no public access)
   └─ SendRcsMessage  → AWS End User Messaging → Google RCS service → carrier → phone
CloudWatch Logs: per-message result; phone numbers masked
Delivery tracking: configuration set venu-auto-demo-rcs -> /aws/sms-voice/venu-auto-demo-rcs-events
  (RCS_DELIVERED / read / failed events from the carrier, kept 14 days)
```

| Piece | Where |
|---|---|
| Car data (single source) | `catalog.json` |
| Card images | rendered by `scripts/build_cards.py` → `s3://venu-auto-demo-private-<account>/cards/` |
| RCS payload "templates" | `lambda/rcs_cards.py` (RCS has no stored templates; each send carries the full card) |
| Sender | Lambda `venu-auto-demo-rcs-sender`, deployed by `deploy_sender.sh` (SAM, `template.yaml`) |
| Tests | `tests/test_rcs_cards.py` (payload limits, data, handler with AWS stubbed) |

## Run

```bash
# deploy / refresh (CloudShell, us-east-1)
bash real/deploy_sender.sh
# send
aws lambda invoke --function-name venu-auto-demo-rcs-sender --cli-binary-format raw-in-base64-out \
  --payload '{"phone":"+15551234567","cards":["compare"]}' /dev/stdout
```

## Known limits (demo, not production)

- RCS agent is in **test mode**: only approved tester phones receive messages.
- **No SMS/MMS fallback yet**: phones without RCS get nothing (needs a registered origination number).
- Account Lambda concurrency is **10** and shared with the public chat Lambda: request a quota increase
  or remove the public chat Function URL before any real traffic.
- Tap chips are display-only (one-way by design).
- Press photos are for an internal demo; production needs brand-supplied assets.
- No Bedrock yet (account block); the card choice comes from the caller.
