#!/usr/bin/env bash
# Deploy the Venu Auto Demo Connect stack. Run from AWS CloudShell (us-east-1).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p src
cp lambda_function.py vehicles.py src/
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
ALIAS="venu-auto-demo-${ACCOUNT: -4}"
echo "Deploying with Connect instance alias: $ALIAS"
sam deploy \
  --template-file template.yaml \
  --stack-name venu-auto-demo-connect \
  --region us-east-1 \
  --resolve-s3 \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides "InstanceAlias=$ALIAS" \
  --no-confirm-changeset \
  --no-fail-on-empty-changeset
aws cloudformation describe-stacks --stack-name venu-auto-demo-connect --region us-east-1 \
  --query "Stacks[0].Outputs" --output table
