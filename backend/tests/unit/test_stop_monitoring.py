"""監視停止ユースケースのテスト."""

from app.domain.user_status import UserStatus
from app.usecase import stop_monitoring
from tests.fakes import FakeBatchScheduler, FakeMessageSender, FakeUserRepository

_REPLY_TOKEN = "test-reply-token"  # noqa: S105


def _active_user() -> UserStatus:
    return UserStatus(reservation_number=57, is_active=True, last_notified_number=52, updated_at=0)


class TestStopMonitoring:
    """監視を停止するとき."""

    def test_should_deactivate_user_status(self) -> None:
        """is_activeがFalseになること."""
        repo = FakeUserRepository()
        repo.set_user_status(_active_user())
        scheduler = FakeBatchScheduler()
        scheduler.enabled = True
        sender = FakeMessageSender()

        stop_monitoring.execute(
            reply_token=_REPLY_TOKEN,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert repo.get_user_status().is_active is False

    def test_should_disable_batch_scheduler(self) -> None:
        """バッチスケジューラが無効化されること."""
        repo = FakeUserRepository()
        repo.set_user_status(_active_user())
        scheduler = FakeBatchScheduler()
        scheduler.enabled = True
        sender = FakeMessageSender()

        stop_monitoring.execute(
            reply_token=_REPLY_TOKEN,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert scheduler.enabled is False

    def test_should_reply_stop_message(self) -> None:
        """停止メッセージが返信されること."""
        repo = FakeUserRepository()
        repo.set_user_status(_active_user())
        scheduler = FakeBatchScheduler()
        sender = FakeMessageSender()

        stop_monitoring.execute(
            reply_token=_REPLY_TOKEN,
            repo=repo,
            scheduler=scheduler,
            sender=sender,
        )

        assert len(sender.reply_messages) == 1
        assert "停止" in sender.reply_messages[0][1]
