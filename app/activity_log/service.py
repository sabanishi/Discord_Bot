import asyncio
from datetime import date, datetime, timedelta

import aiohttp

from app.activity_log.aggregation import (
    DailyRecord,
    PageActivity,
    aggregate_records,
    day_start,
    to_day,
)
from app.activity_log.charts import (
    build_heatmap_figures,
    build_monthly_figure,
    build_recent_figure,
    render_png,
)
from app.activity_log.client import ActivityCosenseClient, JsonObject, PageOverview
from app.activity_log.page import (
    PAGE_TITLE,
    build_page_lines,
    parse_image_ids,
    parse_final_records,
)
from app.tactical_challenge.cosense_client import ICON_PAGE_CREATED_TIMESTAMP
from app.tactical_challenge.gyazo_client import GyazoClient


MAX_CONCURRENT_FETCHES = 4


def build_activity_log_service(
    project: str,
    sid: str,
    gyazo_access_token: str,
    session: aiohttp.ClientSession | None,
) -> "ActivityLogService":
    return ActivityLogService(
        ActivityCosenseClient(project, sid, session=session),
        GyazoClient(gyazo_access_token, session=session),
    )


def render_images(records: list[DailyRecord]) -> dict[str, bytes]:
    """ファイル名とグラフ画像を、ページに掲載する順に返す"""
    newest_year = records[-1].day.year
    figures = {
        f"heatmap_{newest_year - index}.png": figure
        for index, figure in enumerate(build_heatmap_figures(records))
    }
    figures["recent.png"] = build_recent_figure(records)
    figures["monthly.png"] = build_monthly_figure(records)
    return {name: render_png(figure) for name, figure in figures.items()}


class ActivityLogService:
    def __init__(self, cosense: ActivityCosenseClient, gyazo: GyazoClient):
        self.cosense = cosense
        self.gyazo = gyazo

    async def run(self, now: datetime, include_today: bool = False) -> None:
        """未記録分を記録し、活動ログページを更新する

        include_todayを指定すると、今日の値を途中経過として載せる
        途中経過の値は、その日が終わった後の更新で数え直す
        """
        existing_page = await self.cosense.fetch_page(PAGE_TITLE)
        saved_records = _saved_records(existing_page)
        records = await self._add_missing_records(
            saved_records, now.date(), include_today
        )
        if records == saved_records:
            return

        images = await asyncio.to_thread(render_images, records)
        uploads = [
            await self.gyazo.upload_image(image, name) for name, image in images.items()
        ]
        *heatmap_urls, recent_url, monthly_url = (
            upload.permalink_url for upload in uploads
        )
        lines = build_page_lines(records, heatmap_urls, recent_url, monthly_url)
        # 集計開始時刻を行の更新日時とし、日付をまたいで保存しても途中経過を確定扱いにしない
        await self.cosense.save_page(
            PAGE_TITLE, lines, existing_page, int(now.timestamp())
        )

        # ページから参照されなくなった後に消し、更新失敗時に表示中の画像を失わないようにする
        # Gyazoは同じ内容の画像に同じIDを返すため、引き続き掲載する画像は残す
        shown_ids = parse_image_ids(lines)
        for image_id in parse_image_ids(_texts(existing_page)):
            if image_id not in shown_ids:
                await self.gyazo.delete_image(image_id)

    async def collect(self, today: date) -> list[DailyRecord]:
        """書き込みを行わず、前日までの全記録を返す"""
        saved_records = _saved_records(await self.cosense.fetch_page(PAGE_TITLE))
        return await self._add_missing_records(saved_records, today)

    async def _add_missing_records(
        self,
        saved_records: list[DailyRecord],
        today: date,
        include_today: bool = False,
    ) -> list[DailyRecord]:
        overviews = [
            overview
            for overview in await self.cosense.fetch_page_overviews()
            if overview.title != PAGE_TITLE
        ]
        first_day = (
            saved_records[0].day if saved_records else _first_page_day(overviews)
        )
        saved_days = {record.day for record in saved_records}
        missing_days = [
            day
            for day in (
                first_day + timedelta(offset)
                for offset in range((today - first_day).days + include_today)
            )
            if day not in saved_days
        ]
        if not missing_days:
            return saved_records

        since = day_start(missing_days[0])
        bot_user_id = await self.cosense.fetch_own_user_id()
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_FETCHES)

        async def fetch(overview: PageOverview) -> PageActivity:
            async with semaphore:
                return await self.cosense.fetch_activity(overview, since)

        activities = await asyncio.gather(
            *(fetch(overview) for overview in overviews if overview.updated >= since)
        )
        added_records = aggregate_records(activities, missing_days, bot_user_id)
        return sorted(saved_records + added_records, key=lambda record: record.day)


def _first_page_day(overviews: list[PageOverview]) -> date:
    return to_day(
        min(
            overview.created
            for overview in overviews
            if overview.created != ICON_PAGE_CREATED_TIMESTAMP
        )
    )


def _texts(page: JsonObject | None) -> list[str]:
    return [line["text"] for line in page["lines"]] if page else []


def _saved_records(page: JsonObject | None) -> list[DailyRecord]:
    lines = _texts(page)
    has_content = any(line.strip() for line in lines[1:])
    if not has_content:
        return []
    return parse_final_records(lines, [line["updated"] for line in page["lines"]])
