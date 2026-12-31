import json
import unittest
from pathlib import Path

from app.activity_log.color_scale import calculate_boundaries, color_level

FIXTURE = Path(__file__).parent / "fixtures" / "github_contributions.json"


class ColorScaleTests(unittest.TestCase):
    def test_matches_levels_shown_by_github(self):
        graphs = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(graphs), 8)
        for index, graph in enumerate(graphs):
            with self.subTest(graph=index):
                boundaries = calculate_boundaries(graph["counts"])
                self.assertEqual(
                    [color_level(count, boundaries) for count in graph["counts"]],
                    graph["levels"],
                )

    def test_uses_quarters_of_maximum_without_outliers(self):
        self.assertEqual(calculate_boundaries([0, 1, 2, 3, 10]), (2, 5, 7))

    def test_only_first_three_outliers_are_removed(self):
        counts = [1, 2, 3, 4] * 800 + [100, 200, 300, 400]
        self.assertEqual(calculate_boundaries(counts), (100, 200, 300))

    def test_only_first_outlier_is_removed_for_small_maximum(self):
        counts = [0, 1, 2, 3] * 80 + [14, 13]
        self.assertEqual(calculate_boundaries(counts), (3, 6, 9))

    def test_no_activity_has_level_zero(self):
        self.assertEqual(color_level(0, calculate_boundaries([0, 0])), 0)


if __name__ == "__main__":
    unittest.main()
