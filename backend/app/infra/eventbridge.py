"""EventBridge を使ったバッチスケジューラの実装."""

import os

import boto3
from aws_lambda_powertools import Logger
from botocore.exceptions import ClientError

from app.infra.exceptions import SchedulerError

logger = Logger(child=True)


class EventBridgeScheduler:
    """EventBridge ルールの有効/無効を切り替える BatchScheduler 実装."""

    def enable(self) -> None:
        try:
            boto3.client("events", region_name=os.environ["AWS_REGION"]).enable_rule(
                Name=os.environ["EVENTBRIDGE_RULE_NAME"]
            )
            logger.info("EventBridge ルールを有効化")
        except ClientError as e:
            logger.exception("EventBridge ルール操作に失敗")
            msg = "Failed to enable EventBridge rule"
            raise SchedulerError(msg) from e

    def disable(self) -> None:
        try:
            boto3.client("events", region_name=os.environ["AWS_REGION"]).disable_rule(
                Name=os.environ["EVENTBRIDGE_RULE_NAME"]
            )
            logger.info("EventBridge ルールを無効化")
        except ClientError as e:
            logger.exception("EventBridge ルール操作に失敗")
            msg = "Failed to disable EventBridge rule"
            raise SchedulerError(msg) from e
