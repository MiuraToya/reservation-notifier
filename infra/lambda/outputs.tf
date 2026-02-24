output "webhook_function_url" {
  description = "Webhook Lambda Function URL (configure in LINE Developer Console)"
  value       = aws_lambda_function_url.webhook.function_url
}

output "batch_function_arn" {
  description = "Batch Lambda function ARN"
  value       = aws_lambda_function.batch.arn
}

output "batch_function_name" {
  description = "Batch Lambda function name"
  value       = aws_lambda_function.batch.function_name
}
