"""インフラエラーがユースケースから正しく伝播することを検証するテスト."""

from pathlib import Path

import pytest

from app.domain.user_status import UserStatus
from app.infra.exceptions import NotificationError, RepositoryError, SchedulerError
from app.usecase import check_and_notify, check_status, start_monitoring, stop_monitoring
from tests.fakes import (
    FailingBatchScheduler,
    FailingMessageSender,
    FailingUserRepository,
    FakeBatchScheduler,
    FakeClinicPageFetcher,
    FakeMessageSender,
    FakeUserRepository,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"

_REPLY_TOKEN = "test-reply-token"  # noqa: S105


def _load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def _make_user(
    *,
    reservation_number: int = 57,
    is_active: bool = True,
    last_notified_number: int = 0,
) -> UserStatus:
    return UserStatus(
        reservation_number=reservation_number,
        is_active=is_active,
        last_notified_number=last_notified_number,
        updated_at=0,
    )


class TestCheckAndNotifyErrorPropagation:
    """check_and_notify がインフラエラーを伝播すること."""

    def test_repository_error_propagates(self) -> None:
        """DynamoDB 障害時に RepositoryError が伝播すること."""
        html = _load_fixture("current_number_52.html")
        with pytest.raises(RepositoryError):
            check_and_notify.execute(
                fetcher=FakeClinicPageFetcher(html),
                repo=FailingUserRepository(),
                scheduler=FakeBatchScheduler(),
                sender=FakeMessageSender(),
            )

    def test_notification_error_propagates_on_push(self) -> None:
        """LINE API 障害時に NotificationError が伝播すること."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(last_notified_number=0))
        html = _load_fixture("current_number_52.html")
        with pytest.raises(NotificationError):
            check_and_notify.execute(
                fetcher=FakeClinicPageFetcher(html),
                repo=repo,
                scheduler=FakeBatchScheduler(),
                sender=FailingMessageSender(),
            )

    def test_scheduler_error_propagates_on_reached(self) -> None:
        """番号到達時に EventBridge 障害で SchedulerError が伝播すること."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(last_notified_number=56))
        html = _load_fixture("current_number_52.html").replace("52", "57")
        with pytest.raises(SchedulerError):
            check_and_notify.execute(
                fetcher=FakeClinicPageFetcher(html),
                repo=repo,
                scheduler=FailingBatchScheduler(),
                sender=FakeMessageSender(),
            )


class TestStartMonitoringErrorPropagation:
    """start_monitoring がインフラエラーを伝播すること."""

    def test_repository_error_propagates(self) -> None:
        with pytest.raises(RepositoryError):
            start_monitoring.execute(
                reservation_number=57,
                reply_token=_REPLY_TOKEN,
                repo=FailingUserRepository(),
                scheduler=FakeBatchScheduler(),
                sender=FakeMessageSender(),
            )

    def test_scheduler_error_propagates(self) -> None:
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(is_active=False))
        with pytest.raises(SchedulerError):
            start_monitoring.execute(
                reservation_number=57,
                reply_token=_REPLY_TOKEN,
                repo=repo,
                scheduler=FailingBatchScheduler(),
                sender=FakeMessageSender(),
            )

    def test_notification_error_propagates(self) -> None:
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(is_active=False))
        with pytest.raises(NotificationError):
            start_monitoring.execute(
                reservation_number=57,
                reply_token=_REPLY_TOKEN,
                repo=repo,
                scheduler=FakeBatchScheduler(),
                sender=FailingMessageSender(),
            )


class TestStopMonitoringErrorPropagation:
    """stop_monitoring がインフラエラーを伝播すること."""

    def test_repository_error_propagates(self) -> None:
        with pytest.raises(RepositoryError):
            stop_monitoring.execute(
                reply_token=_REPLY_TOKEN,
                repo=FailingUserRepository(),
                scheduler=FakeBatchScheduler(),
                sender=FakeMessageSender(),
            )

    def test_notification_error_propagates(self) -> None:
        repo = FakeUserRepository()
        repo.set_user_status(_make_user())
        with pytest.raises(NotificationError):
            stop_monitoring.execute(
                reply_token=_REPLY_TOKEN,
                repo=repo,
                scheduler=FakeBatchScheduler(),
                sender=FailingMessageSender(),
            )


class TestCheckStatusErrorPropagation:
    """check_status がインフラエラーを伝播すること."""

    def test_repository_error_propagates(self) -> None:
        with pytest.raises(RepositoryError):
            check_status.execute(
                reply_token=_REPLY_TOKEN,
                repo=FailingUserRepository(),
                sender=FakeMessageSender(),
            )

    def test_notification_error_propagates(self) -> None:
        repo = FakeUserRepository()
        repo.set_user_status(_make_user())
        with pytest.raises(NotificationError):
            check_status.execute(
                reply_token=_REPLY_TOKEN,
                repo=repo,
                sender=FailingMessageSender(),
            )
