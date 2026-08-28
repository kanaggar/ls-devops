# Backend pipeline - maia
module "backend_maia_pipeline" {
  source                 = "../../modules/pipeline"
  name                   = "${local.prefix}-backend-maia"
  description            = "A MAIA backend application"
  artifact_bucket        = aws_s3_bucket.artifact.id
  pipeline_role_arn      = aws_iam_role.pipeline.arn
  eventbridge_role_arn   = aws_iam_role.event.arn
  build_role_arn         = aws_iam_role.build.arn
  build_compute_image    = local.builder_config.compute_image
  build_compute_type     = local.builder_config.compute_type
  build_environment_type = local.builder_config.environment_type
  build_environment_variables = concat(
    local.pipeline_config.backend.environment_variables, [{
      name  = "IMAGE_REPOSITORY_NAME"
      value = "${local.pipeline_config.backend.ecr_repository_pfx}-maia"
      }, {
      name  = "CONTAINER_NAME"
      value = "${local.pipeline_config.backend.ecs_name_pfx}-container"
    }]
  )
  source_stage_configuration = {
    bucket     = aws_s3_bucket.source_code.id
    object_key = "backend-maia.zip"
  }
  has_admin_approval         = true
  notification_email_address = var.notification_email_address
  deploy_stages_configuration = {
    Deploy = {
      name     = "DeployECS"
      provider = "ECS"
      category = "Deploy"
      configuration = {
        ClusterName = "${local.pipeline_config.backend.ecs_name_pfx}-cluster"
        ServiceName = "${local.pipeline_config.backend.ecs_name_pfx}-service"
      }
    }
  }
}

# Backend pipeline - matrix
module "backend_matrix_pipeline" {
  source                 = "../../modules/pipeline"
  name                   = "${local.prefix}-backend-matrix"
  description            = "A Matrix backend application"
  artifact_bucket        = aws_s3_bucket.artifact.id
  pipeline_role_arn      = aws_iam_role.pipeline.arn
  eventbridge_role_arn   = aws_iam_role.event.arn
  build_role_arn         = aws_iam_role.build.arn
  build_compute_image    = local.builder_config.compute_image
  build_compute_type     = local.builder_config.compute_type
  build_environment_type = local.builder_config.environment_type
  build_environment_variables = concat(
    local.pipeline_config.backend.environment_variables, [{
      name  = "IMAGE_REPOSITORY_NAME"
      value = "${local.pipeline_config.backend.ecr_repository_pfx}-matrix"
      }, {
      name  = "CONTAINER_NAME"
      value = "${local.pipeline_config.backend.ecs_name_pfx}-workflows-container"
    }]
  )
  source_stage_configuration = {
    bucket     = aws_s3_bucket.source_code.id
    object_key = "backend-matrix.zip"
  }
  has_admin_approval         = true
  notification_email_address = var.notification_email_address
  deploy_stages_configuration = {
    Deploy = {
      name     = "DeployECS"
      provider = "ECS"
      category = "Deploy"
      configuration = {
        ClusterName = "${local.pipeline_config.backend.ecs_name_pfx}-cluster"
        ServiceName = "${local.pipeline_config.backend.ecs_name_pfx}-workflows-service"
      }
    }
  }
}
