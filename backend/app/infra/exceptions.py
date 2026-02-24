"""インフラ層の例外定義."""


class InfraError(Exception):
    """インフラ層例外の基底クラス."""


class RepositoryError(InfraError):
    """永続化操作の失敗 (DynamoDB)."""


class NotificationError(InfraError):
    """通知送信の失敗 (LINE API)."""


class SchedulerError(InfraError):
    """スケジューラ操作の失敗 (EventBridge)."""
