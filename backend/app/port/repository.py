"""ユーザー状態・グローバル状態の永続化ポート."""

from typing import Protocol

from app.domain.global_status import GlobalStatus
from app.domain.user_status import UserStatus


class UserRepository(Protocol):
    """ユーザー状態とグローバルキャッシュの読み書きインターフェース."""

    def get_user_status(self) -> UserStatus:
        """現在のユーザー状態を取得する.

        Raises:
            RepositoryError: 取得に失敗した場合 (アイテム不在を含む).
        """
        ...

    def update_user_status(
        self,
        *,
        is_active: bool | None = None,
        reservation_number: int | None = None,
        last_notified_number: int | None = None,
    ) -> None:
        """指定されたフィールドのみを更新する.

        Raises:
            RepositoryError: 更新に失敗した場合.
        """
        ...

    def save_global_status(self, current_number: int) -> None:
        """現在の呼び出し番号をグローバルキャッシュに保存する.

        Raises:
            RepositoryError: 保存に失敗した場合.
        """
        ...

    def get_global_status(self) -> GlobalStatus | None:
        """グローバルキャッシュから現在の呼び出し番号を取得する.

        Returns:
            まだ一度もバッチが実行されていない場合は None.

        Raises:
            RepositoryError: 取得に失敗した場合.
        """
        ...
