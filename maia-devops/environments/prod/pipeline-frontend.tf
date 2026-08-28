# Frontend pipeline
module "frontend_pipeline" {
  source                 = "../../modules/pipeline"
  name                   = "${local.prefix}-frontend"
  description            = "A MAIA Frontend application"
  artifact_bucket        = aws_s3_bucket.artifact.id
  pipeline_role_arn      = aws_iam_role.pipeline.arn
  eventbridge_role_arn   = aws_iam_role.event.arn
  build_role_arn         = aws_iam_role.build.arn
  build_compute_image    = local.builder_config.compute_image
  build_compute_type     = local.builder_config.compute_type
  build_environment_type = local.builder_config.environment_type
  build_environment_variables = local.pipeline_config.frontend.environment_variables
  source_stage_configuration = {
    bucket     = aws_s3_bucket.source_code.id
    object_key = "frontend.zip"
  }
  has_clear_cache         = true
  lambda_func_clear_cache = local.pipeline_config.frontend.lambda_func
  has_admin_approval = true
  notification_email_address = var.notification_email_address
  deploy_stages_configuration = {
    Deploy = {
      name     = "DeployS3"
      provider = "S3"
      category = "Deploy"
      configuration = {
        BucketName = local.pipeline_config.frontend.bucket_name
        Extract    = "true"
      }
    }
    InvalidateCache = {
      name     = "InvalidateCloudFrontCache"
      category = "Invoke"
      provider = "Lambda"
      configuration = {
        FunctionName = local.pipeline_config.frontend.lambda_func
        UserParameters = jsonencode({
          distributionId = local.pipeline_config.frontend.cloudfront_distribution_id
          objectPaths    = local.pipeline_config.frontend.cloudfront_object_paths
        })
      }
    }
  }
}
