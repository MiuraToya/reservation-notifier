"""クリニックサイトをスクレイピングし、通知判定を行うユースケース."""

from aws_lambda_powertools import Logger

from app.domain.notification import (
    REACHED_MESSAGE,
    NotificationResult,
    check_notification,
    get_notification_message,
)
from app.infra.scraper import parse_current_number
from app.port.fetcher import ClinicPageFetcher
from app.port.repository import UserRepository
from app.port.scheduler import BatchScheduler
from app.port.sender import MessageSender

logger = Logger(child=True)


def execute(
    *,
    fetcher: ClinicPageFetcher,
    repo: UserRepository,
    scheduler: BatchScheduler,
    sender: MessageSender,
) -> None:
    """サイトから現在番号を取得し、必要に応じて段階通知を送信する.

    処理フロー:
        1. クリニックページを取得・パース
        2. 現在の呼び出し番号をグローバルキャッシュに保存
        3. ユーザーの予約番号と比較して通知判定
        4. REACHED → 到達通知 + 自動停止、NOTIFY → 段階通知

    サイト取得失敗・受付時間外の場合は何もせず正常終了する.

    Args:
        fetcher: クリニックページの HTML 取得.
        repo: ユーザー状態・グローバル状態の永続化.
        scheduler: バッチの定期実行制御.
        sender: LINE メッセージ送信.
    """
    try:
        html = fetcher.fetch()
    except Exception:
        logger.exception("クリニックページの取得に失敗")
        return

    current_number = parse_current_number(html)
    if current_number is None:
        logger.info("番号をパースできずスキップ")
        return

    logger.info("現在の呼び出し番号を取得", current_number=current_number)
    repo.save_global_status(current_number)

    user = repo.get_user_status()
    result = check_notification(
        current_number=current_number,
        reservation_number=user.reservation_number,
        last_notified_number=user.last_notified_number,
    )

    if result == NotificationResult.REACHED:
        logger.info("到達通知を送信、監視を停止")
        sender.push_message(REACHED_MESSAGE)
        repo.update_user_status(is_active=False)
        scheduler.disable()

    elif result == NotificationResult.NOTIFY:
        remaining = user.reservation_number - current_number
        logger.info("段階通知を送信", remaining=remaining)
        message = get_notification_message(remaining)
        sender.push_message(message)
        repo.update_user_status(last_notified_number=current_number)
