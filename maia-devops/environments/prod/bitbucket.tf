data "tls_certificate" "bitbucket" {
  url = var.bitbucket_idp_url
}

resource "aws_iam_openid_connect_provider" "bitbucket" {
  url             = var.bitbucket_idp_url
  client_id_list  = [var.bitbucket_audience]
  thumbprint_list = [data.tls_certificate.bitbucket.certificates.0.sha1_fingerprint]
}

resource "aws_iam_role" "bitbucket" {
  name = "${local.prefix}-bitbucket-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRoleWithWebIdentity"
      Effect = "Allow"
      Principal = {
        Federated = [aws_iam_openid_connect_provider.bitbucket.arn]
      }
      Condition = {
        StringLike = {
          "${trimprefix(var.bitbucket_idp_url, "https://")}:sub" = "${var.bitbucket_repo_uuid}:{*}"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "bitbucket" {
  name = "${local.prefix}-bitbucket-policy"
  role = aws_iam_role.bitbucket.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = [
        "s3:DeleteObject",
        "s3:DeleteObjectVersion",
        "s3:GetBucketVersion",
        "s3:GetObject",
        "s3:GetObjectACL",
        "s3:GetObjectTagging",
        "s3:GetObjectVersion",
        "s3:GetObjectVersionTagging",
        "s3:ListBucket",
        "s3:ListBucketVersions",
        "s3:PutObject",
        "s3:PutObjectACL"
      ]
      Effect = "Allow"
      Resource = [
        aws_s3_bucket.source_code.arn,
        "${aws_s3_bucket.source_code.arn}/*"
      ]
    }]
  })
}
