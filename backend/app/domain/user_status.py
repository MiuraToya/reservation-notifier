"""ユーザー状態を表すドメインモデル."""

from dataclasses import dataclass


@dataclass
class UserStatus:
    """個人ユーザーの予約監視状態.

    Attributes:
        reservation_number: ユーザーの予約番号.
        is_active: 監視が有効かどうか.
        last_notified_number: 最後に通知を送った時点の呼び出し番号.
        updated_at: 最終更新の UNIX タイムスタンプ.
    """

    reservation_number: int
    is_active: bool
    last_notified_number: int
    updated_at: int
