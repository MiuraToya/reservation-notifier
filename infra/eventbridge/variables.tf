variable "rule_name" {
  description = "EventBridge rule name"
  type        = string
}

variable "batch_function_arn" {
  description = "Batch Lambda function ARN"
  type        = string
}

variable "batch_function_name" {
  description = "Batch Lambda function name"
  type        = string
}

variable "lambda_role_id" {
  description = "IAM role ID for Lambda execution role"
  type        = string
}
