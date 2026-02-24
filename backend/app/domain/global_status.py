"""クリニックのグローバル状態を表すドメインモデル."""

from dataclasses import dataclass


@dataclass
class GlobalStatus:
    """最新のスクレイピング結果キャッシュ.

    Attributes:
        current_number: クリニックの現在の呼び出し番号.
        last_fetch_at: 最終取得時刻の UNIX タイムスタンプ.
    """

    current_number: int
    last_fetch_at: int
