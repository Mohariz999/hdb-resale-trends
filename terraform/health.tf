# Only the main branch of this repository can request the read-only health role.
resource "aws_iam_role" "health" {
  name               = "${local.name}-github-health"
  assume_role_policy = data.aws_iam_policy_document.deploy_assume.json
}

data "aws_iam_policy_document" "health" {
  statement {
    actions   = ["states:ListExecutions"]
    resources = [aws_sfn_state_machine.daily.arn]
  }
  statement {
    actions   = ["scheduler:GetSchedule"]
    resources = [aws_scheduler_schedule.daily.arn]
  }
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.data.arn}/published/latest.json"]
  }
  statement {
    actions   = ["cloudwatch:DescribeAlarms"]
    resources = [aws_cloudwatch_metric_alarm.no_success.arn]
  }
}

resource "aws_iam_role_policy" "health" {
  name   = "health"
  role   = aws_iam_role.health.id
  policy = data.aws_iam_policy_document.health.json
}
