"""クリニックページ取得ポート."""

from typing import Protocol


class ClinicPageFetcher(Protocol):
    """クリニック予約サイトの HTML を取得するインターフェース."""

    def fetch(self) -> str:
        """ページの HTML を返す.

        Raises:
            RuntimeError: 取得に失敗した場合.
        """
        ...
