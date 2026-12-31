import unittest
from datetime import date, datetime

from app.activity_log.aggregation import DailyRecord
from app.activity_log.page import (
    PAGE_TITLE,
    ActivityPageError,
    build_page_lines,
    parse_final_records,
    parse_image_ids,
    parse_records,
)
from app.scheduling import JST

RECORDS = [
    DailyRecord(date(2026, 12, 29), 32, 4),
    DailyRecord(date(2026, 12, 30), 45, 2),
]
NEWEST, OLDEST, RECENT, MONTHLY = (
    f"https://gyazo.com/{character * 32}" for character in "abcd"
)
IMAGES = ([NEWEST, OLDEST], RECENT, MONTHLY)


class ActivityPageTests(unittest.TestCase):
    def test_page_contains_graphs_and_table_in_order(self):
        self.assertEqual(PAGE_TITLE, "活動ログ")
        self.assertEqual(
            build_page_lines(RECORDS, *IMAGES),
            [
                "活動ログ",
                "[* 更新行数]",
                f"[{NEWEST}]",
                f"[{OLDEST}]",
                "",
                "",
                "[* 追加ページ数（直近90日）]",
                f"[{RECENT}]",
                "",
                "",
                "[* 追加ページ数（全期間）]",
                f"[{MONTHLY}]",
                "",
                "",
                "",
                "[水平線.icon]",
                "[* 依存しているUserScript]",
                " [活動ログでホバー表示を行うUserScript]",
                "",
                "table:日別の記録",
                "\t日付\t更新行数\t追加ページ数",
                "\t2026-12-30\t45\t2",
                "\t2026-12-29\t32\t4",
            ],
        )

    def test_records_and_images_can_be_read_back(self):
        lines = build_page_lines(RECORDS, *IMAGES)
        self.assertEqual(parse_records(lines), RECORDS)
        self.assertEqual(parse_image_ids(lines), [character * 32 for character in "abcd"])

    def test_record_written_before_its_day_ended_is_not_final(self):
        lines = build_page_lines(RECORDS, *IMAGES)
        midnight = int(datetime(2026, 12, 31, tzinfo=JST).timestamp())
        self.assertEqual(parse_final_records(lines, [midnight - 1] * len(lines)), RECORDS[:1])
        self.assertEqual(parse_final_records(lines, [midnight] * len(lines)), RECORDS)

    def test_rejects_page_without_table_or_with_broken_row(self):
        with self.assertRaises(ActivityPageError):
            parse_records(["活動ログ", "本文"])
        with self.assertRaises(ActivityPageError):
            parse_records(build_page_lines(RECORDS, *IMAGES) + ["\t2026-12-28\tx\t1"])


if __name__ == "__main__":
    unittest.main()
