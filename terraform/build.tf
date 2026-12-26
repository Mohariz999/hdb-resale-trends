# CodeBuild runs the dbt build: it starts a small machine, runs buildspec.yml and stops.
# The state machine sets RAW_KEY and BUILD_ID for each run.

locals {
  root = abspath("${path.root}/..")
  code_files = setunion(
    ["buildspec.yml", "requirements.txt", "dbt/dbt_project.yml", "dbt/profiles.yml"],
    [for f in fileset(local.root, "src/**/*.py") : f],
    [for f in fileset(local.root, "dbt/{models,macros,tests}/**/*.{sql,yml}") : f],
  )
}

data "archive_file" "code" {
  type             = "zip"
  output_path      = "${path.root}/.build/code.zip"
  output_file_mode = "0644" # same zip hash on every machine

  dynamic "source" {
    for_each = local.code_files
    content {
      filename = source.value
      content  = file("${local.root}/${source.value}")
    }
  }
}

resource "aws_s3_object" "code" {
  bucket      = aws_s3_bucket.data.id
  key         = "code/source.zip"
  source      = data.archive_file.code.output_path
  source_hash = data.archive_file.code.output_sha256

  # GitHub Actions replaces the bundle on every deploy.
  lifecycle {
    ignore_changes = [source, source_hash, tags_all]
  }
}

resource "aws_cloudwatch_log_group" "build" {
  name              = "/aws/codebuild/${local.name}-build"
  retention_in_days = 14
}

data "aws_iam_policy_document" "build_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["codebuild.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceArn"
      values   = ["arn:aws:codebuild:${local.region}:${local.account_id}:project/${local.name}-build"]
    }
  }
}

resource "aws_iam_role" "build" {
  name               = "${local.name}-build"
  assume_role_policy = data.aws_iam_policy_document.build_assume.json
}

data "aws_iam_policy_document" "build" {
  statement {
    sid       = "ReadCodeAndSnapshots"
    actions   = ["s3:GetObject", "s3:GetObjectVersion"]
    resources = ["${aws_s3_bucket.data.arn}/code/*", "${aws_s3_bucket.data.arn}/raw/*"]
  }
  # The previous version: its baseline snapshot and the revisions found so far.
  statement {
    sid       = "ReadPublished"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.data.arn}/published/*"]
  }
  # Without ListBucket, S3 answers 403 instead of 404 when nothing is published yet.
  statement {
    sid       = "TellMissingFromForbidden"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.data.arn]
  }
  statement {
    sid       = "WriteBuilds"
    actions   = ["s3:PutObject", "s3:AbortMultipartUpload"]
    resources = ["${aws_s3_bucket.data.arn}/builds/*"]
  }
  statement {
    sid       = "WriteLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.build.arn}:*"]
  }
}

resource "aws_iam_role_policy" "build" {
  name   = "build"
  role   = aws_iam_role.build.id
  policy = data.aws_iam_policy_document.build.json
}

resource "aws_codebuild_project" "build" {
  name                   = "${local.name}-build"
  description            = "Builds and tests the dbt models from one raw snapshot"
  service_role           = aws_iam_role.build.arn
  build_timeout          = 15 # minutes
  concurrent_build_limit = 1

  source {
    type     = "S3"
    location = "${aws_s3_bucket.data.id}/${aws_s3_object.code.key}"
  }

  artifacts {
    type = "NO_ARTIFACTS"
  }

  environment {
    type         = "ARM_CONTAINER"
    compute_type = "BUILD_GENERAL1_SMALL"
    image        = "aws/codebuild/amazonlinux-aarch64-standard:3.0"

    environment_variable {
      name  = "DATA_BUCKET"
      value = aws_s3_bucket.data.id
    }
  }

  logs_config {
    cloudwatch_logs {
      group_name = aws_cloudwatch_log_group.build.name
    }
  }
}
