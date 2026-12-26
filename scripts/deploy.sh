#!/usr/bin/env bash
# Ships the committed code to CodeBuild and both Lambdas, and the built website in web/out to its
# bucket. Run by GitHub Actions.
set -euo pipefail
cd "$(dirname "$0")/.."

name=hdb-resale-trends
account="$(aws sts get-caller-identity --query Account --output text)"
bucket="$name-data-$account"
site="$name-site-$account"
bundle="$(mktemp -d)/code.zip"
git archive --format=zip --output "$bundle" HEAD buildspec.yml requirements.txt dbt src

aws s3 cp --only-show-errors "$bundle" "s3://$bucket/code/source.zip"
for fn in ingest publish; do
  aws lambda update-function-code --function-name "$name-$fn" --zip-file "fileb://$bundle" \
    --query '[FunctionName, CodeSha256]' --output text
  aws lambda wait function-updated-v2 --function-name "$name-$fn"
done

# Files under _next/static have a hash in their name and never change. They go first, so a new page
# never asks for a file that is not there yet. Old ones stay for pages that are still open.
aws s3 cp --only-show-errors --recursive web/out/_next/static "s3://$site/_next/static" \
  --cache-control "public, max-age=31536000, immutable"
aws s3 cp --only-show-errors --recursive web/out "s3://$site" \
  --exclude "_next/static/*" --exclude "data/*" --cache-control "public, max-age=300"
