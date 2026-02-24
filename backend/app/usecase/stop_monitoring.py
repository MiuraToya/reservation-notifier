"""監視を停止するユースケース."""

from aws_lambda_powertools import Logger

from app.port.repository import UserRepository
from app.port.scheduler import BatchScheduler
from app.port.sender import MessageSender

logger = Logger(child=True)


def execute(
    *,
    reply_token: str,
    repo: UserRepository,
    scheduler: BatchScheduler,
    sender: MessageSender,
) -> None:
    """ユーザーの監視を無効化し、定期スクレイピングを停止する.

    Args:
        reply_token: LINE の返信用トークン.
        repo: ユーザー状態の永続化.
        scheduler: バッチの定期実行制御.
        sender: LINE メッセージ送信.
    """
    repo.update_user_status(is_active=False)
    scheduler.disable()
    logger.info("監視を停止")
    sender.reply_message(reply_token, "監視を停止しました")
