resource "aws_cloudwatch_event_rule" "scraping_batch" {
  name                = var.rule_name
  description         = "Triggers batch Lambda every 1 minute for clinic scraping"
  schedule_expression = "rate(1 minute)"
  state               = "DISABLED"
}

resource "aws_cloudwatch_event_target" "batch_lambda" {
  rule = aws_cloudwatch_event_rule.scraping_batch.name
  arn  = var.batch_function_arn
}

resource "aws_lambda_permission" "eventbridge" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = var.batch_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.scraping_batch.arn
}

resource "aws_iam_role_policy" "eventbridge" {
  name = "eventbridge-access"
  role = var.lambda_role_id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "events:EnableRule",
        "events:DisableRule",
      ]
      Resource = aws_cloudwatch_event_rule.scraping_batch.arn
    }]
  })
}
