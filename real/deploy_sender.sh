#!/usr/bin/env bash
# Deploy the RCS sender Lambda. Run from AWS CloudShell in the region that holds your RCS agent.
# Region: $REGION if set, else CloudShell's own region, else us-east-1.
#   1) download VW press photos, render card images, sync them to the PRIVATE S3 bucket
#   2) package the Lambda (code + catalog.json + current boto3) and deploy with SAM
# After this, sends happen from Lambda, e.g.:
#   aws lambda invoke --function-name venu-auto-demo-rcs-sender --cli-binary-format raw-in-base64-out \
#     --payload '{"cards":["compare"]}' /dev/stdout                 # -> your DEFAULT_PHONE
#     --payload '{"to":"presentation","cards":["compare"]}'           # -> everyone in PRESENTATION_PHONES
set -euo pipefail
cd "$(dirname "$0")"
REGION=${REGION:-${AWS_REGION:-us-east-1}}
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET="venu-auto-demo-private-$ACCOUNT"
AGENT_ARN=$(aws pinpoint-sms-voice-v2 describe-rcs-agents --region $REGION --query 'RcsAgents[0].RcsAgentArn' --output text)
if [ -z "$AGENT_ARN" ] || [ "$AGENT_ARN" = "None" ]; then
  echo "No RCS agent found in $REGION. Create one in AWS End User Messaging SMS (this region), or set REGION=..."; exit 1
fi
echo "region $REGION, agent ${AGENT_ARN##*/}"
# Recipient numbers stay out of git: keep them in ~/.venu-demo-phones (CloudShell home), e.g.
#   DEFAULT_PHONE=+15551234567
#   PRESENTATION_PHONES=+15551234567,+15557654321
DEFAULT_PHONE=""; PRESENTATION_PHONES=""
[ -f "$HOME/.venu-demo-phones" ] && . "$HOME/.venu-demo-phones"
WORK="$HOME/real"; mkdir -p "$WORK/downloads" "$WORK/cards"

echo "== 1/3 render card images"
python3 - "$WORK/downloads" <<'PY'
import json, sys, urllib.request, pathlib
cat = json.load(open("catalog.json"))
names = [m["cut"] for m in cat["models"].values()] + [cat["wheels"]["photo"], cat["hero_photo"]]
dst = pathlib.Path(sys.argv[1])
for n in names:
    p = dst / n
    if not p.exists() or p.stat().st_size == 0:
        req = urllib.request.Request(f"https://media.vw.com/assets/images/medium/{n}", headers={"User-Agent": "Mozilla/5.0 (internal demo)"})
        p.write_bytes(urllib.request.urlopen(req, timeout=60).read())
print("photos ready:", len(names))
PY
python3 -c "import PIL" 2>/dev/null || pip3 install -q pillow
python3 -I scripts/build_cards.py "$WORK/downloads" "$WORK/cards" > /dev/null

echo "== 2/3 upload images to private bucket s3://$BUCKET/cards/"
if ! aws s3api head-bucket --bucket "$BUCKET" --region $REGION 2>/dev/null; then
  if [ "$REGION" = "us-east-1" ]; then aws s3api create-bucket --bucket "$BUCKET" --region $REGION > /dev/null
  else aws s3api create-bucket --bucket "$BUCKET" --region $REGION --create-bucket-configuration LocationConstraint=$REGION > /dev/null; fi
fi
aws s3api put-public-access-block --region $REGION --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3 sync "$WORK/cards" "s3://$BUCKET/cards/" --region $REGION --content-type image/jpeg --only-show-errors

echo "== 3/3 package + deploy Lambda"
rm -rf build && mkdir build
cp lambda/handler.py lambda/rcs_cards.py catalog.json build/
pip3 install -q --upgrade --target build boto3   # current SDK: includes the RCS APIs
sam deploy --template-file template.yaml --stack-name venu-auto-demo-rcs-sender --region $REGION \
  --resolve-s3 --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset \
  --parameter-overrides "RcsAgentArn=$AGENT_ARN" "CardsBucket=$BUCKET" \
    "DefaultPhone=$DEFAULT_PHONE" "PresentationPhones=$PRESENTATION_PHONES" "ReservedConcurrency=${RESERVED:-0}" > /tmp/deploy-sender.log 2>&1 \
  || { tail -30 /tmp/deploy-sender.log; exit 1; }
echo "DEPLOYED venu-auto-demo-rcs-sender"
