"""ユニットテスト用のフェイク実装."""

from app.domain.global_status import GlobalStatus
from app.domain.user_status import UserStatus
from app.infra.exceptions import NotificationError, RepositoryError, SchedulerError


class FakeMessageSender:
    """MessageSender のフェイク。送信メッセージを記録する."""

    def __init__(self) -> None:
        self.push_messages: list[str] = []
        self.reply_messages: list[tuple[str, str]] = []

    def push_message(self, text: str) -> None:
        self.push_messages.append(text)

    def reply_message(self, reply_token: str, text: str) -> None:
        self.reply_messages.append((reply_token, text))


class FakeClinicPageFetcher:
    """ClinicPageFetcher のフェイク。固定 HTML を返す."""

    def __init__(self, html: str) -> None:
        self._html = html

    def fetch(self) -> str:
        return self._html


class FailingClinicPageFetcher:
    """ClinicPageFetcher のフェイク。常に例外を送出する."""

    def __init__(self, error: Exception | None = None) -> None:
        self._error = error or Exception("Connection error")

    def fetch(self) -> str:
        raise self._error


class FakeUserRepository:
    """UserRepository のインメモリフェイク."""

    def __init__(self) -> None:
        self._user: UserStatus | None = None
        self._global: GlobalStatus | None = None

    def set_user_status(self, status: UserStatus) -> None:
        self._user = status

    def get_user_status(self) -> UserStatus:
        if self._user is None:
            msg = "User status not set"
            raise RuntimeError(msg)
        return self._user

    def update_user_status(
        self,
        *,
        is_active: bool | None = None,
        reservation_number: int | None = None,
        last_notified_number: int | None = None,
    ) -> None:
        if self._user is None:
            msg = "User status not set"
            raise RuntimeError(msg)
        if is_active is not None:
            self._user.is_active = is_active
        if reservation_number is not None:
            self._user.reservation_number = reservation_number
        if last_notified_number is not None:
            self._user.last_notified_number = last_notified_number

    def set_global_status(self, status: GlobalStatus) -> None:
        self._global = status

    def save_global_status(self, current_number: int) -> None:
        self._global = GlobalStatus(current_number=current_number, last_fetch_at=0)

    def get_global_status(self) -> GlobalStatus | None:
        return self._global


class FakeBatchScheduler:
    """BatchScheduler のフェイク。enabled フラグで状態を追跡する."""

    def __init__(self) -> None:
        self.enabled = False

    def enable(self) -> None:
        self.enabled = True

    def disable(self) -> None:
        self.enabled = False


_REPO_ERROR = "DynamoDB error"
_SENDER_ERROR = "LINE API error"
_SCHEDULER_ERROR = "EventBridge error"


class FailingUserRepository:
    """常に RepositoryError を送出する UserRepository フェイク."""

    def get_user_status(self) -> UserStatus:
        raise RepositoryError(_REPO_ERROR)

    def update_user_status(
        self,
        *,
        is_active: bool | None = None,  # noqa: ARG002
        reservation_number: int | None = None,  # noqa: ARG002
        last_notified_number: int | None = None,  # noqa: ARG002
    ) -> None:
        raise RepositoryError(_REPO_ERROR)

    def save_global_status(self, _current_number: int) -> None:
        raise RepositoryError(_REPO_ERROR)

    def get_global_status(self) -> GlobalStatus | None:
        raise RepositoryError(_REPO_ERROR)


class FailingMessageSender:
    """常に NotificationError を送出する MessageSender フェイク."""

    def push_message(self, _text: str) -> None:
        raise NotificationError(_SENDER_ERROR)

    def reply_message(self, _reply_token: str, _text: str) -> None:
        raise NotificationError(_SENDER_ERROR)


class FailingBatchScheduler:
    """常に SchedulerError を送出する BatchScheduler フェイク."""

    def enable(self) -> None:
        raise SchedulerError(_SCHEDULER_ERROR)

    def disable(self) -> None:
        raise SchedulerError(_SCHEDULER_ERROR)
