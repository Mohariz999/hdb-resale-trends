#!/usr/bin/env bash
# Ships the committed code to CodeBuild and both Lambdas. Run by GitHub Actions.
set -euo pipefail
cd "$(dirname "$0")/.."

name=hdb-resale-trends
bucket="$name-data-$(aws sts get-caller-identity --query Account --output text)"
bundle="$(mktemp -d)/code.zip"
git archive --format=zip --output "$bundle" HEAD buildspec.yml requirements.txt dbt src

aws s3 cp --only-show-errors "$bundle" "s3://$bucket/code/source.zip"
for fn in ingest publish; do
  aws lambda update-function-code --function-name "$name-$fn" --zip-file "fileb://$bundle" \
    --query '[FunctionName, CodeSha256]' --output text
  aws lambda wait function-updated-v2 --function-name "$name-$fn"
done
