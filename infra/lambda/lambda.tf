# ==============================================================================
# SSM Parameter Store (secrets)
# ==============================================================================

data "aws_ssm_parameter" "line_channel_access_token" {
  name            = var.ssm_line_channel_access_token
  with_decryption = true
}

data "aws_ssm_parameter" "line_channel_secret" {
  name            = var.ssm_line_channel_secret
  with_decryption = true
}

data "aws_ssm_parameter" "line_user_id" {
  name            = var.ssm_line_user_id
  with_decryption = true
}

data "aws_ssm_parameter" "clinic_url" {
  name            = var.ssm_clinic_url
  with_decryption = true
}

# ==============================================================================
# Lambda Code ZIP
# ==============================================================================

data "archive_file" "lambda_code" {
  type        = "zip"
  source_dir  = "${path.module}/../../backend"
  output_path = "${path.module}/../.build/lambda_code.zip"

  excludes = [
    "tests",
    "pyproject.toml",
    "uv.lock",
    "README.md",
    "main.py",
    ".venv",
    "__pycache__",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
  ]
}

# ==============================================================================
# Lambda Layer (pre-built by `make build-layer`)
# ==============================================================================

resource "aws_lambda_layer_version" "deps" {
  layer_name          = var.layer_name
  filename            = "${path.module}/../.build/layer.zip"
  source_code_hash    = filebase64sha256("${path.module}/../.build/layer.zip")
  compatible_runtimes = [var.runtime]
}

# ==============================================================================
# Lambda Functions
# ==============================================================================

locals {
  environment = merge(var.environment, {
    LINE_CHANNEL_ACCESS_TOKEN = data.aws_ssm_parameter.line_channel_access_token.value
    LINE_CHANNEL_SECRET       = data.aws_ssm_parameter.line_channel_secret.value
    LINE_USER_ID              = data.aws_ssm_parameter.line_user_id.value
    CLINIC_URL                = data.aws_ssm_parameter.clinic_url.value
  })
}

resource "aws_lambda_function" "webhook" {
  function_name    = var.webhook_function_name
  role             = var.lambda_role_arn
  handler          = "app.entrypoints.webhook.lambda_handler"
  runtime          = var.runtime
  filename         = data.archive_file.lambda_code.output_path
  source_code_hash = data.archive_file.lambda_code.output_base64sha256
  timeout          = 30
  memory_size      = 128

  layers = [aws_lambda_layer_version.deps.arn]

  environment {
    variables = local.environment
  }

  logging_config {
    log_group  = var.webhook_log_group_name
    log_format = "JSON"
  }

}

resource "aws_lambda_function" "batch" {
  function_name    = var.batch_function_name
  role             = var.lambda_role_arn
  handler          = "app.entrypoints.batch.lambda_handler"
  runtime          = var.runtime
  filename         = data.archive_file.lambda_code.output_path
  source_code_hash = data.archive_file.lambda_code.output_base64sha256
  timeout          = 60
  memory_size      = 128

  layers = [aws_lambda_layer_version.deps.arn]

  environment {
    variables = local.environment
  }

  logging_config {
    log_group  = var.batch_log_group_name
    log_format = "JSON"
  }

}

# ==============================================================================
# Lambda Function URL (webhook endpoint for LINE)
# ==============================================================================

resource "aws_lambda_function_url" "webhook" {
  function_name      = aws_lambda_function.webhook.function_name
  authorization_type = "NONE"
}

resource "aws_lambda_permission" "function_url_public" {
  statement_id           = "FunctionURLAllowPublicAccess"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.webhook.function_name
  principal              = "*"
  function_url_auth_type = "NONE"
}

# NOTE: Lambda の「パブリックアクセスをブロック」は AWS Console から手動で無効化する必要がある。
# AWS SDK/CLI が PutPublicAccessBlockConfig をまだサポートしていないため。
# 手順: Lambda コンソール → reservation-watcher-webhook → 設定 → 関数 URL
#       → パブリックアクセスのブロック → 編集 → 両方のチェックを外す → 保存
# 参考: https://github.com/hashicorp/terraform-provider-aws/issues/39396
