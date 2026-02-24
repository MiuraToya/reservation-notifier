"""バッチ処理の統合テスト.

スクレイピング -> DynamoDB更新 -> 通知判定 -> LINE通知 の全フローをテストする.
moto で DynamoDB/EventBridge をモック、ClinicPageFetcher/MessageSender は
フェイク実装をDI注入して検証する.
"""

from decimal import Decimal
from typing import Any

import boto3
import pytest

from app.entrypoints.batch import handle
from app.infra.dynamodb import DynamoDBUserRepository
from app.infra.eventbridge import EventBridgeScheduler
from app.infra.exceptions import InfraError
from tests.conftest import load_fixture
from tests.fakes import (
    FailingClinicPageFetcher,
    FailingMessageSender,
    FakeClinicPageFetcher,
    FakeMessageSender,
)

EXPECTED_TOTAL_NOTIFICATIONS = 6


def _setup_user_status(
    *,
    reservation_number: int,
    is_active: bool = True,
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


def _get_global_status() -> dict[str, Any]:
    table = boto3.resource("dynamodb", region_name="ap-northeast-1").Table("GlobalStatusCache")
    item: dict[str, Any] = table.get_item(Key={"pk": "current_status"})["Item"]
    return item


def _get_eventbridge_rule_state() -> str:
    client = boto3.client("events", region_name="ap-northeast-1")
    rule = client.describe_rule(Name="scraping-batch-rule")
    return str(rule["State"])


def _run_batch(
    *,
    fetcher: FakeClinicPageFetcher | FailingClinicPageFetcher,
    sender: FakeMessageSender,
) -> None:
    handle(
        fetcher=fetcher,
        sender=sender,
        repo=DynamoDBUserRepository(),
        scheduler=EventBridgeScheduler(),
    )


@pytest.mark.usefixtures("aws")
class TestBatchNotificationFlow:
    """バッチ実行による段階通知フロー."""

    def test_given_5_people_ahead_when_batch_runs_then_user_receives_5_before_notification(
        self,
    ) -> None:
        """Given: ユーザーの予約番号は57番で、現在の呼び出しは52番(あと5人).

        When: バッチが実行される.
        Then: 「あと5人」の通知がユーザーに届く.
        Then: 現在の呼び出し番号が保存される.
        """
        _setup_user_status(reservation_number=57, last_notified_number=0)
        html = load_fixture("current_number_52.html")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 1
        assert "あと5人" in sender.push_messages[0]

        global_status = _get_global_status()
        assert global_status["current_number"] == Decimal(52)

    def test_given_2_people_ahead_when_batch_runs_then_user_receives_imminent_notification(
        self,
    ) -> None:
        """Given: ユーザーの予約番号は57番で、現在の呼び出しは55番(あと2人).

        When: バッチが実行される.
        Then: 「あと2人、まもなく呼ばれます」の通知がユーザーに届く.
        """
        _setup_user_status(reservation_number=57, last_notified_number=54)
        html = load_fixture("current_number_52.html").replace("52", "55")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 1
        assert "あと2人" in sender.push_messages[0]
        assert "まもなく呼ばれます" in sender.push_messages[0]

    def test_given_1_person_ahead_when_batch_runs_then_user_receives_next_notification(
        self,
    ) -> None:
        """Given: ユーザーの予約番号は57番で、現在の呼び出しは56番(あと1人).

        When: バッチが実行される.
        Then: 「次があなたの番号です」の通知がユーザーに届く.
        """
        _setup_user_status(reservation_number=57, last_notified_number=55)
        html = load_fixture("current_number_52.html").replace("52", "56")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 1
        assert "次があなたの番号です" in sender.push_messages[0]

    def test_given_already_notified_for_current_number_when_batch_runs_then_no_duplicate(
        self,
    ) -> None:
        """Given: ユーザーは既に52番時点の通知を受け取っている.

        When: 同じ52番のままバッチが実行される.
        Then: 重複する通知は届かない.
        """
        _setup_user_status(reservation_number=57, last_notified_number=52)
        html = load_fixture("current_number_52.html")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 0

    def test_given_turn_is_far_away_when_batch_runs_then_no_notification(
        self,
    ) -> None:
        """Given: ユーザーの予約番号は57番で、現在の呼び出しは30番(まだ遠い).

        When: バッチが実行される.
        Then: 通知は届かない.
        Then: 現在の呼び出し番号は保存される.
        """
        _setup_user_status(reservation_number=57, last_notified_number=0)
        html = load_fixture("current_number_52.html").replace("52", "30")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 0

        global_status = _get_global_status()
        assert global_status["current_number"] == Decimal(30)


@pytest.mark.usefixtures("aws")
class TestBatchReachedFlow:
    """番号到達時のフロー."""

    def test_given_user_number_called_when_batch_runs_then_notified_and_monitoring_stops(
        self,
    ) -> None:
        """Given: ユーザーの予約番号57番が呼ばれた.

        When: バッチが実行される.
        Then: 「番号が呼ばれました」の通知がユーザーに届く.
        Then: 監視が自動停止される.
        Then: バッチの定期実行が無効化される.
        """
        events = boto3.client("events", region_name="ap-northeast-1")
        events.enable_rule(Name="scraping-batch-rule")
        _setup_user_status(reservation_number=57, last_notified_number=56)
        html = load_fixture("current_number_52.html").replace("52", "57")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 1
        assert "呼ばれました" in sender.push_messages[0]

        user_status = _get_user_status()
        assert user_status["is_active"] is False

        assert _get_eventbridge_rule_state() == "DISABLED"

    def test_given_number_passed_user_when_batch_runs_then_notified_and_monitoring_stops(
        self,
    ) -> None:
        """Given: 現在の呼び出しが60番で、ユーザーの予約番号57番を超過した.

        When: バッチが実行される.
        Then: 「番号が呼ばれました」の通知がユーザーに届く.
        Then: 監視が自動停止される.
        Then: バッチの定期実行が無効化される.
        """
        events = boto3.client("events", region_name="ap-northeast-1")
        events.enable_rule(Name="scraping-batch-rule")
        _setup_user_status(reservation_number=57, last_notified_number=56)
        html = load_fixture("current_number_52.html").replace("52", "60")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 1
        assert "呼ばれました" in sender.push_messages[0]

        user_status = _get_user_status()
        assert user_status["is_active"] is False

        assert _get_eventbridge_rule_state() == "DISABLED"


@pytest.mark.usefixtures("aws")
class TestBatchScrapingFailure:
    """クリニックサイトの異常時."""

    def test_given_clinic_outside_hours_when_batch_runs_then_no_notification(
        self,
    ) -> None:
        """Given: クリニックが受付時間外で番号が表示されていない.

        When: バッチが実行される.
        Then: 通知は届かない.
        """
        _setup_user_status(reservation_number=57, last_notified_number=0)
        html = load_fixture("outside_hours.html")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 0

    def test_given_clinic_site_is_down_when_batch_runs_then_no_notification_and_no_error(
        self,
    ) -> None:
        """Given: クリニックのサイトがダウンしている.

        When: バッチが実行される.
        Then: 通知は届かない.
        Then: エラーにならず正常終了する.
        """
        _setup_user_status(reservation_number=57, last_notified_number=0)
        sender = FakeMessageSender()

        _run_batch(fetcher=FailingClinicPageFetcher(), sender=sender)

        assert len(sender.push_messages) == 0


@pytest.mark.usefixtures("aws")
class TestBatchInfraFailure:
    """インフラ障害時のバッチ処理."""

    def test_given_line_api_down_when_batch_runs_then_infra_error_propagates(
        self,
    ) -> None:
        """Given: LINE API が障害中.

        When: 通知対象の状態でバッチが実行される.
        Then: handle() から InfraError が伝播する.
        """
        _setup_user_status(reservation_number=57, last_notified_number=0)
        html = load_fixture("current_number_52.html")

        with pytest.raises(InfraError):
            handle(
                fetcher=FakeClinicPageFetcher(html),
                sender=FailingMessageSender(),
                repo=DynamoDBUserRepository(),
                scheduler=EventBridgeScheduler(),
            )


@pytest.mark.usefixtures("aws")
class TestBatchMultipleStepProgression:
    """番号が段階的に進む場合."""

    def test_given_number_progresses_step_by_step_then_all_notifications_sent(
        self,
    ) -> None:
        """Given: ユーザーの予約番号は57番.

        When: 呼び出し番号が52->57と1つずつ進む.
        Then: 計6回の通知が届く.
        Then: 最終的に監視が自動停止される.
        Then: バッチの定期実行が無効化される.
        """
        events = boto3.client("events", region_name="ap-northeast-1")
        events.enable_rule(Name="scraping-batch-rule")
        _setup_user_status(reservation_number=57, last_notified_number=0)

        expected_messages = [
            "あと5人",
            "あと4人",
            "あと3人",
            "あと2人",
            "次があなたの番号です",
            "呼ばれました",
        ]

        sender = FakeMessageSender()
        for current in range(52, 58):
            html = load_fixture("current_number_52.html").replace("52", str(current))
            _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == EXPECTED_TOTAL_NOTIFICATIONS

        for i, expected in enumerate(expected_messages):
            assert expected in sender.push_messages[i], (
                f"通知{i + 1}回目に '{expected}' が含まれていない: {sender.push_messages[i]}"
            )

        user_status = _get_user_status()
        assert user_status["is_active"] is False
        assert _get_eventbridge_rule_state() == "DISABLED"

    def test_given_number_jumps_ahead_then_user_receives_only_latest_notification(
        self,
    ) -> None:
        """Given: ユーザーの予約番号は57番で、まだ通知を受けていない.

        When: 呼び出し番号が一気に55番まで進む.
        Then: 「あと2人」の通知が1回だけ届く(途中の通知はスキップされる).
        """
        _setup_user_status(reservation_number=57, last_notified_number=0)
        html = load_fixture("current_number_52.html").replace("52", "55")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 1
        assert "あと2人" in sender.push_messages[0]

    def test_given_number_jumps_directly_to_user_then_reached_notification_only(
        self,
    ) -> None:
        """Given: ユーザーの予約番号は57番で、まだ通知を受けていない.

        When: 呼び出し番号が一気に57番に到達する.
        Then: 「番号が呼ばれました」の通知が1回だけ届く.
        Then: 監視が自動停止される.
        """
        events = boto3.client("events", region_name="ap-northeast-1")
        events.enable_rule(Name="scraping-batch-rule")
        _setup_user_status(reservation_number=57, last_notified_number=0)
        html = load_fixture("current_number_52.html").replace("52", "57")
        sender = FakeMessageSender()

        _run_batch(fetcher=FakeClinicPageFetcher(html), sender=sender)

        assert len(sender.push_messages) == 1
        assert "呼ばれました" in sender.push_messages[0]

        user_status = _get_user_status()
        assert user_status["is_active"] is False
