import re
from datetime import date, timedelta

from app.activity_log.aggregation import DailyRecord, day_start


PAGE_TITLE = "活動ログ"
HEATMAP_HEADING = "更新行数"
RECENT_HEADING = "追加ページ数（直近90日）"
MONTHLY_HEADING = "追加ページ数（全期間）"
USER_SCRIPT_HEADING = "依存しているUserScript"
USER_SCRIPT_PAGE_TITLE = "活動ログでホバー表示を行うUserScript"
SEPARATOR_LINE = "[水平線.icon]"
TABLE_LINE = "table:日別の記録"
TABLE_HEADER = ("日付", "更新行数", "追加ページ数")
GYAZO_IMAGE_PATTERN = re.compile(r"\[https://gyazo\.com/([0-9a-f]{32})]")


class ActivityPageError(ValueError):
    pass


def build_page_lines(
    records: list[DailyRecord],
    heatmap_urls: list[str],
    recent_url: str,
    monthly_url: str,
) -> list[str]:
    return [
        PAGE_TITLE,
        f"[* {HEATMAP_HEADING}]",
        *(f"[{url}]" for url in heatmap_urls),
        "",
        "",
        f"[* {RECENT_HEADING}]",
        f"[{recent_url}]",
        "",
        "",
        f"[* {MONTHLY_HEADING}]",
        f"[{monthly_url}]",
        "",
        "",
        "",
        SEPARATOR_LINE,
        f"[* {USER_SCRIPT_HEADING}]",
        f" [{USER_SCRIPT_PAGE_TITLE}]",
        "",
        TABLE_LINE,
        _table_row(*TABLE_HEADER),
        *(
            _table_row(record.day.isoformat(), record.updated_lines, record.added_pages)
            for record in reversed(records)
        ),
    ]


def _table_row(*cells: str | int) -> str:
    return "".join(f"\t{cell}" for cell in cells)


def parse_records(lines: list[str]) -> list[DailyRecord]:
    """記録表を日付の古い順に読み取る"""
    return sorted(_parse_table(lines).values(), key=lambda record: record.day)


def parse_final_records(lines: list[str], updated_times: list[int]) -> list[DailyRecord]:
    """その日が終わってから書き込まれた記録だけを、日付の古い順に読み取る"""
    return sorted(
        (
            record
            for index, record in _parse_table(lines).items()
            if updated_times[index] >= day_start(record.day + timedelta(1))
        ),
        key=lambda record: record.day,
    )


def _parse_table(lines: list[str]) -> dict[int, DailyRecord]:
    """記録表の行番号と記録の対応を返す"""
    try:
        first_row = lines.index(TABLE_LINE) + 2
    except ValueError as exc:
        raise ActivityPageError(f"{PAGE_TITLE}ページに記録表がありません") from exc

    records: dict[int, DailyRecord] = {}
    for index, row in enumerate(lines[first_row:], first_row):
        if not row.strip():
            continue
        try:
            day, updated_lines, added_pages = row.strip().split("\t")
            records[index] = DailyRecord(
                date.fromisoformat(day), int(updated_lines), int(added_pages)
            )
        except ValueError as exc:
            raise ActivityPageError(
                f"{PAGE_TITLE}ページの記録表を読み取れません: {row}"
            ) from exc
    if not records:
        raise ActivityPageError(f"{PAGE_TITLE}ページの記録表が空です")
    return records


def parse_image_ids(lines: list[str]) -> list[str]:
    return [image_id for line in lines for image_id in GYAZO_IMAGE_PATTERN.findall(line)]
