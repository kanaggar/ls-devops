# artifact bucket
resource "aws_s3_bucket" "artifact" {
  bucket = local.artifact_bucket
}

resource "aws_s3_bucket_versioning" "config" {
  bucket = aws_s3_bucket.artifact.id
  versioning_configuration {
    status = "Enabled"
  }
}

# source bucket for buildspec
resource "aws_s3_bucket" "source_code" {
  bucket = local.source_bucket
}

resource "aws_s3_bucket_versioning" "source_code" {
  bucket = aws_s3_bucket.source_code.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_notification" "source_code" {
  bucket      = aws_s3_bucket.source_code.id
  eventbridge = true
}
