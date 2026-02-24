"""現在の呼び出し番号を確認するユースケース."""

from aws_lambda_powertools import Logger

from app.port.repository import UserRepository
from app.port.sender import MessageSender

logger = Logger(child=True)


def execute(
    *,
    reply_token: str,
    repo: UserRepository,
    sender: MessageSender,
) -> None:
    """最新の呼び出し番号をユーザーに返信する.

    まだバッチが一度も実行されていない場合はデータなしの旨を返す.

    Args:
        reply_token: LINE の返信用トークン.
        repo: グローバル状態の取得.
        sender: LINE メッセージ送信.
    """
    status = repo.get_global_status()
    if status is None:
        logger.info("呼び出し番号を確認", current_number="データなし")
        text = "まだ呼び出し番号のデータがありません"
    else:
        logger.info("呼び出し番号を確認", current_number=status.current_number)
        text = f"現在の呼び出し番号: {status.current_number}番"
    sender.reply_message(reply_token, text)
