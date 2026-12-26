terraform {
  required_version = ">= 1.11"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.7"
    }
  }

  # An existing state bucket, shared with other projects; this one has its own key.
  backend "s3" {
    bucket       = "sg-carpark-tfstate-210216792071"
    key          = "hdb-resale-trends/terraform.tfstate"
    region       = "ap-southeast-2"
    encrypt      = true
    use_lockfile = true
  }
}
