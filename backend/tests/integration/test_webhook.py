"""Webhook処理の統合テスト.

LINE Webhook -> handle() -> DynamoDB/EventBridge/LINE返信 の全フローをテストする.
handle() を直接呼び出し、BDD形式で検証する.
LINE APIはFakeMessageSenderをDI注入、AWS系はmotoで実際に近い形で検証する.
"""

import hashlib
import hmac
import json
from base64 import b64encode
from decimal import Decimal
from http import HTTPStatus
from typing import Any

import boto3
import pytest

from app.entrypoints.webhook import WebhookRequest, WebhookResponse, handle
from app.infra.dynamodb import DynamoDBUserRepository
from app.infra.eventbridge import EventBridgeScheduler
from tests.fakes import FailingMessageSender, FailingUserRepository, FakeMessageSender

_SIGNING_SECRET = "test-secret"  # noqa: S105


def _sign(body: str, secret: str = _SIGNING_SECRET) -> str:
    return b64encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()).decode()


def _text_message_event(text: str, user_id: str = "U1234567890") -> dict[str, Any]:
    return {
        "destination": "Uxxxxx",
        "events": [
            {
                "type": "message",
                "timestamp": 1000000000000,
                "source": {"type": "user", "userId": user_id},
                "replyToken": "reply-token-123",
                "message": {"type": "text", "id": "msg-123", "text": text},
            }
        ],
    }


def _call_webhook(
    payload: dict[str, Any], sender: FakeMessageSender, *, signature: str | None = None
) -> WebhookResponse:
    body = json.dumps(payload)
    sig = signature if signature is not None else _sign(body)
    return handle(
        request=WebhookRequest(body=body, signature=sig),
        sender=sender,
        repo=DynamoDBUserRepository(),
        scheduler=EventBridgeScheduler(),
    )


def _setup_user_status(
    *,
    reservation_number: int = 0,
    is_active: bool = False,
    last_notified_number: int = 0,
) -> None:
    table = boto3.resource("dynamodb", region_name="ap-northeast-1").Table("UserStatus")
    table.put_item(
        Item={
            "pk": "me",
            "reservation_number": reservation_number,
            "is_active": is_active,
            "last_notified_number": last_notified_number,
            "updated_at": 0,
        }
    )


def _get_user_status() -> dict[str, Any]:
    table = boto3.resource("dynamodb", region_name="ap-northeast-1").Table("UserStatus")
    item: dict[str, Any] = table.get_item(Key={"pk": "me"})["Item"]
    return item


def _get_eventbridge_rule_state() -> str:
    client = boto3.client("events", region_name="ap-northeast-1")
    rule = client.describe_rule(Name="scraping-batch-rule")
    return str(rule["State"])


def _setup_global_status(current_number: int) -> None:
    table = boto3.resource("dynamodb", region_name="ap-northeast-1").Table("GlobalStatusCache")
    table.put_item(
        Item={
            "pk": "current_status",
            "current_number": current_number,
            "last_fetch_at": 1730000000,
        }
    )


@pytest.fixture
def sender() -> FakeMessageSender:
    return FakeMessageSender()


@pytest.mark.usefixtures("aws")
class TestWebhookStartFlow:
    """利用開始フロー."""

    def test_given_user_taps_start_when_text_received_then_bot_asks_for_number(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: ユーザーがリッチメニューの「開始」をタップする.

        When: LINEから「開始」テキストが送信される.
        Then: Botが「予約番号を送ってください」と返信する.
        """
        # Given
        _setup_user_status()

        # When
        result = _call_webhook(_text_message_event("開始"), sender)

        # Then
        assert result.status_code == HTTPStatus.OK
        assert len(sender.reply_messages) == 1
        assert "予約番号" in sender.reply_messages[0][1]

    def test_given_user_sends_reservation_number_when_received_then_monitoring_starts(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: ユーザーが予約番号入力待ちの状態.

        When: ユーザーが「57」とメッセージ送信する.
        Then: 予約番号57番で監視が開始される.
        Then: バッチの定期実行が有効化される.
        Then: Botが確認メッセージを返信する.
        """
        # Given
        _setup_user_status()

        # When
        result = _call_webhook(_text_message_event("57"), sender)

        # Then
        assert result.status_code == HTTPStatus.OK

        user_status = _get_user_status()
        assert user_status["reservation_number"] == Decimal(57)
        assert user_status["is_active"] is True

        assert _get_eventbridge_rule_state() == "ENABLED"

        assert len(sender.reply_messages) == 1
        assert "57" in sender.reply_messages[0][1]

    def test_given_user_sends_unknown_text_when_received_then_bot_asks_for_number(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: ユーザーがコマンドでも数字でもないテキストを送信する.

        When: 「こんにちは」が送信される.
        Then: Botがエラーメッセージを返信する.
        Then: 監視は開始されない.
        """
        # Given
        _setup_user_status()

        # When
        result = _call_webhook(_text_message_event("こんにちは"), sender)

        # Then
        assert result.status_code == HTTPStatus.OK
        assert len(sender.reply_messages) == 1

        user_status = _get_user_status()
        assert user_status["is_active"] is False


@pytest.mark.usefixtures("aws")
class TestWebhookStopFlow:
    """利用停止フロー."""

    def test_given_monitoring_active_when_user_sends_stop_then_monitoring_stops(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: ユーザーが予約番号57番で監視中.

        When: ユーザーがリッチメニューの「停止」をタップする.
        Then: 監視が停止される.
        Then: バッチの定期実行が無効化される.
        Then: Botが停止確認メッセージを返信する.
        """
        # Given
        events = boto3.client("events", region_name="ap-northeast-1")
        events.enable_rule(Name="scraping-batch-rule")
        _setup_user_status(reservation_number=57, is_active=True, last_notified_number=52)

        # When
        result = _call_webhook(_text_message_event("停止"), sender)

        # Then
        assert result.status_code == HTTPStatus.OK

        user_status = _get_user_status()
        assert user_status["is_active"] is False

        assert _get_eventbridge_rule_state() == "DISABLED"

        assert len(sender.reply_messages) == 1
        assert "停止" in sender.reply_messages[0][1]

    def test_given_already_stopped_when_user_sends_stop_then_no_error(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: 既に監視が停止されている状態.

        When: ユーザーが再度「停止」を送信する.
        Then: エラーにならず正常に処理される.
        """
        # Given
        _setup_user_status(is_active=False)

        # When
        result = _call_webhook(_text_message_event("停止"), sender)

        # Then
        assert result.status_code == HTTPStatus.OK
        user_status = _get_user_status()
        assert user_status["is_active"] is False


@pytest.mark.usefixtures("aws")
class TestWebhookStatusFlow:
    """現在番号確認フロー."""

    def test_given_number_data_exists_when_user_sends_status_then_bot_replies_current_number(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: 現在の呼び出し番号が52番まで進んでいる.

        When: ユーザーが「確認」を送信する.
        Then: Botが「現在の呼び出し番号: 52番」と返信する.
        """
        # Given
        _setup_user_status(reservation_number=57, is_active=True)
        _setup_global_status(current_number=52)

        # When
        result = _call_webhook(_text_message_event("確認"), sender)

        # Then
        assert result.status_code == HTTPStatus.OK
        assert len(sender.reply_messages) == 1
        assert "52" in sender.reply_messages[0][1]

    def test_given_no_data_yet_when_user_sends_status_then_bot_replies_no_data(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: まだ一度もバッチが実行されておらず、データがない.

        When: ユーザーが「確認」を送信する.
        Then: Botが「まだデータがない」旨を返信する.
        """
        # Given
        _setup_user_status()

        # When
        result = _call_webhook(_text_message_event("確認"), sender)

        # Then
        assert result.status_code == HTTPStatus.OK
        assert len(sender.reply_messages) == 1


@pytest.mark.usefixtures("aws")
class TestWebhookFullUserJourney:
    """ユーザーの一連の操作フロー."""

    def test_user_journey_from_start_to_stop(self, sender: FakeMessageSender) -> None:
        """Given: 初めて利用するユーザー.

        When: 利用開始 -> 予約番号57を入力 -> 現在の番号確認 -> 利用停止 の順に操作する.
        Then: 各ステップでBotが適切に応答する.
        Then: 最終的に監視が停止される.
        """
        # Given
        _setup_user_status()

        # Step 1: 「開始」を送信 → Botが予約番号を聞く
        result = _call_webhook(_text_message_event("開始"), sender)
        assert result.status_code == HTTPStatus.OK
        assert len(sender.reply_messages) == 1
        assert "予約番号" in sender.reply_messages[0][1]

        # Step 2: 予約番号57を送信 → 監視開始
        result = _call_webhook(_text_message_event("57"), sender)
        assert result.status_code == HTTPStatus.OK
        user = _get_user_status()
        assert user["reservation_number"] == Decimal(57)
        assert user["is_active"] is True
        assert _get_eventbridge_rule_state() == "ENABLED"

        # Step 3: 「確認」を送信 → 45番が表示される
        _setup_global_status(current_number=45)
        result = _call_webhook(_text_message_event("確認"), sender)
        assert result.status_code == HTTPStatus.OK
        assert "45" in sender.reply_messages[2][1]

        # Step 4: 「停止」を送信 → 監視停止
        result = _call_webhook(_text_message_event("停止"), sender)
        assert result.status_code == HTTPStatus.OK
        user = _get_user_status()
        assert user["is_active"] is False
        assert _get_eventbridge_rule_state() == "DISABLED"


@pytest.mark.usefixtures("aws")
class TestWebhookSignatureValidation:
    """不正なリクエストの検証."""

    def test_given_tampered_request_when_webhook_called_then_rejected(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: 改ざんされた(不正な署名の)リクエスト.

        When: Webhookが呼ばれる.
        Then: リクエストが拒否される(403).
        """
        # Given / When
        result = _call_webhook(_text_message_event("開始"), sender, signature="invalid-signature")

        # Then
        assert result.status_code == HTTPStatus.FORBIDDEN

    def test_given_missing_signature_when_webhook_called_then_rejected(
        self, sender: FakeMessageSender
    ) -> None:
        """Given: 署名ヘッダーがないリクエスト.

        When: Webhookが呼ばれる.
        Then: リクエストが拒否される(403).
        """
        # Given / When
        result = _call_webhook(_text_message_event("開始"), sender, signature="")

        # Then
        assert result.status_code == HTTPStatus.FORBIDDEN


@pytest.mark.usefixtures("aws")
class TestWebhookErrorHandling:
    """インフラ障害時のエラーハンドリング."""

    def test_given_invalid_json_when_webhook_called_then_returns_400(self) -> None:
        """Given: 不正な JSON ボディのリクエスト.

        When: Webhook が呼ばれる.
        Then: 400 Bad Request が返される.
        """
        body = "not-json"
        sig = _sign(body)
        result = handle(
            request=WebhookRequest(body=body, signature=sig),
            sender=FakeMessageSender(),
            repo=DynamoDBUserRepository(),
            scheduler=EventBridgeScheduler(),
        )

        assert result.status_code == HTTPStatus.BAD_REQUEST

    def test_given_infra_failure_when_processing_event_then_returns_200_with_error_reply(
        self,
    ) -> None:
        """Given: DynamoDB が障害中.

        When: ユーザーが予約番号を送信する.
        Then: 200 OK が返される (LINE のリトライを防止).
        Then: エラーメッセージがユーザーに返信される.
        """
        _setup_user_status()
        sender = FakeMessageSender()
        body = json.dumps(_text_message_event("57"))
        sig = _sign(body)
        result = handle(
            request=WebhookRequest(body=body, signature=sig),
            sender=sender,
            repo=FailingUserRepository(),
            scheduler=EventBridgeScheduler(),
        )

        assert result.status_code == HTTPStatus.OK
        assert len(sender.reply_messages) == 1
        assert "システムエラー" in sender.reply_messages[0][1]

    def test_given_infra_failure_and_reply_failure_then_still_returns_200(
        self,
    ) -> None:
        """Given: DynamoDB と LINE API の両方が障害中.

        When: ユーザーが予約番号を送信する.
        Then: エラー返信も失敗するが、200 OK が返される.
        """
        _setup_user_status()
        body = json.dumps(_text_message_event("57"))
        sig = _sign(body)
        result = handle(
            request=WebhookRequest(body=body, signature=sig),
            sender=FailingMessageSender(),
            repo=FailingUserRepository(),
            scheduler=EventBridgeScheduler(),
        )

        assert result.status_code == HTTPStatus.OK
