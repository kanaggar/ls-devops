locals {
  prefix          = "${var.organization}-${var.project}-${var.env}-cicd"
  artifact_bucket = "${local.prefix}-artifact-bucket"
  source_bucket   = "${local.prefix}-source-bucket"
  builder_config = {
    environment_type = "LINUX_CONTAINER"
    compute_type     = "BUILD_GENERAL1_SMALL"
    compute_image    = "aws/codebuild/amazonlinux2-x86_64-standard:5.0"
  }
  pipeline_config = {
    frontend = {
      bucket_name                = "workflows-nonprod-lfs"
      lambda_func                = "${var.organization}-${var.project}-clear-cache-func"
      cloudfront_distribution_id = "E244AR4RAP0YF8"
      cloudfront_object_paths    = ["/*"]
      environment_variables = [{
        name = "BUILD_ENV"
        value = var.env
      }]
    }
    backend = {
      environment_variables = [{
        name  = "AWS_DEFAULT_REGION"
        value = var.region
        }, {
        name  = "AWS_ACCOUNT_ID"
        value = var.account_id
        }, {
        name  = "IMAGE_TAG"
        value = "latest"
      }]
      ecr_repository_pfx = "${var.project}-${var.env}-ecr"
      ecs_name_pfx       = "${var.project}-${var.env}-ecs"
    }
  }
}
