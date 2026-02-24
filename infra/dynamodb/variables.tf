variable "user_status_table_name" {
  description = "DynamoDB table name for UserStatus"
  type        = string
}

variable "global_status_cache_table_name" {
  description = "DynamoDB table name for GlobalStatusCache"
  type        = string
}

variable "lambda_role_id" {
  description = "IAM role ID for Lambda execution role"
  type        = string
}
