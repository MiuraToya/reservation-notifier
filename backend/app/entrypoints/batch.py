"""定期スクレイピングバッチの Lambda エントリーポイント."""

from typing import Any

from aws_lambda_powertools import Logger

from app.infra.dynamodb import DynamoDBUserRepository
from app.infra.eventbridge import EventBridgeScheduler
from app.infra.exceptions import InfraError
from app.infra.line import LineMessageSender
from app.infra.scraper import HttpClinicPageFetcher
from app.port.fetcher import ClinicPageFetcher
from app.port.repository import UserRepository
from app.port.scheduler import BatchScheduler
from app.port.sender import MessageSender
from app.usecase import check_and_notify

logger = Logger()


def handle(
    *,
    fetcher: ClinicPageFetcher,
    sender: MessageSender,
    repo: UserRepository,
    scheduler: BatchScheduler,
) -> None:
    """テスト用エントリーポイント。依存を外部から注入して check_and_notify を実行する."""
    check_and_notify.execute(
        fetcher=fetcher,
        repo=repo,
        scheduler=scheduler,
        sender=sender,
    )


@logger.inject_lambda_context(clear_state=True)
def lambda_handler(_event: dict[str, Any], _context: object) -> dict[str, int]:
    """AWS Lambda ハンドラ。実インフラを生成して handle() に委譲する."""
    logger.info("バッチ実行開始")
    try:
        handle(
            fetcher=HttpClinicPageFetcher(),
            sender=LineMessageSender(),
            repo=DynamoDBUserRepository(),
            scheduler=EventBridgeScheduler(),
        )
    except InfraError:
        logger.exception("バッチ実行中にインフラエラー発生")
    logger.info("バッチ実行完了")
    return {"statusCode": 200}
