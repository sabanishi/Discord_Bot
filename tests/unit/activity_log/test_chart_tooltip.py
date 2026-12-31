import json
import subprocess
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from matplotlib.figure import Figure

from app.activity_log.aggregation import DailyRecord
from app.activity_log.charts import (
    build_heatmap_figures,
    build_monthly_figure,
    build_recent_figure,
)
from app.activity_log.page import build_page_lines


SCRIPT = Path(__file__).resolve().parents[3] / "resources" / "userscripts" / "activity_log.user.js"
HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const { lines, title, image: hovered, rect, points } = JSON.parse(fs.readFileSync(0, "utf8"));
const listeners = {};
const image = { getBoundingClientRect: () => rect };
let tooltip = null;
const document = {
  documentElement: { clientWidth: 5000 },
  body: { appendChild: (element) => { tooltip = element; } },
  createElement: () => ({
    style: {}, offsetWidth: 100, offsetHeight: 40, remove() {},
    setAttribute() {},
  }),
  getElementById: (id) =>
    id === `L${lines.indexOf(hovered)}` ? { querySelector: () => image } : null,
  addEventListener: (name, listener) => { listeners[name] = listener; },
  removeEventListener() {},
};
const window = { addEventListener() {}, removeEventListener() {} };
const scrapbox = {
  Layout: "page",
  Page: { title, lines: lines.map((text, index) => ({ id: String(index), text })) },
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), { document, window, scrapbox });
const results = points.map(([x, y, onImage]) => {
  listeners.mousemove({ target: onImage ? image : {}, clientX: x, clientY: y });
  const shown = tooltip !== null && tooltip.style.display !== "none";
  return shown ? [tooltip.textContent, tooltip.style.left, tooltip.style.top] : null;
});
process.stdout.write(JSON.stringify(results));
"""


def make_records(first: date, last: date) -> list[DailyRecord]:
    return [
        DailyRecord(first + timedelta(offset), offset % 97, offset % 5)
        for offset in range((last - first).days + 1)
    ]


def day_label(day: date) -> str:
    return f"{day.year}年{day.month}月{day.day}日（{'月火水木金土日'[day.weekday()]}）"


def hover(
    records: list[DailyRecord],
    image: str,
    size: tuple[int, int],
    points: list[tuple[float, float]],
    scale: float = 1,
    title: str = "活動ログ",
    on_image: bool = True,
) -> list[list[str] | None]:
    width, height = size
    result = subprocess.run(
        ["node", "-e", HARNESS, str(SCRIPT)],
        input=json.dumps(
            {
                "lines": build_page_lines(
                    records,
                    [f"heatmap_{year}" for year in range(
                        records[-1].day.year, records[0].day.year - 1, -1
                    )],
                    "recent",
                    "monthly",
                ),
                "title": title,
                "image": f"[{image}]",
                "rect": {
                    "left": 30, "top": 200,
                    "width": width * scale, "height": height * scale,
                },
                "points": [
                    (30 + x * scale, 200 + y * scale, on_image) for x, y in points
                ],
            }
        ),
        capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout)


class HeatmapTooltipTests(unittest.TestCase):
    def setUp(self):
        self.records = make_records(date(2026, 5, 24), date(2028, 8, 31))
        self.boxes: dict[int, dict[date, tuple[float, float, float, float]]] = {}
        for figure in build_heatmap_figures(self.records):
            self.size = figure.canvas.get_width_height()
            axes = figure.axes[0]
            for patch in axes.patches:
                if patch.get_gid():
                    (left, bottom), (right, top) = axes.transData.transform(
                        [
                            (patch.get_x(), patch.get_y() + patch.get_height()),
                            (patch.get_x() + patch.get_width(), patch.get_y()),
                        ]
                    )
                    day = date.fromisoformat(patch.get_gid())
                    self.boxes.setdefault(day.year, {})[day] = (
                        left, self.size[1] - top, right, self.size[1] - bottom
                    )

    def hover(
        self,
        year: int,
        points: list[tuple[float, float]],
        scale: float = 1,
        title: str = "活動ログ",
        on_image: bool = True,
    ) -> list[list[str] | None]:
        return hover(
            self.records, f"heatmap_{year}", self.size, points, scale, title, on_image
        )

    def test_every_cell_shows_its_own_record_at_any_size(self):
        recorded = {record.day: record for record in self.records}
        self.assertEqual(
            {year: len(boxes) for year, boxes in self.boxes.items()},
            {2028: 366, 2027: 365, 2026: 365},
        )
        for year, boxes in self.boxes.items():
            centers = [((l + r) / 2, (t + b) / 2) for l, t, r, b in boxes.values()]
            expected = [
                f"{day_label(day)}\n更新 {recorded[day].updated_lines}行"
                if day in recorded else None
                for day in boxes
            ]
            for scale in (1, 0.5, 0.2, 1.37):
                with self.subTest(year=year, scale=scale):
                    texts = [shown and shown[0] for shown in self.hover(year, centers, scale)]
                    # 全件の一覧を直接比べると、失敗時の差分の作成に数分かかる
                    wrong = [pair for pair in zip(texts, expected, strict=True) if pair[0] != pair[1]]
                    self.assertEqual(wrong[:3], [])

    def test_tooltip_stays_centered_above_the_cell(self):
        left, top, right, bottom = self.boxes[2026][date(2026, 11, 25)]
        first, second = self.hover(2026, [(left + 2, top + 2), (right - 2, bottom - 2)])
        self.assertEqual(first, second)
        self.assertAlmostEqual(float(first[1][:-2]), 30 + (left + right) / 2 - 50, delta=0.1)
        self.assertLess(float(first[2][:-2]) + 40, 200 + top)

    def test_tooltip_is_hidden_outside_recorded_cells(self):
        left, top, right, bottom = self.boxes[2026][date(2026, 11, 25)]
        inside = ((left + right) / 2, (top + bottom) / 2)
        gap = (right + 3, (top + bottom) / 2)
        height = self.size[1]
        outside = [gap, (5, height / 2), (900, height - 20), (900, 5)]
        self.assertEqual(self.hover(2026, [inside, *outside])[1:], [None] * 4)
        self.assertEqual(self.hover(2026, [inside], on_image=False), [None])
        self.assertEqual(self.hover(2026, [inside], title="別のページ"), [None])


class LineChartTooltipTests(unittest.TestCase):
    def setUp(self):
        self.records = make_records(date(2026, 5, 24), date(2028, 8, 31))

    def assert_points(
        self,
        image: str,
        figure: Figure,
        texts: list[str],
        records: list[DailyRecord],
    ) -> None:
        axes = figure.axes[0]
        size = figure.canvas.get_width_height()
        points = [
            (x, size[1] - y)
            for x, y in axes.transData.transform(axes.lines[0].get_xydata())
        ]
        self.assertEqual(len(points), len(texts))
        axis_y = size[1] - axes.transAxes.transform((0, 0))[1]
        for scale in (1, 0.5, 0.2, 1.37):
            with self.subTest(image=image, scale=scale):
                on_line = hover(records, image, size, [(x + 1, y) for x, y in points], scale)
                near_axis = hover(
                    records, image, size, [(x - 1, axis_y - 5) for x, _ in points], scale
                )
                self.assertEqual([shown[0] for shown in on_line], texts)
                self.assertEqual(near_axis, on_line)
                for (_, left, top), (x, y) in zip(on_line, points):
                    # 画面の左端からはみ出す場合は端に寄せる
                    centered = max(0, 30 + x * scale - 50)
                    self.assertAlmostEqual(float(left[:-2]), centered, delta=0.1)
                    self.assertAlmostEqual(float(top[:-2]) + 46, 200 + y * scale, delta=0.1)
        outside = [(points[-1][0], axis_y + 15), (20, axis_y - 50)]
        self.assertEqual(hover(records, image, size, outside), [None, None])

    def test_recent_chart_shows_added_pages_of_the_nearest_day(self):
        self.assert_points(
            "recent",
            build_recent_figure(self.records),
            [f"{day_label(r.day)}\n追加 {r.added_pages}ページ" for r in self.records[-90:]],
            self.records,
        )

    def test_monthly_chart_shows_total_of_the_nearest_month(self):
        totals: Counter[tuple[int, int]] = Counter()
        for record in self.records:
            totals[record.day.year, record.day.month] += record.added_pages
        self.assert_points(
            "monthly",
            build_monthly_figure(self.records),
            [f"{year}年{month}月\n追加 {total}ページ" for (year, month), total in totals.items()],
            self.records,
        )

    def test_charts_with_one_point_or_only_zeros(self):
        single = [DailyRecord(date(2027, 1, 1), 0, 0)]
        self.assert_points(
            "recent", build_recent_figure(single), ["2027年1月1日（金）\n追加 0ページ"], single
        )
        self.assert_points(
            "monthly", build_monthly_figure(single), ["2027年1月\n追加 0ページ"], single
        )


if __name__ == "__main__":
    unittest.main()
