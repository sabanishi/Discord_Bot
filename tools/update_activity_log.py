import asyncio
from datetime import datetime
from typing import Mapping
from urllib.parse import quote

import aiohttp

from app.activity_log.page import PAGE_TITLE
from app.activity_log.service import build_activity_log_service
from app.config import load_config
from app.scheduling import JST


def _required(value: str | None, env_name: str) -> str:
    if not value or not value.strip():
        raise RuntimeError(f"環境変数 {env_name} が設定されていません")
    return value.strip()


async def update_once(now: datetime, environ: Mapping[str, str] | None = None) -> str:
    """活動ログページを更新し、ページのURLを返す"""
    config = load_config(environ)
    project = _required(config.cosense_project, "COSENSE_PROJECT")
    sid = _required(config.cosense_sid, "COSENSE_SID")
    gyazo_access_token = _required(config.gyazo_access_token, "GYAZO_ACCESS_TOKEN")
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=30)
    ) as session:
        service = build_activity_log_service(project, sid, gyazo_access_token, session)
        await service.run(now, include_today=True)
    return f"https://scrapbox.io/{quote(project, safe='')}/{quote(PAGE_TITLE, safe='')}"


def main() -> None:
    print("活動ログを更新しています（初回は1分以上かかります）", flush=True)
    url = asyncio.run(update_once(datetime.now(JST)))
    print(f"活動ログを更新しました: {url}", flush=True)


if __name__ == "__main__":
    main()
