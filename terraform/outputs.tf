output "data_bucket" {
  value = aws_s3_bucket.data.id
}

output "build_project" {
  value = aws_codebuild_project.build.name
}

output "state_machine_arn" {
  value = aws_sfn_state_machine.daily.arn
}

output "deploy_role_arn" {
  value = aws_iam_role.deploy.arn
}

output "site_bucket" {
  value = aws_s3_bucket.site.id
}

output "site_url" {
  value = "https://${aws_cloudfront_distribution.site.domain_name}"
}
