variable "region" {
  type        = string
  description = "Region of resources deployment."
  default     = "us-east-1"
}

variable "organization" {
  type        = string
  description = "The organization name."
  default     = "lfs"
}

variable "project" {
  type        = string
  description = "Name of the project."
  default     = "maia"
}

variable "account_id" {
  type        = string
  description = "An identifier for AWS account."
}

variable "env" {
  type        = string
  description = "Environment of deployment."
}

variable "bitbucket_idp_url" {
  type        = string
  description = "Bitbucket's base path to OpenID connect."
}

variable "bitbucket_audience" {
  type        = string
  description = "Bitbucket OIDC audience."
}

variable "bitbucket_repo_uuid" {
  type        = string
  description = "Bitbucket repository UUID."
}

variable "notification_email_address" {
  type        = string
  description = "Email address used for pipeline notification."
  default     = "ayuldash@lifescan.com"
}
