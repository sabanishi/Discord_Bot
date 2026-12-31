import json
import unittest
from datetime import date, datetime
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestServer

from app.activity_log.aggregation import DailyRecord
from app.activity_log.client import ActivityCosenseClient
from app.activity_log.page import ActivityPageError, build_page_lines, parse_image_ids, parse_records
from app.activity_log.service import ActivityLogService
from app.scheduling import JST
from app.tactical_challenge.gyazo_client import GyazoClient, GyazoUploadError

GYAZO_MODULE = "app.tactical_challenge.gyazo_client"


def moment(month: int, day: int, hour: int = 0, minute: int = 10) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=JST)


def at(month: int, day: int, hour: int = 12) -> int:
    return int(moment(month, day, hour, 0).timestamp())


class FakeServices:
    """読み書きした状態を保持し、再取得で確認できるCosenseとGyazoの代役"""

    def __init__(self):
        self.pages: dict[str, dict] = {}
        self.commits: dict[str, list[dict]] = {}
        self.images: dict[str, bytes] = {}
        self.upload_count = 0
        self.fetched_titles: list[str] = []
        self.fail_import = False
        self.fail_delete = False

    def add_page(self, title: str, created: int, updated: int, lines: list[dict], commits: list[dict] = ()):
        page_id = f"id{len(self.pages)}"
        self.pages[title] = {
            "id": page_id, "title": title, "created": created, "updated": updated,
            "persistent": True, "lines": lines,
        }
        self.commits[page_id] = list(commits)

    def app(self) -> web.Application:
        app = web.Application(client_max_size=50_000_000)
        app.router.add_get("/api/users/me", self.me)
        app.router.add_get("/api/pages/v2/proj/{title}", self.page)
        app.router.add_get("/api/pages/proj", self.page_list)
        app.router.add_get("/api/commits/proj/{id}", self.page_commits)
        app.router.add_post("/api/page-data/import/proj.json", self.import_page)
        app.router.add_post("/upload", self.upload)
        app.router.add_delete("/images/{id}", self.delete_image)
        return app

    async def me(self, request: web.Request) -> web.Response:
        assert request.headers["Cookie"] == "connect.sid=sid"
        return web.json_response({"id": "bot"})

    async def page_list(self, request: web.Request) -> web.Response:
        skip = int(request.query["skip"])
        pages = [{key: page[key] for key in ("id", "title", "created", "updated")} for page in self.pages.values()]
        return web.json_response({"count": len(pages), "pages": pages[skip:skip + 2]})

    async def page(self, request: web.Request) -> web.Response:
        title = request.match_info["title"]
        self.fetched_titles.append(title)
        return web.json_response(self.pages.get(title, {"persistent": False, "title": title, "lines": []}))

    async def page_commits(self, request: web.Request) -> web.Response:
        newest = sorted(self.commits[request.match_info["id"]], key=lambda item: -item["created"])
        before = request.query.get("before")
        if before:
            newest = newest[[item["id"] for item in newest].index(before) + 1:]
        return web.json_response({"commits": newest[:2], "hasMore": len(newest) > 2})

    async def import_page(self, request: web.Request) -> web.Response:
        if self.fail_import:
            return web.Response(status=500, text="import failed")
        form = await request.post()
        [page] = json.loads(form["import-file"].file.read())["pages"]
        lines = [{**line, "id": f"l{index}", "userId": "bot"} for index, line in enumerate(page["lines"])]
        self.add_page(page["title"], page["created"], page["updated"], lines)
        return web.json_response({"message": "ok"})

    async def upload(self, request: web.Request) -> web.Response:
        form = await request.post()
        self.upload_count += 1
        image = form["imagedata"].file.read()
        # Gyazoは同じ内容の画像に同じIDを返す
        image_id = next(
            (saved_id for saved_id, saved in self.images.items() if saved == image),
            f"{self.upload_count:032x}",
        )
        self.images[image_id] = image
        return web.json_response({
            "image_id": image_id, "permalink_url": f"https://gyazo.com/{image_id}",
            "url": f"https://i.gyazo.com/{image_id}.png",
        })

    async def delete_image(self, request: web.Request) -> web.Response:
        if self.fail_delete:
            return web.Response(status=500, text="delete failed")
        assert request.headers["Authorization"] == "Bearer token"
        del self.images[request.match_info["id"]]
        return web.json_response({"image_id": request.match_info["id"]})


def user_line(line_id: str, updated: int, text: str = "本文") -> dict:
    return {"id": line_id, "text": text, "userId": "user", "created": updated, "updated": updated}


def history(commit_id: str, created: int, *changes: dict, parent: str | None = "x") -> dict:
    return {"id": commit_id, "parentId": parent, "userId": "user", "created": created, "changes": list(changes)}


class ActivityLogServiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.fake = FakeServices()
        self.server = TestServer(self.fake.app())
        await self.server.start_server()
        self.addAsyncCleanup(self.server.close)
        base = str(self.server.make_url("")).rstrip("/")
        for name, path in (("GYAZO_UPLOAD_URL", "/upload"), ("GYAZO_IMAGE_API_URL", "/images")):
            patcher = patch(f"{GYAZO_MODULE}.{name}", base + path)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = ActivityCosenseClient("proj", "sid", base_url=base)
        self.service = ActivityLogService(self.client, GyazoClient("token"))

    def saved_lines(self) -> list[str]:
        return [line["text"] for line in self.fake.pages["活動ログ"]["lines"]]

    async def test_first_run_records_every_day_since_first_page(self):
        self.fake.add_page("!アイコン", 1, 1, [])
        self.fake.add_page("古い", at(12, 28), at(12, 28), [user_line("a", at(12, 28)), user_line("b", at(12, 28))])
        self.fake.add_page("新しい", at(12, 30), at(12, 31), [user_line("c", at(12, 31))], [
            history("1", at(12, 30, 9), {"_insert": "_end", "lines": {"id": "c", "text": "c"}}, parent=None),
            history("2", at(12, 30, 10), {"_insert": "_end", "lines": {"id": "d", "text": "d"}}),
            history("3", at(12, 30, 11), {"_insert": "_end", "lines": {"id": "e", "text": "e"}}),
            history("4", at(12, 30, 12), {"_delete": "d", "lines": -1}, {"linesCount": 2}),
            history("5", at(12, 31, 0), {"_update": "c", "lines": {"text": "今日"}}),
        ])

        await self.service.run(moment(12, 31))

        page = await self.client.fetch_page("活動ログ")
        self.assertEqual(
            parse_records([line["text"] for line in page["lines"]]),
            [
                DailyRecord(date(2026, 12, 28), 2, 1),
                DailyRecord(date(2026, 12, 29), 0, 0),
                DailyRecord(date(2026, 12, 30), 2, 1),
            ],
        )
        self.assertEqual(set(parse_image_ids(self.saved_lines())), set(self.fake.images))
        self.assertEqual(len(self.fake.images), 3)
        for image in self.fake.images.values():
            self.assertTrue(image.startswith(b"\x89PNG"))

    async def test_automatic_link_rename_is_not_counted(self):
        self.fake.add_page("ページ", at(12, 1), at(12, 30), [], [
            history("1", at(12, 29), {"_insert": "_end", "lines": {"id": "a", "text": "a"}}, parent=None),
            history("2", at(12, 30), {"_update": "a", "lines": {"text": "b"}, "noTimestampUpdate": True}),
        ])
        records = await self.service.collect(date(2026, 12, 31))
        self.assertEqual(records[-1], DailyRecord(date(2026, 12, 30), 0, 0))

    async def test_title_line_recorded_only_as_title_change_is_counted_once(self):
        self.fake.add_page("題名", at(12, 30), at(12, 30), [], [
            history("1", at(12, 30, 9), {"title": "題", "titleLc": "題"}, {"_insert": "_end", "lines": {"id": "a", "text": "a"}}, parent=None),
        ])
        self.fake.add_page("題名2", at(12, 30), at(12, 30), [], [
            history("2", at(12, 30, 9), {"_insert": "_end", "lines": {"id": "id1", "text": "題"}}, parent=None),
            history("3", at(12, 30, 10), {"_update": "id1", "lines": {"text": "題名2"}}, {"title": "題名2", "titleLc": "題名2"}),
        ])
        records = await self.service.collect(date(2026, 12, 31))
        self.assertEqual(records, [DailyRecord(date(2026, 12, 30), 3, 2)])

    def add_existing_log(self) -> list[DailyRecord]:
        existing = [DailyRecord(date(2026, 12, 27), 99, 9), DailyRecord(date(2026, 12, 28), 88, 8)]
        ids = [character * 32 for character in "abc"]
        self.fake.images = {image_id: b"old" for image_id in ids}
        lines = build_page_lines(
            existing, [f"https://gyazo.com/{ids[0]}"], *(f"https://gyazo.com/{image_id}" for image_id in ids[1:])
        )
        self.fake.add_page("活動ログ", at(12, 28), at(12, 30), [user_line(str(i), at(12, 30), t) for i, t in enumerate(lines)])
        return existing

    async def test_fills_missing_days_without_changing_saved_records(self):
        existing = self.add_existing_log()
        self.fake.add_page("古い", at(12, 27), at(12, 28), [user_line("a", at(12, 28))])
        self.fake.add_page("対象", at(12, 29), at(12, 30), [user_line("b", at(12, 29)), user_line("c", at(12, 30))])

        await self.service.run(moment(12, 31))

        self.assertEqual(
            parse_records(self.saved_lines()),
            existing + [DailyRecord(date(2026, 12, 29), 1, 1), DailyRecord(date(2026, 12, 30), 1, 0)],
        )
        self.assertNotIn("古い", self.fake.fetched_titles)
        self.assertEqual(set(parse_image_ids(self.saved_lines())), set(self.fake.images))
        self.assertEqual(self.fake.pages["活動ログ"]["created"], at(12, 28))

    async def test_each_year_has_its_own_heatmap_image(self):
        self.add_existing_log()
        await self.service.run(moment(12, 31).replace(year=2027, month=1, day=2))
        self.assertEqual(parse_records(self.saved_lines())[-1].day, date(2027, 1, 1))
        self.assertEqual(len(self.fake.images), 4)
        self.assertEqual(set(parse_image_ids(self.saved_lines())), set(self.fake.images))
        self.assertEqual(len(parse_image_ids(self.saved_lines()[2:4])), 2)

    async def test_manual_update_shows_today_and_next_run_finalizes_it(self):
        existing = self.add_existing_log()
        today = date(2026, 12, 29)
        self.fake.add_page("対象", at(12, 29, 9), at(12, 29, 9), [user_line("a", at(12, 29, 9))])

        await self.service.run(moment(12, 29, 10), include_today=True)
        self.assertEqual(
            parse_records(self.saved_lines()),
            existing + [DailyRecord(today, 1, 1)],
        )

        self.fake.add_page("追加", at(12, 29, 20), at(12, 29, 20), [user_line("b", at(12, 29, 20))])
        await self.service.run(moment(12, 29, 21), include_today=True)
        self.assertEqual(
            parse_records(self.saved_lines()),
            existing + [DailyRecord(today, 2, 2)],
        )

        self.fake.add_page("夜", at(12, 29, 23), at(12, 29, 23), [user_line("c", at(12, 29, 23))])
        await self.service.run(moment(12, 30))
        self.assertEqual(
            parse_records(self.saved_lines()), existing + [DailyRecord(today, 3, 3)]
        )
        self.assertEqual(set(parse_image_ids(self.saved_lines())), set(self.fake.images))

    async def test_unchanged_value_is_finalized_only_once(self):
        self.add_existing_log()
        await self.service.run(moment(12, 29, 10), include_today=True)
        await self.service.run(moment(12, 30))
        uploads = self.fake.upload_count
        await self.service.run(moment(12, 30, 9))
        self.assertEqual(self.fake.upload_count, uploads)
        self.assertEqual(parse_records(self.saved_lines())[-1], DailyRecord(date(2026, 12, 29), 0, 0))

    async def test_images_with_unchanged_content_are_kept(self):
        self.add_existing_log()
        await self.service.run(moment(12, 29, 10), include_today=True)
        await self.service.run(moment(12, 29, 11), include_today=True)
        shown = parse_image_ids(self.saved_lines())
        self.assertEqual(len(shown), 3)
        self.assertEqual(set(shown), set(self.fake.images))

    async def test_does_nothing_when_all_days_are_recorded(self):
        self.add_existing_log()
        before = self.saved_lines()
        await self.service.run(moment(12, 29))
        self.assertEqual(self.saved_lines(), before)
        self.assertEqual(len(self.fake.images), 3)

    async def test_failed_page_update_keeps_old_page_and_images(self):
        self.add_existing_log()
        before = self.saved_lines()
        self.fake.fail_import = True
        with self.assertRaisesRegex(RuntimeError, "import failed"):
            await self.service.run(moment(12, 31))
        self.assertEqual(self.saved_lines(), before)
        self.assertLessEqual({character * 32 for character in "abc"}, set(self.fake.images))

    async def test_failed_image_deletion_is_reported_after_saving(self):
        self.add_existing_log()
        self.fake.fail_delete = True
        with self.assertRaisesRegex(GyazoUploadError, "delete failed"):
            await self.service.run(moment(12, 31))
        self.assertEqual(parse_records(self.saved_lines())[-1].day, date(2026, 12, 30))

    async def test_empty_log_page_is_used_as_first_run(self):
        self.fake.add_page("活動ログ", at(12, 30), at(12, 30), [
            user_line("a", at(12, 30), "活動ログ"), user_line("b", at(12, 30), ""),
        ])
        self.fake.add_page("対象", at(12, 29), at(12, 29), [user_line("c", at(12, 29))])
        await self.service.run(moment(12, 31))
        self.assertEqual(
            parse_records(self.saved_lines()),
            [DailyRecord(date(2026, 12, 29), 1, 1), DailyRecord(date(2026, 12, 30), 0, 0)],
        )
        self.assertEqual(self.fake.pages["活動ログ"]["created"], at(12, 30))

    async def test_broken_log_page_is_not_overwritten(self):
        self.fake.add_page("活動ログ", at(12, 28), at(12, 28), [
            user_line("a", at(12, 28), "活動ログ"), user_line("b", at(12, 28), "手書きのメモ"),
        ])
        with self.assertRaises(ActivityPageError):
            await self.service.run(moment(12, 31))
        self.assertEqual(self.saved_lines(), ["活動ログ", "手書きのメモ"])


if __name__ == "__main__":
    unittest.main()
