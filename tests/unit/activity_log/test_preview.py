import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.activity_log.aggregation import DailyRecord
from tools.preview_activity_log import TOOLTIP_SCRIPT, load_records, write_preview

RECORDS = [DailyRecord(date(2026, 12, 29), 32, 4), DailyRecord(date(2026, 12, 30), 45, 2)]


class PreviewTests(unittest.TestCase):
    def test_writes_page_that_shows_graphs_and_table(self):
        with tempfile.TemporaryDirectory() as directory:
            next_year = DailyRecord(date(2027, 1, 1), 7, 1)
            index = write_preview([*RECORDS, next_year], Path(directory))
            html = index.read_text(encoding="utf-8")
            positions = []
            for name in ("heatmap_2027.png", "heatmap_2026.png", "recent.png", "monthly.png"):
                self.assertTrue((Path(directory) / name).read_bytes().startswith(b"\x89PNG"))
                positions.append(html.index(f'src="{name}"'))
            self.assertEqual(positions, sorted(positions))
            self.assertIn("<h2>追加ページ数（全期間）</h2>", html)
            self.assertIn("<hr><h2>日別の記録</h2>", html)
            self.assertIn('<div id="L3"><img src="heatmap_2026.png"', html)
            self.assertIn('{"id": "3", "text": "[heatmap_2026.png]"}', html)
            self.assertIn(TOOLTIP_SCRIPT.read_text(encoding="utf-8"), html)
            self.assertIn("<td>2026-12-30</td><td>45</td><td>2</td>", html)

    def test_saved_records_can_be_edited_and_loaded(self):
        with tempfile.TemporaryDirectory() as directory:
            write_preview(RECORDS, Path(directory))
            path = Path(directory) / "records.csv"
            self.assertEqual(load_records(path), RECORDS)
            path.write_text(path.read_text(encoding="utf-8") + "2026-12-31,7,1\n", encoding="utf-8")
            self.assertEqual(load_records(path)[-1], DailyRecord(date(2026, 12, 31), 7, 1))


if __name__ == "__main__":
    unittest.main()
