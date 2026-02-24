"""LINE メッセージ送信ポート."""

from typing import Protocol


class MessageSender(Protocol):
    """LINE Messaging API を通じたメッセージ送信インターフェース."""

    def push_message(self, text: str) -> None:
        """ユーザーにプッシュメッセージを送信する.

        Raises:
            NotificationError: 送信に失敗した場合.
        """
        ...

    def reply_message(self, reply_token: str, text: str) -> None:
        """Webhook イベントに対して返信する.

        Raises:
            NotificationError: 送信に失敗した場合.
        """
        ...
