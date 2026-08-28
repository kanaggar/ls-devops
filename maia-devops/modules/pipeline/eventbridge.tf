resource "aws_cloudwatch_event_rule" "pipeline" {
  name        = "${var.name}-rule"
  description = "S3 call via EventBridge"
  event_pattern = jsonencode({
    source = ["aws.s3"]
    detail-type = ["Object Created"]
    detail = {
      bucket = {
        name = [var.source_stage_configuration.bucket]
      }
      object = {
        key = [var.source_stage_configuration.object_key]
      }
    }
  })
}

resource "aws_cloudwatch_event_target" "pipeline" {
  rule      = aws_cloudwatch_event_rule.pipeline.name
  target_id = aws_codepipeline.pipeline.id
  arn       = aws_codepipeline.pipeline.arn
  role_arn  = var.eventbridge_role_arn
}
