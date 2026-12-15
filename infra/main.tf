terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

variable "endpoint" {
  description = "Floci locally; set to \"\" (and drop the fake keys) for real AWS"
  default     = "http://localhost:4566"
}

provider "aws" {
  region                      = "us-east-1"
  access_key                  = "test"
  secret_key                  = "test"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true
  endpoints {
    s3  = var.endpoint
    sts = var.endpoint
  }
}

locals {
  buckets = ["fairquote-data", "mlflow-artifacts", "fairquote-predictions", "fairquote-monitoring"]
}

resource "aws_s3_bucket" "this" {
  for_each = toset(local.buckets)
  bucket   = each.value
}

# Keep old versions of the dataset: a deleted or overwritten file can be recovered.
resource "aws_s3_bucket_versioning" "data" {
  bucket = aws_s3_bucket.this["fairquote-data"].id
  versioning_configuration { status = "Enabled" }
}

output "buckets" { value = [for b in aws_s3_bucket.this : b.bucket] }
