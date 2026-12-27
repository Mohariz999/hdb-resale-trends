# Daily run: ingest -> (new data?) -> build and test -> publish. Any failure sends an email and
# keeps incomplete builds out of the public and private pointers.

locals {
  state_machine_arn = "arn:aws:states:${local.region}:${local.account_id}:stateMachine:${local.name}"
  on_failure        = [{ ErrorEquals = ["States.ALL"], ResultPath = "$.failure", Next = "SendAlert" }]
  lambda_retry = {
    ErrorEquals     = ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException", "Lambda.TooManyRequestsException"]
    IntervalSeconds = 5
    MaxAttempts     = 3
    BackoffRate     = 2
  }
}

resource "aws_sfn_state_machine" "daily" {
  name     = local.name
  role_arn = aws_iam_role.states.arn

  definition = jsonencode({
    Comment        = "Daily HDB resale build. Input {} for a normal run, or {\"raw_key\": \"raw/...\"} to replay a stored snapshot."
    StartAt        = "Ingest"
    TimeoutSeconds = 7200
    States = {
      Ingest = {
        Type     = "Task"
        Resource = aws_lambda_function.fn["ingest"].arn
        Retry = [
          local.lambda_retry,
          # data.gov.sg is down or slow: wait 5, then 10, then 20 minutes. A file that breaks the
          # contract is not retried.
          { ErrorEquals = ["SourceError"], IntervalSeconds = 300, MaxAttempts = 3, BackoffRate = 2 },
        ]
        Catch = local.on_failure
        Next  = "NewData"
      }
      NewData = {
        Type    = "Choice"
        Choices = [{ Variable = "$.changed", BooleanEquals = true, Next = "Build" }]
        Default = "NothingToDo"
      }
      NothingToDo = { Type = "Succeed" }
      Build = {
        Type     = "Task"
        Resource = "arn:aws:states:::codebuild:startBuild.sync"
        Parameters = {
          ProjectName = aws_codebuild_project.build.name
          EnvironmentVariablesOverride = [
            { Name = "RAW_KEY", "Value.$" = "$.raw_key" },
            { Name = "BUILD_ID", "Value.$" = "$.build_id" },
          ]
        }
        TimeoutSeconds = 1800
        ResultPath     = null
        Catch = concat(
          [{ ErrorEquals = ["States.TaskFailed"], ResultPath = "$.failure", Next = "ReadBuildFailure" }],
          local.on_failure,
        )
        Next = "Publish"
      }
      # CodeBuild reports a failure as a page of JSON. Pick out the link to the log for the email.
      ReadBuildFailure = {
        Type       = "Pass"
        Parameters = { "Build.$" = "States.StringToJson($.failure.Cause)" }
        ResultPath = "$.details"
        Next       = "SendBuildAlert"
      }
      SendBuildAlert = {
        Type     = "Task"
        Resource = "arn:aws:states:::sns:publish"
        Parameters = {
          TopicArn    = aws_sns_topic.alerts.arn
          Subject     = "HDB resale pipeline failed: build or data tests"
          "Message.$" = "States.Format('The build or one of its data tests failed. The published data was not changed.\n\nSnapshot: {}\nRun: {}\n\nThe log shows which test failed (search for FAIL):\n{}', $.raw_key, $$.Execution.Name, $.details.Build.Build.Logs.DeepLink)"
        }
        ResultPath = null
        Next       = "Failed"
      }
      Publish = {
        Type     = "Task"
        Resource = aws_lambda_function.fn["publish"].arn
        Retry    = [local.lambda_retry]
        Catch    = local.on_failure
        End      = true
      }
      SendAlert = {
        Type     = "Task"
        Resource = "arn:aws:states:::sns:publish"
        Parameters = {
          TopicArn    = aws_sns_topic.alerts.arn
          Subject     = "HDB resale pipeline failed"
          "Message.$" = "States.Format('Check the execution history. If publishing failed, the website and tables may point to different complete builds.\n\nRun: {}\nError: {}\n\nDetails: {}', $$.Execution.Name, $.failure.Error, $.failure.Cause)"
        }
        ResultPath = null
        Next       = "Failed"
      }
      Failed = { Type = "Fail", ErrorPath = "$.failure.Error", CausePath = "$.failure.Cause" }
    }
  })
}

data "aws_iam_policy_document" "states_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }
    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [local.state_machine_arn]
    }
  }
}

resource "aws_iam_role" "states" {
  name               = "${local.name}-states"
  assume_role_policy = data.aws_iam_policy_document.states_assume.json
}

data "aws_iam_policy_document" "states" {
  statement {
    sid       = "RunLambdas"
    actions   = ["lambda:InvokeFunction"]
    resources = [for f in aws_lambda_function.fn : f.arn]
  }
  statement {
    sid       = "RunBuild"
    actions   = ["codebuild:StartBuild", "codebuild:StopBuild", "codebuild:BatchGetBuilds"]
    resources = [aws_codebuild_project.build.arn]
  }
  # Step Functions uses this managed rule to hear when a build finishes.
  statement {
    sid       = "WaitForBuild"
    actions   = ["events:PutTargets", "events:PutRule", "events:DescribeRule"]
    resources = ["arn:aws:events:${local.region}:${local.account_id}:rule/StepFunctionsGetEventForCodeBuildStartBuildRule"]
  }
  statement {
    sid       = "SendAlerts"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.alerts.arn]
  }
}

resource "aws_iam_role_policy" "states" {
  name   = "states"
  role   = aws_iam_role.states.id
  policy = data.aws_iam_policy_document.states.json
}

# --- Schedule ----------------------------------------------------------------------------

data "aws_iam_policy_document" "scheduler_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${local.name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume.json
}

data "aws_iam_policy_document" "scheduler" {
  statement {
    actions   = ["states:StartExecution"]
    resources = [aws_sfn_state_machine.daily.arn]
  }
}

resource "aws_iam_role_policy" "scheduler" {
  name   = "start"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.scheduler.json
}

# data.gov.sg refreshes this dataset at about 02:10 Singapore time.
resource "aws_scheduler_schedule" "daily" {
  name                         = "${local.name}-daily"
  schedule_expression          = "cron(0 6 * * ? *)"
  schedule_expression_timezone = "Asia/Singapore"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_sfn_state_machine.daily.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = "{}"
  }
}
