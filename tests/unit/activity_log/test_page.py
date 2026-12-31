import unittest
from datetime import date

from app.activity_log.aggregation import DailyRecord
from app.activity_log.page import (
    PAGE_TITLE,
    ActivityPageError,
    build_page_lines,
    parse_image_ids,
    parse_records,
)

RECORDS = [
    DailyRecord(date(2026, 12, 29), 32, 4),
    DailyRecord(date(2026, 12, 30), 45, 2),
]
IMAGES = [f"https://gyazo.com/{character * 32}" for character in "abc"]


class ActivityPageTests(unittest.TestCase):
    def test_page_contains_graphs_and_table_in_order(self):
        self.assertEqual(PAGE_TITLE, "活動ログ")
        self.assertEqual(
            build_page_lines(RECORDS, *IMAGES),
            [
                "活動ログ",
                "[* 更新行数]",
                f"[{IMAGES[0]}]",
                "",
                "[* 追加ページ数（直近90日）]",
                f"[{IMAGES[1]}]",
                "",
                "[* 追加ページ数（全期間）]",
                f"[{IMAGES[2]}]",
                "",
                "[水平線.icon]",
                "table:日別の記録",
                "\t日付\t更新行数\t追加ページ数",
                "\t2026-12-30\t45\t2",
                "\t2026-12-29\t32\t4",
            ],
        )

    def test_records_and_images_can_be_read_back(self):
        lines = build_page_lines(RECORDS, *IMAGES)
        self.assertEqual(parse_records(lines), RECORDS)
        self.assertEqual(parse_image_ids(lines), ["a" * 32, "b" * 32, "c" * 32])

    def test_rejects_page_without_table_or_with_broken_row(self):
        with self.assertRaises(ActivityPageError):
            parse_records(["活動ログ", "本文"])
        with self.assertRaises(ActivityPageError):
            parse_records(build_page_lines(RECORDS, *IMAGES) + ["\t2026-12-28\tx\t1"])


if __name__ == "__main__":
    unittest.main()
