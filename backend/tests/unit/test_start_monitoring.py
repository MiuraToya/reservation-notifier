"""監視開始ユースケースのテスト."""

from app.domain.user_status import UserStatus
from app.usecase import start_monitoring
from tests.fakes import FakeBatchScheduler, FakeMessageSender, FakeUserRepository

_REPLY_TOKEN = "test-reply-token"  # noqa: S105
_RESERVATION_NUMBER = 57


def _initial_user() -> UserStatus:
    return UserStatus(reservation_number=0, is_active=False, last_notified_number=0, updated_at=0)


class TestStartMonitoring:
    """予約番号を登録して監視を開始するとき."""

    def test_should_save_reservation_number_and_activate(self) -> None:
        """予約番号がDBに保存され、is_activeがTrueになること."""
        repo = FakeUserRepository()
        repo.set_user_status(_initial_user())
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()

        start_monitoring.execute(
            reservation_number=_RESERVATION_NUMBER,
            reply_token=_REPLY_TOKEN,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        user = repo.get_user_status()
        assert user.reservation_number == _RESERVATION_NUMBER
        assert user.is_active is True
        assert user.last_notified_number == 0

    def test_should_enable_batch_scheduler(self) -> None:
        """バッチスケジューラが有効化されること."""
        repo = FakeUserRepository()
        repo.set_user_status(_initial_user())
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()

        start_monitoring.execute(
            reservation_number=_RESERVATION_NUMBER,
            reply_token=_REPLY_TOKEN,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert scheduler.enabled is True

    def test_should_reply_confirmation_message(self) -> None:
        """確認メッセージが返信されること."""
        repo = FakeUserRepository()
        repo.set_user_status(_initial_user())
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()

        start_monitoring.execute(
            reservation_number=_RESERVATION_NUMBER,
            reply_token=_REPLY_TOKEN,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.reply_messages) == 1
        assert "57" in sender.reply_messages[0][1]
        assert "監視を開始" in sender.reply_messages[0][1]
