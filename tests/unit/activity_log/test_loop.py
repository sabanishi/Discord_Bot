import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.bot_jobs import activity_log_loop, register_scheduled_tasks
from app.scheduling import JST


class ActivityLogLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_runs_at_ten_past_midnight_and_reports_errors(self):
        client = SimpleNamespace(wait_until_ready=AsyncMock(), is_closed=lambda: False)
        config = SimpleNamespace(
            cosense_project="proj", cosense_sid="sid", gyazo_access_token="token",
            alert_channel_id=10, mention_target="@u",
        )
        state = SimpleNamespace(config=config, http_session=object())
        notifier = SimpleNamespace(send=AsyncMock())
        service = SimpleNamespace(run=AsyncMock())

        with patch("app.bot_jobs.run_daily_loop", new=AsyncMock()) as scheduler, patch(
            "app.bot_jobs.build_activity_log_service", return_value=service
        ) as build:
            await activity_log_loop(client, state, notifier)
            options = scheduler.await_args.kwargs
            self.assertEqual((options["hour"], options["minute"]), (0, 10))
            target = datetime(2027, 1, 1, 0, 10, tzinfo=JST)
            await options["job"](target)

        build.assert_called_once_with("proj", "sid", "token", state.http_session)
        service.run.assert_awaited_once_with(target)
        await options["on_error"](RuntimeError("failed"))
        channel, message = notifier.send.await_args.args
        self.assertEqual(channel, 10)
        self.assertEqual(
            message,
            "@u\n"
            "ああ、もう！活動ログを更新できませんでしたよ！\n"
            "せっかく私が毎日記録してあげているのに...早く原因を調べてください。\n"
            "<エラーログ>\nfailed",
        )

    async def test_loop_is_registered(self):
        created = []
        client = SimpleNamespace(loop=SimpleNamespace(create_task=created.append))
        state = SimpleNamespace(config=SimpleNamespace(link_warning_enabled=False))
        names = ("create_page_loop", "check_page_loop", "tactical_challenge_loop")
        marker = object()
        with patch.multiple("app.bot_jobs", **{name: Mock() for name in names}), patch(
            "app.bot_jobs.activity_log_loop", new=Mock(return_value=marker)
        ):
            register_scheduled_tasks(client, state, object())
        self.assertIn(marker, created)


if __name__ == "__main__":
    unittest.main()
