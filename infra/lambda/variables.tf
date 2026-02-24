variable "webhook_function_name" {
  description = "Webhook Lambda function name"
  type        = string
}

variable "batch_function_name" {
  description = "Batch Lambda function name"
  type        = string
}

variable "runtime" {
  description = "Lambda runtime"
  type        = string
}

variable "layer_name" {
  description = "Lambda layer name"
  type        = string
}

variable "lambda_role_arn" {
  description = "IAM role ARN for Lambda execution"
  type        = string
}

variable "environment" {
  description = "Non-secret environment variables for Lambda"
  type        = map(string)
}

variable "webhook_log_group_name" {
  description = "CloudWatch Log Group name for webhook Lambda"
  type        = string
}

variable "batch_log_group_name" {
  description = "CloudWatch Log Group name for batch Lambda"
  type        = string
}

variable "cloudwatch_logs_policy_id" {
  description = "CloudWatch Logs IAM policy ID (for dependency ordering)"
  type        = string
}

variable "ssm_line_channel_access_token" {
  description = "SSM parameter name for LINE channel access token"
  type        = string
}

variable "ssm_line_channel_secret" {
  description = "SSM parameter name for LINE channel secret"
  type        = string
}

variable "ssm_line_user_id" {
  description = "SSM parameter name for LINE user ID"
  type        = string
}

variable "ssm_clinic_url" {
  description = "SSM parameter name for clinic URL"
  type        = string
}
