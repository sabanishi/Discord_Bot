from bisect import bisect_left
from statistics import mean, stdev


OUTLIER_DEVIATIONS = 3.77972616981


def calculate_boundaries(counts: list[int]) -> tuple[int, int, int]:
    """GitHubのContribution graphと同じ方法で、色の段階の上限値を求める

    countsは日付の古い順に並べる
    計算方法の参照元はgithubstatsのquartile_boundaries
    https://github.com/akerl/githubstats/blob/main/lib/githubstats/data.rb
    """
    outliers = _find_outliers(counts)
    top = max(count for count in counts if count not in outliers)
    return top // 4, top * 2 // 4, top * 3 // 4


def color_level(count: int, boundaries: tuple[int, int, int]) -> int:
    if count == 0:
        return 0
    return bisect_left(boundaries, count) + 1


def _find_outliers(counts: list[int]) -> list[int]:
    unique_counts = list(dict.fromkeys(counts))
    if len(unique_counts) < 5:
        return []
    average = mean(counts)
    limit = stdev(counts) * OUTLIER_DEVIATIONS
    outliers = [count for count in unique_counts if abs(count - average) > limit]
    maximum = max(counts)
    return outliers[: 1 if maximum - average < 6 or maximum < 15 else 3]
