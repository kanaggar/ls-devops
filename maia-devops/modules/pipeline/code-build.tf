resource "aws_codebuild_project" "pipeline" {
  name         = "${var.name}-build"
  description  = var.description
  service_role = var.build_role_arn

  artifacts {
    type = var.build_project_artifacts
  }

  environment {
    compute_type = var.build_compute_type
    image        = var.build_compute_image
    type         = var.build_environment_type
  }

  source {
    type      = var.build_project_source
    buildspec = var.build_buildspec_location
  }
}
