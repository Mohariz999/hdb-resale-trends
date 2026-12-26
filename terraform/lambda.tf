# The ingest and publish Lambdas. Both use the same bundle as CodeBuild (build.tf).
# After the first apply, GitHub Actions ships code changes, so Terraform ignores them.

locals {
  functions = {
    ingest = {
      description = "Checks data.gov.sg for new data and saves an accepted snapshot"
      memory      = 1024
      timeout     = 300
    }
    publish = {
      description = "Makes a finished build the current version"
      memory      = 256
      timeout     = 60
    }
  }
}

resource "aws_cloudwatch_log_group" "fn" {
  for_each          = local.functions
  name              = "/aws/lambda/${local.name}-${each.key}"
  retention_in_days = 14
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "fn" {
  for_each           = local.functions
  name               = "${local.name}-${each.key}"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "fn" {
  for_each = local.functions

  statement {
    sid       = "WriteLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.fn[each.key].arn}:*"]
  }

  # Without ListBucket, S3 answers 403 instead of 404 for a missing object.
  statement {
    sid       = "TellMissingFromForbidden"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.data.arn]
  }

  statement {
    sid     = "Read"
    actions = ["s3:GetObject"]
    resources = each.key == "ingest" ? [
      "${aws_s3_bucket.data.arn}/raw/*",
      "${aws_s3_bucket.data.arn}/published/latest.json",
    ] : ["${aws_s3_bucket.data.arn}/builds/*"]
  }

  statement {
    sid     = "Write"
    actions = ["s3:PutObject"]
    resources = each.key == "ingest" ? ["${aws_s3_bucket.data.arn}/raw/*"] : [
      "${aws_s3_bucket.data.arn}/published/*",
      "${aws_s3_bucket.site.arn}/data/*",
    ]
  }
}

resource "aws_iam_role_policy" "fn" {
  for_each = local.functions
  name     = each.key
  role     = aws_iam_role.fn[each.key].id
  policy   = data.aws_iam_policy_document.fn[each.key].json
}

resource "aws_lambda_function" "fn" {
  for_each      = local.functions
  function_name = "${local.name}-${each.key}"
  description   = each.value.description
  role          = aws_iam_role.fn[each.key].arn
  handler       = "hdb.${each.key}.handler"
  runtime       = "python3.12"
  architectures = ["arm64"]
  memory_size   = each.value.memory
  timeout       = each.value.timeout

  filename         = data.archive_file.code.output_path
  source_code_hash = data.archive_file.code.output_base64sha256

  environment {
    variables = merge(
      {
        DATA_BUCKET = aws_s3_bucket.data.id
        PYTHONPATH  = "/var/task/src"
      },
      each.key == "publish" ? { SITE_BUCKET = aws_s3_bucket.site.id } : {},
    )
  }

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }

  depends_on = [aws_cloudwatch_log_group.fn, aws_iam_role_policy.fn]
}
