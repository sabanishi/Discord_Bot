import argparse
import asyncio
import csv
import json
import webbrowser
from datetime import date, datetime
from pathlib import Path
from typing import Mapping

import aiohttp

from app.activity_log.aggregation import DailyRecord
from app.activity_log.page import (
    HEATMAP_HEADING,
    MONTHLY_HEADING,
    PAGE_TITLE,
    RECENT_HEADING,
    TABLE_HEADER,
    build_page_lines,
)
from app.activity_log.service import (
    build_activity_log_service,
    render_images,
)
from app.config import load_config
from app.scheduling import JST


DEFAULT_OUTPUT = Path("build/activity_log")
RECORDS_FILE = "records.csv"
TOOLTIP_SCRIPT = (
    Path(__file__).resolve().parents[1] / "resources" / "userscripts" / "activity_log.user.js"
)
STYLE = """
body { max-width: 960px; margin: 32px auto; padding: 0 16px; font-family: sans-serif; color: #191919; }
img { width: 100%; }
td, th { padding: 2px 16px; text-align: right; border-bottom: 1px solid #e7e7e7; }
"""


async def collect_records(
    today: date, environ: Mapping[str, str] | None = None
) -> list[DailyRecord]:
    config = load_config(environ)
    if not config.cosense_project or not config.cosense_sid:
        raise RuntimeError("環境変数 COSENSE_PROJECT と COSENSE_SID を設定してください")
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=30)
    ) as session:
        service = build_activity_log_service(
            config.cosense_project, config.cosense_sid, "", session
        )
        return await service.collect(today)


def load_records(path: Path) -> list[DailyRecord]:
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))[1:]
    return [DailyRecord(date.fromisoformat(day), int(lines), int(pages)) for day, lines, pages in rows]


def write_preview(records: list[DailyRecord], output: Path) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    images = render_images(records)
    for name, image in images.items():
        (output / name).write_bytes(image)
    with (output / RECORDS_FILE).open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(TABLE_HEADER)
        writer.writerows(
            (record.day.isoformat(), record.updated_lines, record.added_pages)
            for record in records
        )

    *heatmap_names, recent_name, monthly_name = images
    lines = build_page_lines(records, heatmap_names, recent_name, monthly_name)
    graphs = "".join(
        f"<h2>{heading}</h2>"
        + "".join(
            f'<div id="L{lines.index(f"[{name}]")}"><img src="{name}" alt="{heading}"></div>'
            for name in names
        )
        for heading, names in (
            (HEATMAP_HEADING, heatmap_names),
            (RECENT_HEADING, [recent_name]),
            (MONTHLY_HEADING, [monthly_name]),
        )
    )
    header = "".join(f"<th>{cell}</th>" for cell in TABLE_HEADER)
    rows = "".join(
        f"<tr><td>{record.day}</td><td>{record.updated_lines}</td>"
        f"<td>{record.added_pages}</td></tr>"
        for record in reversed(records)
    )
    # UserScriptをそのまま動かすため、Scrapboxのページ情報と同じ形のデータを渡す
    page = {
        "Layout": "page",
        "Page": {
            "title": PAGE_TITLE,
            "lines": [{"id": str(number), "text": text} for number, text in enumerate(lines)],
        },
    }
    index = output / "index.html"
    index.write_text(
        f'<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>{PAGE_TITLE}</title>'
        f"<style>{STYLE}</style><h1>{PAGE_TITLE}</h1>{graphs}"
        f"<hr><h2>日別の記録</h2><table><tr>{header}</tr>{rows}</table>"
        f"<script>const scrapbox = {json.dumps(page, ensure_ascii=False)};</script>"
        f"<script>{TOOLTIP_SCRIPT.read_text(encoding='utf-8')}</script></html>",
        encoding="utf-8",
    )
    return index


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="活動ログページの見本をローカルに作成します（ScrapboxとGyazoへの書き込みなし）"
    )
    parser.add_argument("--records", type=Path, help="Scrapboxへ接続せず、指定したCSVから描画する")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="見本の保存先")
    parser.add_argument("--open", action="store_true", help="作成した見本をブラウザで開く")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.records:
        records = load_records(args.records)
    else:
        print("Scrapboxから活動状況を読み取っています（1分ほどかかります）", flush=True)
        records = asyncio.run(collect_records(datetime.now(JST).date()))
    index = write_preview(records, args.output).resolve()
    print(f"見本を作成しました: {index}", flush=True)
    if args.open:
        webbrowser.open(index.as_uri())


if __name__ == "__main__":
    main()
