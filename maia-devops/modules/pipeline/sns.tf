resource "aws_sns_topic" "approval" {
  name = "${var.name}-approval"
}

# email notification
resource "aws_sns_topic" "notify" {
  name = "${var.name}-notification"
}

resource "aws_sns_topic_subscription" "notify" {
  topic_arn              = aws_sns_topic.notify.arn
  protocol               = "email"
  endpoint               = var.notification_email_address
}

data "aws_iam_policy_document" "notify" {
  statement {
    actions = ["sns:Publish"]
    principals {
      type        = "Service"
      identifiers = ["codestar-notifications.amazonaws.com"]
    }
    resources = [aws_sns_topic.notify.arn]
  }
}

resource "aws_sns_topic_policy" "notify" {
  arn    = aws_sns_topic.notify.arn
  policy = data.aws_iam_policy_document.notify.json
}
