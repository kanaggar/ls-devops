resource "aws_codepipeline" "pipeline" {
  name          = "${var.name}-pipeline"
  role_arn      = var.pipeline_role_arn
  pipeline_type = var.pipeline_type

  artifact_store {
    type     = "S3"
    location = var.artifact_bucket

    dynamic "encryption_key" {
      for_each = var.kms_key != null ? [1] : []
      content {
        id   = var.kms_key
        type = "KMS"
      }
    }
  }

  stage {
    name = "Source"

    action {
      name             = "Source"
      category         = "Source"
      owner            = "AWS"
      provider         = "S3"
      version          = 1
      output_artifacts = ["SourceOutput"]
      configuration = {
        S3Bucket                    = var.source_stage_configuration.bucket
        S3ObjectKey                 = var.source_stage_configuration.object_key
        PollForSourceChanges        = false
      }
    }
  }

  dynamic "stage" {
    for_each = var.has_admin_approval ? [1] : []

    content {
      name = "ManualApproval"

      action {
        name     = "ManualApproval"
        category = "Approval"
        owner    = "AWS"
        provider = "Manual"
        version  = 1
        configuration = {
          NotificationArn = aws_sns_topic.approval.arn
          CustomData      = "Approve to continue to build stage."
        }
      }
    }
  }

  stage {
    name = "Build"

    action {
      name             = "Build"
      category         = "Build"
      owner            = "AWS"
      provider         = "CodeBuild"
      input_artifacts  = ["SourceOutput"]
      output_artifacts = ["BuildOutput"]
      version          = 1
      configuration = {
        ProjectName          = aws_codebuild_project.pipeline.name
        EnvironmentVariables = jsonencode(var.build_environment_variables)
      }
    }
  }

  dynamic "stage" {
    for_each = var.deploy_stages_configuration

    content {
      name = stage.key

      action {
        name            = stage.value["name"]
        category        = stage.value["category"]
        provider        = stage.value["provider"]
        owner           = try(stage.value["owner"], "AWS")
        version         = 1
        input_artifacts = ["BuildOutput"]
        configuration   = stage.value["configuration"]
      }
    }
  }
}

resource "aws_codestarnotifications_notification_rule" "notify" {
  name           = "${var.name}-notification-rule"
  detail_type    = "BASIC"
  resource       = aws_codepipeline.pipeline.arn
  event_type_ids = [
    "codepipeline-pipeline-pipeline-execution-started",
    "codepipeline-pipeline-pipeline-execution-failed",
    "codepipeline-pipeline-pipeline-execution-succeeded"
  ]
  target {
    address = aws_sns_topic.notify.arn
  }
}
