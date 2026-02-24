terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.0"
    }
  }

  backend "s3" {
    bucket       = "reservation-watcher-tfstate"
    key          = "terraform.tfstate"
    region       = "ap-northeast-1"
    profile      = "reservation-watcher"
    use_lockfile = true
  }
}

provider "aws" {
  region  = local.region
  profile = "reservation-watcher"

  default_tags {
    tags = {
      Project   = local.project
      ManagedBy = "terraform"
    }
  }
}

# ==============================================================================
# IAM Role (shared by all Lambda functions)
# ==============================================================================

resource "aws_iam_role" "lambda_exec" {
  name = "${local.project}-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

# ==============================================================================
# Modules
# ==============================================================================

module "dynamodb" {
  source = "../dynamodb"

  user_status_table_name         = local.user_status_table_name
  global_status_cache_table_name = local.global_status_cache_table_name
  lambda_role_id                 = aws_iam_role.lambda_exec.id
}

module "cloudwatch" {
  source = "../cloudwatch"

  webhook_log_group_name = local.webhook_log_group_name
  batch_log_group_name   = local.batch_log_group_name
  retention_in_days      = local.log_retention_days
  lambda_role_id         = aws_iam_role.lambda_exec.id
}

module "lambda" {
  source = "../lambda"

  webhook_function_name = local.webhook_function_name
  batch_function_name   = local.batch_function_name
  runtime               = local.lambda_runtime
  layer_name            = local.layer_name
  lambda_role_arn       = aws_iam_role.lambda_exec.arn

  environment = {
    USER_STATUS_TABLE         = module.dynamodb.user_status_table_name
    GLOBAL_STATUS_CACHE_TABLE = module.dynamodb.global_status_cache_table_name
    EVENTBRIDGE_RULE_NAME     = local.eventbridge_rule_name
    POWERTOOLS_SERVICE_NAME   = local.project
  }

  webhook_log_group_name    = module.cloudwatch.webhook_log_group_name
  batch_log_group_name      = module.cloudwatch.batch_log_group_name
  cloudwatch_logs_policy_id = module.cloudwatch.policy_id

  ssm_line_channel_access_token = local.ssm_line_channel_access_token
  ssm_line_channel_secret       = local.ssm_line_channel_secret
  ssm_line_user_id              = local.ssm_line_user_id
  ssm_clinic_url                = local.ssm_clinic_url
}

module "eventbridge" {
  source = "../eventbridge"

  rule_name           = local.eventbridge_rule_name
  batch_function_arn  = module.lambda.batch_function_arn
  batch_function_name = module.lambda.batch_function_name
  lambda_role_id      = aws_iam_role.lambda_exec.id
}
