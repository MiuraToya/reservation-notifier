"""通知判定に関する純粋ロジック."""

from enum import Enum

NOTIFICATION_THRESHOLD = 5


class NotificationResult(Enum):
    """通知判定の結果を表す列挙型.

    Attributes:
        NONE: 通知不要.
        NOTIFY: 段階通知 (残り N 人) を送信.
        REACHED: 到達通知を送信し、監視を停止.
    """

    NONE = "none"
    NOTIFY = "notify"
    REACHED = "reached"


_MESSAGES: dict[int, str] = {
    5: "あなたの番号まであと5人です。そろそろクリニックにお越しください。",
    4: "あなたの番号まであと4人です。",
    3: "あなたの番号まであと3人です。",
    2: "あなたの番号まであと2人です。まもなく呼ばれます。",
    1: "次があなたの番号です!",
}

REACHED_MESSAGE = "あなたの番号が呼ばれました!"


def get_notification_message(remaining: int) -> str:
    """残り人数に対応する通知メッセージを返す.

    Args:
        remaining: 予約番号までの残り人数 (1〜NOTIFICATION_THRESHOLD).

    Returns:
        残り人数に応じた日本語メッセージ.

    Raises:
        ValueError: remaining が範囲外の場合.
    """
    if remaining not in _MESSAGES:
        msg = f"remaining must be between 1 and {NOTIFICATION_THRESHOLD}"
        raise ValueError(msg)
    return _MESSAGES[remaining]


def check_notification(
    *,
    current_number: int,
    reservation_number: int,
    last_notified_number: int,
) -> NotificationResult:
    """現在の呼び出し番号と予約番号を比較し、通知要否を判定する.

    Args:
        current_number: クリニックの現在の呼び出し番号.
        reservation_number: ユーザーの予約番号.
        last_notified_number: 前回通知時の呼び出し番号.

    Returns:
        REACHED / NOTIFY / NONE のいずれか.
    """
    if current_number >= reservation_number:
        return NotificationResult.REACHED

    if (
        current_number >= reservation_number - NOTIFICATION_THRESHOLD
        and current_number > last_notified_number
    ):
        return NotificationResult.NOTIFY

    return NotificationResult.NONE
