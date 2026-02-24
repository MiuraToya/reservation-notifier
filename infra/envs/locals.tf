locals {
  project = "reservation-watcher"
  region  = "ap-northeast-1"

  # DynamoDB
  user_status_table_name         = "${local.project}-user-status"
  global_status_cache_table_name = "${local.project}-global-status-cache"

  # EventBridge
  eventbridge_rule_name = "scraping-batch-rule"

  # Lambda
  webhook_function_name = "${local.project}-webhook"
  batch_function_name   = "${local.project}-batch"
  lambda_runtime        = "python3.13"
  layer_name            = "${local.project}-deps"

  # SSM Parameter Store paths
  ssm_line_channel_access_token = "/reservation-watcher/LINE_CHANNEL_ACCESS_TOKEN"
  ssm_line_channel_secret       = "/reservation-watcher/LINE_CHANNEL_SECRET"
  ssm_line_user_id              = "/reservation-watcher/LINE_USER_ID"
  ssm_clinic_url                = "/reservation-watcher/CLINIC_URL"

  # CloudWatch
  webhook_log_group_name = "/aws/lambda/${local.webhook_function_name}"
  batch_log_group_name   = "/aws/lambda/${local.batch_function_name}"
  log_retention_days     = 14

}
