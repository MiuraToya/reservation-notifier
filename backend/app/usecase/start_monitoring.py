"""予約番号を登録し、監視を開始するユースケース."""

from aws_lambda_powertools import Logger

from app.port.repository import UserRepository
from app.port.scheduler import BatchScheduler
from app.port.sender import MessageSender

logger = Logger(child=True)


def execute(
    *,
    reservation_number: int,
    reply_token: str,
    repo: UserRepository,
    scheduler: BatchScheduler,
    sender: MessageSender,
) -> None:
    """予約番号を保存し、定期スクレイピングを有効化する.

    Args:
        reservation_number: ユーザーの予約番号.
        reply_token: LINE の返信用トークン.
        repo: ユーザー状態の永続化.
        scheduler: バッチの定期実行制御.
        sender: LINE メッセージ送信.
    """
    repo.update_user_status(
        reservation_number=reservation_number,
        is_active=True,
        last_notified_number=0,
    )
    scheduler.enable()
    logger.info("監視を開始", reservation_number=reservation_number)
    sender.reply_message(reply_token, f"予約番号{reservation_number}番で監視を開始しました")
