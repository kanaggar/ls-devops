terraform {
  backend "s3" {
    bucket         = "maia-iac-prod-remote-state-lfs"
    key            = "prod/cicd.tfstate"
    region         = "us-east-1"
    dynamodb_table = "maia-iac-prod-remote-state-locks-lfs"
  }
}
