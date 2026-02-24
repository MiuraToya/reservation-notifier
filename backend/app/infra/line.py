"""LINE Messaging API を使ったメッセージ送信の実装."""

import os

from aws_lambda_powertools import Logger
from linebot.v3.messaging import (
    ApiClient,
    Configuration,
    MessagingApi,
    PushMessageRequest,
    ReplyMessageRequest,
    TextMessage,
)
from linebot.v3.messaging.exceptions import ApiException

from app.infra.exceptions import NotificationError

logger = Logger(child=True)


class LineMessageSender:
    """LINE Messaging API による MessageSender 実装."""

    def __init__(self) -> None:
        config = Configuration(access_token=os.environ["LINE_CHANNEL_ACCESS_TOKEN"])
        self._api = MessagingApi(ApiClient(config))
        self._user_id = os.environ["LINE_USER_ID"]

    def push_message(self, text: str) -> None:
        try:
            self._api.push_message(
                PushMessageRequest(
                    to=self._user_id,
                    messages=[TextMessage(text=text)],
                )
            )
        except ApiException as e:
            logger.exception("LINE API 呼び出しに失敗")
            msg = "Failed to push LINE message"
            raise NotificationError(msg) from e

    def reply_message(self, reply_token: str, text: str) -> None:
        try:
            self._api.reply_message(
                ReplyMessageRequest(
                    reply_token=reply_token,
                    messages=[TextMessage(text=text)],
                )
            )
        except ApiException as e:
            logger.exception("LINE API 呼び出しに失敗")
            msg = "Failed to reply LINE message"
            raise NotificationError(msg) from e
