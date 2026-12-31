import json
from dataclasses import dataclass
from types import TracebackType
from urllib.parse import quote

import aiohttp

from app.activity_log.aggregation import LineChange, PageActivity, PageCommit, PageLine
from app.config import normalize_sid
from app.tactical_challenge.cosense_client import build_page_update_import_data


PAGE_LIST_LIMIT = 1000

JsonValue = str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject = dict[str, JsonValue]


@dataclass(frozen=True)
class PageOverview:
    page_id: str
    title: str
    created: int
    updated: int


class ActivityCosenseClient:
    def __init__(
        self,
        project: str,
        sid: str,
        session: aiohttp.ClientSession | None = None,
        base_url: str = "https://scrapbox.io",
        timeout_seconds: int = 30,
    ):
        self.encoded_project = quote(project, safe="")
        self.sid = normalize_sid(sid)
        self.session = session
        self.base_url = base_url
        self.timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    def _session_context(self) -> "aiohttp.ClientSession | _ExistingSessionContext":
        if self.session is not None:
            return _ExistingSessionContext(self.session)
        return aiohttp.ClientSession(timeout=self.timeout)

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json, text/plain, */*",
            "Cookie": f"connect.sid={self.sid}",
        }

    async def fetch_own_user_id(self) -> str:
        return (await self._get_json("users/me"))["id"]

    async def fetch_page_overviews(self) -> list[PageOverview]:
        overviews: list[PageOverview] = []
        while True:
            data = await self._get_json(
                f"pages/{self.encoded_project}",
                {"limit": str(PAGE_LIST_LIMIT), "skip": str(len(overviews))},
            )
            overviews.extend(
                PageOverview(page["id"], page["title"], page["created"], page["updated"])
                for page in data["pages"]
            )
            if not data["pages"] or len(overviews) >= data["count"]:
                return overviews

    async def fetch_page(self, title: str) -> JsonObject | None:
        """ページを取得し、保存されていない場合はNoneを返す"""
        page = await self._get_json(
            f"pages/v2/{self.encoded_project}/{quote(title, safe='')}"
        )
        return page if page.get("persistent") is True else None

    async def fetch_activity(self, overview: PageOverview, since: int) -> PageActivity:
        page = await self.fetch_page(overview.title)
        if page is None:
            raise RuntimeError(f"Scrapboxページが見つかりません: {overview.title}")
        return PageActivity(
            overview.title,
            overview.created,
            tuple(
                PageLine(line["id"], line["updated"], line["userId"], line["text"])
                for line in page["lines"]
            ),
            await self._fetch_commits(overview.page_id, since),
        )

    async def _fetch_commits(self, page_id: str, since: int) -> tuple[PageCommit, ...]:
        """sinceより前の履歴に届くまで新しい順にたどり、古い順に並べて返す"""
        commits: list[PageCommit] = []
        params: dict[str, str] = {}
        while True:
            data = await self._get_json(
                f"commits/{self.encoded_project}/{page_id}", params
            )
            commits.extend(_parse_commit(raw, page_id) for raw in data["commits"])
            if not data["hasMore"] or not data["commits"] or commits[-1].created < since:
                return tuple(reversed(commits))
            params = {"before": commits[-1].commit_id}

    async def save_page(
        self,
        title: str,
        lines: list[str],
        existing_page: JsonObject | None,
        now: int,
    ) -> None:
        import_data = build_page_update_import_data(
            title,
            lines,
            existing_page["created"] if existing_page else now,
            existing_page["lines"] if existing_page else [],
            now,
        )
        form = aiohttp.FormData()
        form.add_field(
            "import-file",
            json.dumps(import_data, ensure_ascii=False).encode("utf-8"),
            filename="import.json",
            content_type="application/octet-stream",
        )
        headers = {
            **self._headers(),
            "Origin": "https://scrapbox.io",
            "Referer": f"https://scrapbox.io/{self.encoded_project}/settings/page-data",
        }
        url = f"{self.base_url}/api/page-data/import/{self.encoded_project}.json"
        async with self._session_context() as session:
            async with session.post(url, headers=headers, data=form) as response:
                await _raise_for_status(response, f"{title}ページを更新できませんでした")

    async def _get_json(
        self, path: str, params: dict[str, str] | None = None
    ) -> JsonObject:
        async with self._session_context() as session:
            async with session.get(
                f"{self.base_url}/api/{path}", headers=self._headers(), params=params
            ) as response:
                await _raise_for_status(response, "Scrapboxの活動状況を取得できませんでした")
                return await response.json(content_type=None)


async def _raise_for_status(response: aiohttp.ClientResponse, message: str) -> None:
    if not 200 <= response.status < 300:
        body = await response.text()
        raise RuntimeError(f"{message}: status={response.status}, body={body[:500]}")


def _parse_commit(raw: JsonObject, page_id: str) -> PageCommit:
    return PageCommit(
        raw["id"],
        raw.get("parentId"),
        raw["userId"],
        raw["created"],
        tuple(
            change
            for raw_change in raw["changes"]
            if (change := _parse_change(raw_change, page_id)) is not None
        ),
    )


def _parse_change(raw: JsonObject, page_id: str) -> LineChange | None:
    if "_insert" in raw:
        return LineChange("insert", raw["lines"]["id"], raw["lines"]["text"])
    if "_delete" in raw:
        return LineChange("delete", raw["_delete"], "")
    # 新規ページのタイトル行は行の追加として残らない場合があり、その行IDはページIDと一致する
    if "title" in raw:
        return LineChange("update", page_id, raw["title"])
    # noTimestampUpdateはリンク先の改名に伴う自動置換を表し、手による編集ではない
    if "_update" in raw and not raw.get("noTimestampUpdate"):
        return LineChange("update", raw["_update"], raw["lines"]["text"])
    return None


class _ExistingSessionContext:
    def __init__(self, session: aiohttp.ClientSession):
        self.session = session

    async def __aenter__(self) -> aiohttp.ClientSession:
        return self.session

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None
