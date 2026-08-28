# function
data "archive_file" "lambda" {
  count       = var.has_clear_cache ? 1 : 0
  type        = "zip"
  source_file = "${path.module}/template/lambda.py"
  output_path = "${path.module}/template/clear_cache.zip"
}

resource "aws_lambda_function" "clear_cache" {
  count            = var.has_clear_cache ? 1 : 0
  filename         = data.archive_file.lambda[0].output_path
  source_code_hash = data.archive_file.lambda[0].output_base64sha256
  function_name    = var.lambda_func_clear_cache
  description      = "Invlidate cache for CloudFront distrbution"
  role             = aws_iam_role.clear_cache[0].arn
  handler          = "lambda.lambda_handler"
  runtime          = "python3.9"
  timeout          = "60"
  memory_size      = 128
}

# execution role
resource "aws_iam_role" "clear_cache" {
  count = var.has_clear_cache ? 1 : 0
  name  = "${var.lambda_func_clear_cache}-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "clear_cache" {
  count = var.has_clear_cache ? 1 : 0
  name  = "${var.lambda_func_clear_cache}-policy"
  role  = aws_iam_role.clear_cache[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = [
        "logs:*"
      ]
      Effect   = "Allow"
      Resource = "arn:aws:logs:*:*:*"
      }, {
      Action = [
        "codepipeline:PutJobSuccessResult",
        "codepipeline:PutJobFailureResult",
        "cloudfront:CreateInvalidation",
      ]
      Effect   = "Allow"
      Resource = "*"
    }]
  })
}

