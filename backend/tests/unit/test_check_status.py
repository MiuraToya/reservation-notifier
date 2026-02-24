"""現在番号確認ユースケースのテスト."""

from app.domain.global_status import GlobalStatus
from app.usecase import check_status
from tests.fakes import FakeMessageSender, FakeUserRepository

_REPLY_TOKEN = "test-reply-token"  # noqa: S105


class TestCheckStatus:
    """現在の呼び出し番号を確認するとき."""

    def test_should_reply_current_number_when_data_exists(self) -> None:
        """データがあるとき、現在の呼び出し番号を返信すること."""
        repo = FakeUserRepository()
        repo.set_global_status(GlobalStatus(current_number=52, last_fetch_at=0))
        sender = FakeMessageSender()

        check_status.execute(reply_token=_REPLY_TOKEN, repo=repo, sender=sender)

        assert len(sender.reply_messages) == 1
        assert "52" in sender.reply_messages[0][1]

    def test_should_reply_no_data_when_no_global_status(self) -> None:
        """データがないとき、その旨を返信すること."""
        repo = FakeUserRepository()
        sender = FakeMessageSender()

        check_status.execute(reply_token=_REPLY_TOKEN, repo=repo, sender=sender)

        assert len(sender.reply_messages) == 1
        assert "まだ" in sender.reply_messages[0][1]
