import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.scheduling import JST
from tools.update_activity_log import update_once

NOW = datetime(2026, 12, 31, 15, tzinfo=JST)
ENVIRON = {"COSENSE_PROJECT": "my proj", "COSENSE_SID": "sid", "GYAZO_ACCESS_TOKEN": "token"}


class UpdateActivityLogCommandTests(unittest.IsolatedAsyncioTestCase):
    async def test_updates_page_including_today_and_returns_url(self):
        service = SimpleNamespace(run=AsyncMock())
        with patch(
            "tools.update_activity_log.build_activity_log_service", return_value=service
        ) as build:
            url = await update_once(NOW, ENVIRON)
        self.assertEqual(build.call_args.args[:3], ("my proj", "sid", "token"))
        service.run.assert_awaited_once_with(NOW, include_today=True)
        self.assertEqual(
            url, "https://scrapbox.io/my%20proj/%E6%B4%BB%E5%8B%95%E3%83%AD%E3%82%B0"
        )

    async def test_missing_setting_is_reported_before_updating(self):
        for name in ENVIRON:
            environ = {key: value for key, value in ENVIRON.items() if key != name}
            with self.subTest(name=name), patch(
                "tools.update_activity_log.build_activity_log_service"
            ) as build:
                with self.assertRaisesRegex(RuntimeError, name):
                    await update_once(NOW, environ)
                build.assert_not_called()


if __name__ == "__main__":
    unittest.main()
