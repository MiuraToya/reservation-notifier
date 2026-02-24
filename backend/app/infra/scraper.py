"""クリニック予約サイトのスクレイピング実装."""

import os
import re
import time

import httpx
from aws_lambda_powertools import Logger
from bs4 import BeautifulSoup

logger = Logger(child=True)

MAX_RETRIES = 3
BASE_DELAY = 1.0


class HttpClinicPageFetcher:
    """HTTP 経由でクリニックページを取得する ClinicPageFetcher 実装."""

    def fetch(self) -> str:
        """指数バックオフ付きリトライでクリニックページの HTML を取得する.

        Raises:
            RuntimeError: MAX_RETRIES 回リトライしても取得できなかった場合.
        """
        url = os.environ["CLINIC_URL"]
        last_exception: Exception | None = None

        for attempt in range(MAX_RETRIES):
            try:
                resp = httpx.get(url, timeout=10.0)
                resp.raise_for_status()
            except (httpx.HTTPError, httpx.TimeoutException) as e:
                last_exception = e
                logger.warning(
                    "ページ取得に失敗、リトライ",
                    attempt=attempt + 1,
                    max_retries=MAX_RETRIES,
                    error=str(e),
                )
                if attempt < MAX_RETRIES - 1:
                    # 指数バックオフ: 1s → 2s → 4s
                    time.sleep(BASE_DELAY * (2**attempt))
            else:
                return resp.text

        logger.error("全リトライ失敗", max_retries=MAX_RETRIES)
        msg = f"Failed to fetch clinic page after {MAX_RETRIES} retries"
        raise RuntimeError(msg) from last_exception


def parse_current_number(html: str) -> int | None:
    """HTML から現在の呼び出し番号をパースする.

    クリニック予約ページ内 ``#smpcurrent`` 要素から
    「N番」形式の数値を抽出する.

    Args:
        html: クリニック予約ページの HTML 文字列.

    Returns:
        呼び出し番号。受付時間外等でパースできない場合は None.
    """
    if not html:
        return None

    soup = BeautifulSoup(html, "html.parser")
    element = soup.find(id="smpcurrent")
    if element is None:
        return None

    text = element.get_text()
    match = re.search(r"(\d+)\s*番", text)
    if match is None:
        return None

    return int(match.group(1))
