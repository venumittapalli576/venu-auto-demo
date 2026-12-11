#!/usr/bin/env bash
# Deploy the card Lambda with a public Function URL. Run from AWS CloudShell (us-east-1).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p src
cp lambda_function.py vehicles.py ../real/catalog.json src/
sam deploy \
  --template-file web-template.yaml \
  --stack-name venu-auto-demo-web \
  --region us-east-1 \
  --resolve-s3 \
  --capabilities CAPABILITY_IAM \
  --no-confirm-changeset \
  --no-fail-on-empty-changeset \
  --parameter-overrides "ReservedConcurrency=${RESERVED:-0}" > /tmp/deploy-web.log 2>&1 || { tail -30 /tmp/deploy-web.log; exit 1; }
URL=$(aws cloudformation describe-stacks --stack-name venu-auto-demo-web --region us-east-1 \
  --query "Stacks[0].Outputs[?OutputKey=='ChatApiUrl'].OutputValue" --output text)
echo "CHAT_API_URL=$URL"
echo "--- smoke test ---"
curl -s -X POST "$URL" -H 'content-type: application/json' -H 'origin: https://venumittapalli576.github.io' -d '{"text":"compare atlas and tiguan"}' | head -c 300; echo
echo "--- without the site origin (expect 403) ---"
curl -s -o /dev/null -w '%{http_code}\n' -X POST "$URL" -H 'content-type: application/json' -d '{"text":"hi"}'
