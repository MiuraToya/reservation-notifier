"""DynamoDB を使ったユーザー状態・グローバル状態の永続化."""

import os
import time
from typing import Any

import boto3
from aws_lambda_powertools import Logger
from botocore.exceptions import ClientError

from app.domain.global_status import GlobalStatus
from app.domain.user_status import UserStatus
from app.infra.exceptions import RepositoryError

logger = Logger(child=True)

_REGION_KEY = "AWS_REGION"


class DynamoDBUserRepository:
    """DynamoDB による UserRepository の実装."""

    def get_user_status(self) -> UserStatus:
        try:
            table = boto3.resource("dynamodb", region_name=os.environ[_REGION_KEY]).Table(
                os.environ["USER_STATUS_TABLE"]
            )
            resp = table.get_item(Key={"pk": "me"})
        except ClientError as e:
            logger.exception("DynamoDB 操作に失敗", operation="get_user_status")
            msg = "Failed to get user status from DynamoDB"
            raise RepositoryError(msg) from e

        item = resp.get("Item")
        if item is None:
            msg = "User status item not found (pk='me')"
            raise RepositoryError(msg)
        return UserStatus(
            reservation_number=int(item["reservation_number"]),
            is_active=bool(item["is_active"]),
            last_notified_number=int(item["last_notified_number"]),
            updated_at=int(item["updated_at"]),
        )

    def update_user_status(
        self,
        *,
        is_active: bool | None = None,
        reservation_number: int | None = None,
        last_notified_number: int | None = None,
    ) -> None:
        """指定されたフィールドのみを DynamoDB の UpdateExpression で部分更新する."""
        # None でない引数だけ SET 句に組み立てる
        expressions = []
        values: dict[str, Any] = {}
        names: dict[str, str] = {}

        if is_active is not None:
            # is_active は DynamoDB の予約語のため ExpressionAttributeNames で別名を使う
            expressions.append("#ia = :ia")
            values[":ia"] = is_active
            names["#ia"] = "is_active"

        if reservation_number is not None:
            expressions.append("reservation_number = :rn")
            values[":rn"] = reservation_number

        if last_notified_number is not None:
            expressions.append("last_notified_number = :ln")
            values[":ln"] = last_notified_number

        expressions.append("updated_at = :ua")
        values[":ua"] = int(time.time())

        kwargs: dict[str, Any] = {
            "Key": {"pk": "me"},
            "UpdateExpression": "SET " + ", ".join(expressions),
            "ExpressionAttributeValues": values,
        }
        if names:
            kwargs["ExpressionAttributeNames"] = names

        try:
            table = boto3.resource("dynamodb", region_name=os.environ[_REGION_KEY]).Table(
                os.environ["USER_STATUS_TABLE"]
            )
            table.update_item(**kwargs)
        except ClientError as e:
            logger.exception("DynamoDB 操作に失敗", operation="update_user_status")
            msg = "Failed to update user status in DynamoDB"
            raise RepositoryError(msg) from e

    def save_global_status(self, current_number: int) -> None:
        try:
            table = boto3.resource("dynamodb", region_name=os.environ[_REGION_KEY]).Table(
                os.environ["GLOBAL_STATUS_CACHE_TABLE"]
            )
            table.put_item(
                Item={
                    "pk": "current_status",
                    "current_number": current_number,
                    "last_fetch_at": int(time.time()),
                }
            )
        except ClientError as e:
            logger.exception("DynamoDB 操作に失敗", operation="save_global_status")
            msg = "Failed to save global status to DynamoDB"
            raise RepositoryError(msg) from e

    def get_global_status(self) -> GlobalStatus | None:
        try:
            table = boto3.resource("dynamodb", region_name=os.environ[_REGION_KEY]).Table(
                os.environ["GLOBAL_STATUS_CACHE_TABLE"]
            )
            resp = table.get_item(Key={"pk": "current_status"})
            item = resp.get("Item")
            if item is None:
                return None
            return GlobalStatus(
                current_number=int(item["current_number"]),
                last_fetch_at=int(item["last_fetch_at"]),
            )
        except ClientError as e:
            logger.exception("DynamoDB 操作に失敗", operation="get_global_status")
            msg = "Failed to get global status from DynamoDB"
            raise RepositoryError(msg) from e
