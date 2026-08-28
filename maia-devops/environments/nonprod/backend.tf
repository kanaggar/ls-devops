terraform {
  backend "s3" {
    bucket         = "maia-terraform-remote-state-lfs"
    key            = "nonprod/cicd.tfstate"
    region         = "us-east-1"
    dynamodb_table = "maia-terraform-remote-state-locks-lfs"
  }
}
