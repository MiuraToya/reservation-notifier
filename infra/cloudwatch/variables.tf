variable "webhook_log_group_name" {
  description = "CloudWatch Log Group name for webhook Lambda"
  type        = string
}

variable "batch_log_group_name" {
  description = "CloudWatch Log Group name for batch Lambda"
  type        = string
}

variable "retention_in_days" {
  description = "Log retention period in days"
  type        = number
}

variable "lambda_role_id" {
  description = "IAM role ID for Lambda execution role"
  type        = string
}
