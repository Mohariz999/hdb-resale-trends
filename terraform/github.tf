# Lets the main branch of this repository deploy code without stored AWS keys. The role can only
# replace the code bundle, the two Lambdas' code and the website's pages; infrastructure changes stay with Terraform.

# One provider exists per account; another project created it.
data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

data "aws_iam_policy_document" "deploy_assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    # The numeric IDs mean a different repository with the same name cannot deploy.
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:Mohariz999@168400633/hdb-resale-trends@1512531203:ref:refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "deploy" {
  name               = "${local.name}-github-deploy"
  assume_role_policy = data.aws_iam_policy_document.deploy_assume.json
}

data "aws_iam_policy_document" "deploy" {
  statement {
    sid       = "ReplaceBundle"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.data.arn}/${aws_s3_object.code.key}"]
  }
  statement {
    sid       = "UpdateLambdaCode"
    actions   = ["lambda:UpdateFunctionCode", "lambda:GetFunctionConfiguration", "lambda:GetFunction"]
    resources = [for f in aws_lambda_function.fn : f.arn]
  }
  statement {
    sid       = "UploadSite"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.site.arn}/*"]
  }
  # The website's data only comes from builds that passed.
  statement {
    sid       = "NeverTouchSiteData"
    effect    = "Deny"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.site.arn}/data/*"]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "deploy"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}
