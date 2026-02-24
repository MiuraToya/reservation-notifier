output "user_status_table_name" {
  description = "UserStatus DynamoDB table name"
  value       = aws_dynamodb_table.user_status.name
}

output "global_status_cache_table_name" {
  description = "GlobalStatusCache DynamoDB table name"
  value       = aws_dynamodb_table.global_status_cache.name
}

output "user_status_table_arn" {
  description = "UserStatus DynamoDB table ARN"
  value       = aws_dynamodb_table.user_status.arn
}

output "global_status_cache_table_arn" {
  description = "GlobalStatusCache DynamoDB table ARN"
  value       = aws_dynamodb_table.global_status_cache.arn
}
