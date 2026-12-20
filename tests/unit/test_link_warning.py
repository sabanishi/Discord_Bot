import unittest
from unittest.mock import AsyncMock, MagicMock

from app.link_warning import LinkWarningState, PageSummary, ScrapboxLinkClient, extract_setting_links


class ScrapboxLinkClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_reads_exclusions_from_v2_page_api(self):
        session = MagicMock()
        response = session.get.return_value.__aenter__.return_value
        response.status = 200
        response.text = AsyncMock(return_value='{"links":["日記","人物"]}')
        response.json = AsyncMock(return_value={"links": ["日記", "人物"]})
        client = ScrapboxLinkClient("my-project", "sid", session=session)

        exclusions = await client.fetch_excluded_titles("除外/設定")

        self.assertEqual(exclusions, {"除外/設定", "日記", "人物"})
        session.get.assert_called_once_with(
            "https://scrapbox.io/api/pages/v2/my-project/%E9%99%A4%E5%A4%96%2F%E8%A8%AD%E5%AE%9A",
            headers={"Accept": "application/json, text/plain, */*", "Cookie": "connect.sid=sid"},
            params=None,
        )

    async def test_rejects_unsaved_exclusion_page(self):
        session = MagicMock()
        response = session.get.return_value.__aenter__.return_value
        response.status = 200
        response.text = AsyncMock(return_value='{"persistent":false,"links":[]}')
        response.json = AsyncMock(return_value={"persistent": False, "links": []})
        client = ScrapboxLinkClient("project", "sid", session=session)

        with self.assertRaisesRegex(RuntimeError, "除外設定"):
            await client.fetch_excluded_titles("除外設定")


class LinkWarningStateTest(unittest.TestCase):
    def setUp(self):
        self.state = LinkWarningState(warning_threshold=30, resolve_threshold=25)

    def test_initial_scan_notifies_existing_oversized_link(self):
        pages = [PageSummary("1", "KJ法", 40)]

        warnings = self.state.find_new_warnings(pages, set())

        self.assertEqual([page.title for page in warnings], ["KJ法"])

    def test_warns_once_until_resolved(self):
        self.state.find_new_warnings([PageSummary("1", "KJ法", 29)], set())

        warnings = self.state.find_new_warnings([PageSummary("1", "KJ法", 30)], set())
        self.assertEqual([page.title for page in warnings], ["KJ法"])

        self.state.mark_warned("1")
        self.assertEqual(
            self.state.find_new_warnings([PageSummary("1", "KJ法", 50)], set()),
            [],
        )
        self.assertEqual(
            self.state.find_new_warnings([PageSummary("1", "KJ法", 26)], set()),
            [],
        )

        self.state.find_new_warnings([PageSummary("1", "KJ法", 25)], set())
        warnings = self.state.find_new_warnings([PageSummary("1", "KJ法", 31)], set())
        self.assertEqual([page.title for page in warnings], ["KJ法"])

    def test_excluded_page_is_ignored(self):
        self.state.find_new_warnings([], {"diary"})
        warnings = self.state.find_new_warnings(
            [PageSummary("1", "diary", 100)],
            {"diary"},
        )
        self.assertEqual(warnings, [])


class ExtractSettingLinksTest(unittest.TestCase):
    def test_extracts_bracket_links_and_hashtags(self):
        self.assertEqual(
            extract_setting_links("#diary [人物] [読んだ本]"),
            {"diary", "人物", "読んだ本"},
        )


if __name__ == "__main__":
    unittest.main()
