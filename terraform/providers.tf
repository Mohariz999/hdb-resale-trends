# Credentials come from the environment, e.g. AWS_PROFILE=hdb-resale.
provider "aws" {
  region              = "ap-southeast-2"
  allowed_account_ids = ["210216792071"]

  default_tags {
    tags = {
      project = "hdb-resale-trends"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}
