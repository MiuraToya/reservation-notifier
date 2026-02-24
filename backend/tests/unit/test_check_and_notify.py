"""スクレイピング+通知判定ユースケースのテスト."""

from pathlib import Path

from app.domain.user_status import UserStatus
from app.usecase import check_and_notify
from tests.fakes import (
    FailingClinicPageFetcher,
    FakeBatchScheduler,
    FakeClinicPageFetcher,
    FakeMessageSender,
    FakeUserRepository,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"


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


class TestNotification:
    """通知判定のユースケース."""

    def test_should_notify_when_5_before(self) -> None:
        """あと5人のとき通知が届くこと."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(last_notified_number=0))
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()
        html = _load_fixture("current_number_52.html")

        check_and_notify.execute(
            fetcher=FakeClinicPageFetcher(html),
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.push_messages) == 1
        assert "あと5人" in sender.push_messages[0]

    def test_should_not_notify_when_far_away(self) -> None:
        """まだ遠いとき通知が届かないこと."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(last_notified_number=0))
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()
        html = _load_fixture("current_number_52.html").replace("52", "30")

        check_and_notify.execute(
            fetcher=FakeClinicPageFetcher(html),
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.push_messages) == 0

    def test_should_not_duplicate_notification(self) -> None:
        """既に通知済みの番号では重複通知しないこと."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(last_notified_number=52))
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()
        html = _load_fixture("current_number_52.html")

        check_and_notify.execute(
            fetcher=FakeClinicPageFetcher(html),
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.push_messages) == 0


class TestReached:
    """番号到達時のユースケース."""

    def test_should_notify_reached_and_stop_monitoring(self) -> None:
        """番号到達時に通知し、監視を自動停止すること."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user(last_notified_number=56))
        scheduler = FakeBatchScheduler()
        scheduler.enabled = True
        sender = FakeMessageSender()
        html = _load_fixture("current_number_52.html").replace("52", "57")

        check_and_notify.execute(
            fetcher=FakeClinicPageFetcher(html),
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.push_messages) == 1
        assert "呼ばれました" in sender.push_messages[0]
        assert repo.get_user_status().is_active is False
        assert scheduler.enabled is False


class TestFetchFailure:
    """サイト取得失敗時のユースケース."""

    def test_should_not_notify_when_site_is_down(self) -> None:
        """サイトダウン時に通知が届かず、エラーにならないこと."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user())
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()

        check_and_notify.execute(
            fetcher=FailingClinicPageFetcher(),
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.push_messages) == 0

    def test_should_not_notify_when_outside_hours(self) -> None:
        """受付時間外のとき通知が届かないこと."""
        repo = FakeUserRepository()
        repo.set_user_status(_make_user())
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()
        html = _load_fixture("outside_hours.html")

        check_and_notify.execute(
            fetcher=FakeClinicPageFetcher(html),
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.push_messages) == 0
