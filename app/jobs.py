from urllib.parse import quote
from datetime import datetime
from app.diary import build_page_from_template, normalize_lines
from app.notifications import DiscordNotifier
from app.runtime import RuntimeState


def get_page_url(state: RuntimeState, title: str) -> str:
    project = quote(state.config.cosense_project, safe="")
    encoded_title = quote(title, safe="")
    return f"https://scrapbox.io/{project}/{encoded_title}"


async def run_create_job(state: RuntimeState, notifier: DiscordNotifier, target: datetime) -> None:
    template_lines = await state.diary_client.fetch_template_lines()
    title, lines = build_page_from_template(target, template_lines)
    page_url = await state.diary_client.create_page(title, lines)
    await notifier.send(
        state.config.default_channel_id,
        f"おはようございます。今日の日記ページはこちらです。\n{page_url}",
    )


async def run_check_job(state: RuntimeState, notifier: DiscordNotifier, target: datetime) -> None:
    template_lines = await state.diary_client.fetch_template_lines()
    title, expected_lines = build_page_from_template(target, template_lines)
    actual_lines = await state.diary_client.fetch_page_lines(title)
    expected = normalize_lines(expected_lines)
    actual = normalize_lines(actual_lines)
    if actual != expected:
        return

    page_url = get_page_url(state, title)
    await notifier.send(
        state.config.alert_channel_id,
        f"{state.config.mention_target}\n"
        f"もう、何やってたんですか！　まだ日記が更新されていませんよ！\n"
        f"早く済ませてください。\n{page_url}",
    )
