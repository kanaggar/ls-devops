terraform {
  required_version = "~>1.10.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.70.0"
    }
    tls = {
      source  = "hashicorp/tls"
      version = "4.0.6"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      application = upper(var.project)
      environment = var.env
      created_by  = "Terraform"
      department  = "DevOps"
    }
  }
}
