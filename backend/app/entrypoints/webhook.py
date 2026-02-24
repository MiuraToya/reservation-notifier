"""LINE Webhook を受け取る Lambda エントリーポイント."""

import hashlib
import hmac
import json
import os
from base64 import b64decode, b64encode
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

from aws_lambda_powertools import Logger

from app.infra.dynamodb import DynamoDBUserRepository
from app.infra.eventbridge import EventBridgeScheduler
from app.infra.exceptions import InfraError
from app.infra.line import LineMessageSender
from app.port.repository import UserRepository
from app.port.scheduler import BatchScheduler
from app.port.sender import MessageSender
from app.usecase import check_status, start_monitoring, stop_monitoring

logger = Logger()


@dataclass(frozen=True)
class WebhookRequest:
    """LINE Webhook のリクエスト."""

    body: str
    signature: str


@dataclass(frozen=True)
class WebhookResponse:
    """LINE Webhook のレスポンス."""

    status_code: HTTPStatus
    body: str

    def to_dict(self) -> dict[str, int | str]:
        """Lambda 用の辞書に変換する."""
        return {"statusCode": self.status_code.value, "body": self.body}


def handle(
    *,
    request: WebhookRequest,
    sender: MessageSender,
    repo: UserRepository,
    scheduler: BatchScheduler,
) -> WebhookResponse:
    """LINE Webhook リクエストを処理する.

    署名検証後、イベントの種類に応じて適切なユースケースを呼び出す.

    Args:
        request: Webhook リクエスト (ボディ + 署名).
        sender: LINE メッセージ送信.
        repo: ユーザー状態の永続化.
        scheduler: バッチの定期実行制御.

    Returns:
        処理結果のレスポンス.
    """
    if not request.signature or not _verify_signature(request.body, request.signature):
        return WebhookResponse(HTTPStatus.FORBIDDEN, "Invalid signature")

    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        logger.warning("不正な JSON ボディ")
        return WebhookResponse(HTTPStatus.BAD_REQUEST, "Invalid JSON")

    events: list[dict[str, Any]] = payload.get("events", [])

    for event in events:
        reply_token: str = event.get("replyToken", "")
        event_type = event.get("type")

        try:
            if event_type == "message":
                message: dict[str, Any] = event.get("message", {})
                if message.get("type") == "text":
                    _handle_text_message(
                        sender=sender,
                        repo=repo,
                        scheduler=scheduler,
                        text=message["text"],
                        reply_token=reply_token,
                    )
        except InfraError:
            logger.exception("イベント処理中にインフラエラー発生")
            try:
                error_msg = "システムエラーが発生しました。しばらくしてからお試しください。"
                sender.reply_message(reply_token, error_msg)
            except InfraError:
                logger.exception("エラー返信の送信に失敗")

    return WebhookResponse(HTTPStatus.OK, "OK")


@logger.inject_lambda_context(clear_state=True)
def lambda_handler(event: dict[str, Any], _context: object) -> dict[str, int | str]:
    """AWS Lambda ハンドラ。実インフラを生成して handle() に委譲する."""
    body: str = event.get("body", "")
    if event.get("isBase64Encoded"):
        body = b64decode(body).decode()
    headers: dict[str, str] = event.get("headers", {})
    signature = headers.get("x-line-signature", "")
    response = handle(
        request=WebhookRequest(body=body, signature=signature),
        sender=LineMessageSender(),
        repo=DynamoDBUserRepository(),
        scheduler=EventBridgeScheduler(),
    )
    return response.to_dict()


def _verify_signature(body: str, signature: str) -> bool:
    """HMAC-SHA256 で LINE 署名を検証する."""
    secret = os.environ["LINE_CHANNEL_SECRET"]
    # LINE は body を HMAC-SHA256 で署名し Base64 エンコードしたものを送る
    expected = b64encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()).decode()
    return hmac.compare_digest(signature, expected)


_START_COMMANDS = {"開始", "受付開始", "利用開始"}
_STOP_COMMANDS = {"停止", "監視停止", "利用停止"}
_STATUS_COMMANDS = {"確認", "状況確認", "現在"}


def _handle_text_message(
    *,
    sender: MessageSender,
    repo: UserRepository,
    scheduler: BatchScheduler,
    text: str,
    reply_token: str,
) -> None:
    stripped = text.strip()

    if stripped in _START_COMMANDS:
        logger.info("テキストコマンド受信", command=stripped)
        sender.reply_message(reply_token, "予約番号を送ってください")
    elif stripped in _STOP_COMMANDS:
        logger.info("テキストコマンド受信", command=stripped)
        stop_monitoring.execute(
            reply_token=reply_token,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )
    elif stripped in _STATUS_COMMANDS:
        logger.info("テキストコマンド受信", command=stripped)
        check_status.execute(reply_token=reply_token, repo=repo, sender=sender)
    elif stripped.isdigit():
        logger.info("予約番号受信", reservation_number=int(stripped))
        start_monitoring.execute(
            reservation_number=int(stripped),
            reply_token=reply_token,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )
    else:
        logger.info("不明なテキスト受信", text=stripped)
        sender.reply_message(reply_token, "数字で予約番号を送ってください")
