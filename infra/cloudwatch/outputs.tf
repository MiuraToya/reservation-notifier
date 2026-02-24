output "webhook_log_group_name" {
  description = "Webhook Lambda log group name"
  value       = aws_cloudwatch_log_group.webhook.name
}

output "batch_log_group_name" {
  description = "Batch Lambda log group name"
  value       = aws_cloudwatch_log_group.batch.name
}

output "webhook_log_group_arn" {
  description = "Webhook Lambda log group ARN"
  value       = aws_cloudwatch_log_group.webhook.arn
}

output "batch_log_group_arn" {
  description = "Batch Lambda log group ARN"
  value       = aws_cloudwatch_log_group.batch.arn
}

output "policy_id" {
  description = "CloudWatch Logs IAM policy ID (for dependency ordering)"
  value       = aws_iam_role_policy.cloudwatch_logs.id
}
