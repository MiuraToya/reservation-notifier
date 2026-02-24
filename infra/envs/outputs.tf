output "webhook_function_url" {
  description = "Webhook URL to configure in LINE Developer Console"
  value       = module.lambda.webhook_function_url
}

output "user_status_table_name" {
  description = "DynamoDB table name for UserStatus"
  value       = module.dynamodb.user_status_table_name
}

output "global_status_cache_table_name" {
  description = "DynamoDB table name for GlobalStatusCache"
  value       = module.dynamodb.global_status_cache_table_name
}

output "eventbridge_rule_name" {
  description = "EventBridge rule name"
  value       = module.eventbridge.rule_name
}
