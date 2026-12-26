output "data_bucket" {
  value = aws_s3_bucket.data.id
}

output "build_project" {
  value = aws_codebuild_project.build.name
}
