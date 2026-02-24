resource "aws_cloudwatch_log_group" "webhook" {
  name              = var.webhook_log_group_name
  retention_in_days = var.retention_in_days
}

resource "aws_cloudwatch_log_group" "batch" {
  name              = var.batch_log_group_name
  retention_in_days = var.retention_in_days
}

resource "aws_iam_role_policy" "cloudwatch_logs" {
  name = "cloudwatch-logs"
  role = var.lambda_role_id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "logs:CreateLogStream",
        "logs:PutLogEvents",
      ]
      Resource = [
        "${aws_cloudwatch_log_group.webhook.arn}:*",
        "${aws_cloudwatch_log_group.batch.arn}:*",
      ]
    }]
  })
}
