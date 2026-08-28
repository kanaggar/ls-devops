variable "name" {
  type        = string
  description = "Name of the project."
}

# CodePipeline
variable "pipeline_role_arn" {
  type        = string
  description = "IAM role ARN for CodePipeline."
}

variable "pipeline_type" {
  type        = string
  description = "Type of CodePipeline pipeline."
  default     = "V2"
}

variable "artifact_bucket" {
  type        = string
  description = "The name of the S3 bucket used as artifact storage."
}

variable "kms_key" {
  type        = string
  description = "Optionally added for s3 and KMS Encryption if no cross account modules."
  default     = null
}

variable "source_stage_configuration" {
  type = object({
    bucket     = string
    object_key = string
  })
  description = "Confiugration for source action in Codepipeline."
}

variable "has_admin_approval" {
  type        = bool
  description = "To allow manual approve for admins before deploying stages."
  default     = false
}

variable "deploy_stages_configuration" {
  type = map(object({
    name          = string
    category      = string
    provider      = string
    configuration = map(any)

  }))
  description = "Configuration for deploy action in CodePipeline."
}

# EventBridge
variable "eventbridge_role_arn" {
  type        = string
  description = "IAM role ARN for EventBridge."
}

# CodeBuild
variable "description" {
  type        = string
  description = "Description for CodeBuild project."
}

variable "build_role_arn" {
  type        = string
  description = "IAM role ARN for CodeBuild."
}

variable "build_project_artifacts" {
  type        = string
  description = "Build project output artifact."
  default     = "CODEPIPELINE"
}

variable "build_project_source" {
  type        = string
  description = "Build project input source."
  default     = "CODEPIPELINE"
}

variable "build_compute_type" {
  type        = string
  description = "Compute resources used by build project."
}

variable "build_compute_image" {
  type        = string
  description = "Docker image used for build project."
}

variable "build_environment_type" {
  type        = string
  description = "Build environment type."
}

variable "build_buildspec_location" {
  type        = string
  description = "Location of Buildspec files as a secondary source."
  default     = null
}

variable "build_environment_variables" {
  type        = list(any)
  description = "List of environment variables used in build stage."
  default     = []
}

# Lambda
variable "has_clear_cache" {
  type        = bool
  description = "To allow creating flush cache Lambda function."
  default     = false
}

variable "lambda_func_clear_cache" {
  type        = string
  description = "The name of Lambda function used for cache invalidation."
  default     = null
}

# notification
variable "notification_email_address" {
  type        = string
  description = "An email address to receive notifications on CodePipeline execution."
}
