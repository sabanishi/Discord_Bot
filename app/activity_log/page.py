import re
from datetime import date

from app.activity_log.aggregation import DailyRecord


PAGE_TITLE = "活動ログ"
HEATMAP_HEADING = "更新行数"
RECENT_HEADING = "追加ページ数（直近90日）"
MONTHLY_HEADING = "追加ページ数（全期間）"
SEPARATOR_LINE = "[水平線.icon]"
TABLE_LINE = "table:日別の記録"
TABLE_HEADER = ("日付", "更新行数", "追加ページ数")
GYAZO_IMAGE_PATTERN = re.compile(r"\[https://gyazo\.com/([0-9a-f]{32})]")


class ActivityPageError(ValueError):
    pass


def build_page_lines(
    records: list[DailyRecord],
    heatmap_url: str,
    recent_url: str,
    monthly_url: str,
) -> list[str]:
    return [
        PAGE_TITLE,
        f"[* {HEATMAP_HEADING}]",
        f"[{heatmap_url}]",
        "",
        f"[* {RECENT_HEADING}]",
        f"[{recent_url}]",
        "",
        f"[* {MONTHLY_HEADING}]",
        f"[{monthly_url}]",
        "",
        SEPARATOR_LINE,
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
    try:
        rows = lines[lines.index(TABLE_LINE) + 2 :]
    except ValueError as exc:
        raise ActivityPageError(f"{PAGE_TITLE}ページに記録表がありません") from exc

    records: list[DailyRecord] = []
    for row in rows:
        if not row.strip():
            continue
        try:
            day, updated_lines, added_pages = row.strip().split("\t")
            records.append(
                DailyRecord(date.fromisoformat(day), int(updated_lines), int(added_pages))
            )
        except ValueError as exc:
            raise ActivityPageError(
                f"{PAGE_TITLE}ページの記録表を読み取れません: {row}"
            ) from exc
    if not records:
        raise ActivityPageError(f"{PAGE_TITLE}ページの記録表が空です")
    return sorted(records, key=lambda record: record.day)


def parse_image_ids(lines: list[str]) -> list[str]:
    return [image_id for line in lines for image_id in GYAZO_IMAGE_PATTERN.findall(line)]
