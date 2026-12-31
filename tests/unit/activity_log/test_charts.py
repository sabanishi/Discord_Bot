import io
import unittest
from datetime import date, timedelta

from matplotlib.colors import to_hex
from matplotlib.image import imread

from app.activity_log.aggregation import DailyRecord
from app.activity_log.charts import (
    LEVEL_COLORS,
    build_heatmap_figure,
    build_monthly_figure,
    build_recent_figure,
    render_png,
)


def records(start: date, count: int) -> list[DailyRecord]:
    return [DailyRecord(start + timedelta(index), index % 9, index % 4) for index in range(count)]


class HeatmapTests(unittest.TestCase):
    def test_years_are_stacked_from_newest_with_own_boundaries(self):
        figure = build_heatmap_figure(
            [
                DailyRecord(date(2026, 12, 30), 40, 1),
                DailyRecord(date(2026, 12, 31), 10, 1),
                DailyRecord(date(2027, 1, 1), 400, 1),
                DailyRecord(date(2027, 1, 2), 0, 1),
            ]
        )
        self.assertEqual([axes.get_title(loc="left") for axes in figure.axes], ["2027年", "2026年"])

        def colors(index: int) -> dict[str, str]:
            return {
                patch.get_gid(): to_hex(patch.get_facecolor())
                for patch in figure.axes[index].patches
                if patch.get_gid()
            }

        newest, oldest = colors(0), colors(1)
        self.assertEqual(len(newest), 365)
        self.assertEqual(newest["2027-01-01"], LEVEL_COLORS[4])
        self.assertEqual(newest["2027-01-02"], LEVEL_COLORS[0])
        self.assertEqual(newest["2027-01-03"], "#ffffff")
        self.assertEqual(oldest["2026-12-30"], LEVEL_COLORS[4])
        self.assertEqual(oldest["2026-12-31"], LEVEL_COLORS[1])
        self.assertEqual(oldest["2026-12-29"], "#ffffff")

        labels = [{text.get_text() for text in axes.texts} for axes in figure.axes]
        self.assertLessEqual({"0", "1–100", "101–200", "201–300", "301以上"}, labels[0])
        self.assertLessEqual({"0", "1–10", "11–20", "21–30", "31以上"}, labels[1])


class LineChartTests(unittest.TestCase):
    def test_recent_chart_shows_latest_ninety_days(self):
        source = records(date(2026, 8, 1), 120)
        line = build_recent_figure(source).axes[0].lines[0]
        self.assertEqual(list(line.get_xdata()), [record.day for record in source[-90:]])
        self.assertEqual(list(line.get_ydata()), [record.added_pages for record in source[-90:]])

    def test_recent_chart_labels_the_latest_day_and_even_intervals(self):
        axes = build_recent_figure(records(date(2026, 10, 2), 90)).axes[0]
        labels = [label.get_text() for label in axes.get_xticklabels()]
        self.assertEqual(labels[-3:], ["12/14", "12/22", "12/30"])
        self.assertEqual(len(labels), 12)

    def test_monthly_chart_sums_every_month(self):
        source = [
            DailyRecord(date(2026, 11, 30), 1, 3),
            DailyRecord(date(2026, 12, 1), 1, 2),
            DailyRecord(date(2026, 12, 31), 1, 5),
            DailyRecord(date(2027, 1, 1), 1, 1),
        ]
        line = build_monthly_figure(source).axes[0].lines[0]
        self.assertEqual(list(line.get_xdata()), [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)])
        self.assertEqual(list(line.get_ydata()), [3, 7, 1])

    def test_figures_are_rendered_as_png(self):
        source = records(date(2026, 12, 1), 30)
        for build in (build_heatmap_figure, build_recent_figure, build_monthly_figure):
            with self.subTest(build=build.__name__):
                image = imread(io.BytesIO(render_png(build(source))), format="png")
                self.assertGreater(image.shape[1], 1000)
                self.assertGreater(float(image.std()), 0)


if __name__ == "__main__":
    unittest.main()
