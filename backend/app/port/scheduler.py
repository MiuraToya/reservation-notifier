"""バッチの定期実行を制御するポート."""

from typing import Protocol


class BatchScheduler(Protocol):
    """定期スクレイピングの有効/無効を切り替えるインターフェース."""

    def enable(self) -> None:
        """定期実行を有効化する.

        Raises:
            SchedulerError: 有効化に失敗した場合.
        """
        ...

    def disable(self) -> None:
        """定期実行を無効化する.

        Raises:
            SchedulerError: 無効化に失敗した場合.
        """
        ...
