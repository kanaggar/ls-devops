# CodeBuild role
resource "aws_iam_role" "build" {
  name = "${local.prefix}-codebuild-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "codebuild.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "build" {
  name = "${local.prefix}-codebuild-policy"
  role = aws_iam_role.build.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = [
        "s3:PutObject",
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:GetBucketAcl",
        "s3:GetBucketLocation"
      ]
      Effect = "Allow"
      Resource = [
        aws_s3_bucket.artifact.arn,
        "${aws_s3_bucket.artifact.arn}/*"
      ]
    }, {
      Action = [
        "s3:ListBucket",
        "s3:GetBucketAcl",
        "s3:GetBucketLocation"
      ]
      Effect = "Allow"
      Resource = [
        aws_s3_bucket.source_code.arn
      ]
    }, {
      Action = [
        "kms:GenerateDataKey",
        "kms:Decrypt"
      ]
      Effect   = "Allow"
      Resource = "*"
    }, {
      Action = [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ]
      Effect = "Allow"
      Resource = [
        "arn:aws:logs:${var.region}:${var.account_id}:log-group:/aws/codebuild/${local.prefix}-*",
        "arn:aws:logs:${var.region}:${var.account_id}:log-group:/aws/codebuild/${local.prefix}-*:*"
      ]
    }, {
      Action = [
        "ecr:BatchCheckLayerAvailability",
        "ecr:CompleteLayerUpload",
        "ecr:GetAuthorizationToken",
        "ecr:InitiateLayerUpload",
        "ecr:PutImage",
        "ecr:UploadLayerPart"
      ]
      Effect   = "Allow"
      Resource = "*"
    }]
  })
}

# CodePipeline role
resource "aws_iam_role" "pipeline" {
  name = "${local.prefix}-codepipeline-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "codepipeline.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "pipeline" {
  name = "${local.prefix}-codepipeline-policy"
  role = aws_iam_role.pipeline.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "codepipeline:*",
        "s3:*",
        "codebuild:*",
        "sns:*",
        "ecs:*",
        "lambda:*",
        "iam:PassRole"
      ]
      Resource = "*"
    }]
  })
}

# EventBridge role
resource "aws_iam_role" "event" {
  name = "${local.prefix}-eventbridge-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "events.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "event" {
  name = "${local.prefix}-eventbridge-policy"
  role = aws_iam_role.event.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "codepipeline:StartPipelineExecution"
      ]
      Resource = [
        for str in ["${local.prefix}-backend-maia",
          "${local.prefix}-backend-matrix",
          "${local.prefix}-frontend",
        ] : "arn:aws:codepipeline:${var.region}:${var.account_id}:${str}-pipeline"
      ]
    }]
  })
}
