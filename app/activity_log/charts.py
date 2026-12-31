import io
import math
from collections import Counter
from datetime import date, datetime, time, timedelta

import matplotlib_fontja  # noqa: F401  日本語フォントをmatplotlibへ登録する
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MaxNLocator

from app.activity_log.aggregation import DailyRecord
from app.activity_log.color_scale import calculate_boundaries, color_level


LEVEL_COLORS = ("#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39")
EMPTY_COLOR = "#ffffff"
EMPTY_EDGE_COLOR = "#e0e0e0"
TEXT_COLOR = "#191919"
SUB_TEXT_COLOR = "#666666"
GRID_COLOR = "#e7e7e7"
LINE_COLOR = "#2a78d6"
RECENT_DAYS = 90
MAX_POINTS_WITH_MARKERS = 60
MAX_DATE_LABELS = 12
IMAGE_WIDTH_INCHES = 12
IMAGE_DPI = 150

# resources/userscripts/activity_log.user.jsと同じ値にする（単位はピクセル）
YEAR_IMAGE_HEIGHT = 375
GRID_LEFT = 94
GRID_TOP = 100
CELL_SIZE = 31
LINE_IMAGE_HEIGHT = 450
PLOT_LEFT = 94
PLOT_RIGHT = 1780
PLOT_INSET = 50
PLOT_TOP = 20
PLOT_BOTTOM = 400
PLOT_HEADROOM = 1.1


def render_png(figure: Figure) -> bytes:
    output = io.BytesIO()
    FigureCanvasAgg(figure).print_png(output)
    return output.getvalue()


def build_heatmap_figures(records: list[DailyRecord]) -> list[Figure]:
    """1年を1枚とし、新しい年から順に返す"""
    years = range(records[-1].day.year, records[0].day.year - 1, -1)
    return [_build_year_figure(records, year) for year in years]


def _build_year_figure(records: list[DailyRecord], year: int) -> Figure:
    figure = Figure(
        figsize=(IMAGE_WIDTH_INCHES, YEAR_IMAGE_HEIGHT / IMAGE_DPI), dpi=IMAGE_DPI
    )
    left, right, top, bottom = -2, 54, -1.2, 8.8
    image_width = IMAGE_WIDTH_INCHES * IMAGE_DPI
    axes = figure.add_axes(
        (
            (GRID_LEFT + left * CELL_SIZE) / image_width,
            1 - (GRID_TOP + bottom * CELL_SIZE) / YEAR_IMAGE_HEIGHT,
            (right - left) * CELL_SIZE / image_width,
            (bottom - top) * CELL_SIZE / YEAR_IMAGE_HEIGHT,
        )
    )
    axes.set_xlim(left, right)
    axes.set_ylim(bottom, top)
    _draw_year(axes, records, year)
    return figure


def _draw_year(axes: Axes, records: list[DailyRecord], year: int) -> None:
    counts = {
        record.day: record.updated_lines
        for record in records
        if record.day.year == year
    }
    first_day = date(year, 1, 1)
    last_recorded = max(counts, default=first_day)
    boundaries = calculate_boundaries(
        [
            counts.get(first_day + timedelta(offset), 0)
            for offset in range((last_recorded - first_day).days + 1)
        ]
    )
    leading_days = _sunday_based_weekday(first_day)
    for offset in range((date(year + 1, 1, 1) - first_day).days):
        day = first_day + timedelta(offset)
        column = (offset + leading_days) // 7
        recorded = day in counts
        axes.add_patch(
            _cell(
                column,
                _sunday_based_weekday(day),
                LEVEL_COLORS[color_level(counts[day], boundaries)]
                if recorded
                else EMPTY_COLOR,
                edge_color=None if recorded else EMPTY_EDGE_COLOR,
                gid=day.isoformat(),
            )
        )
        if day.day == 1:
            axes.text(column, -0.35, f"{day.month}月", fontsize=9, color=SUB_TEXT_COLOR)
    for row, label in ((1, "月"), (3, "水"), (5, "金")):
        axes.text(
            -0.4, row + 0.5, label,
            fontsize=9, color=SUB_TEXT_COLOR, ha="right", va="center",
        )
    _draw_legend(axes, boundaries)
    axes.axis("off")
    axes.set_title(f"{year}年", loc="left", fontsize=12, color=TEXT_COLOR)


def _draw_legend(axes: Axes, boundaries: tuple[int, int, int]) -> None:
    first, second, third = boundaries
    labels = (
        "0",
        f"1–{first}",
        f"{first + 1}–{second}",
        f"{second + 1}–{third}",
        f"{third + 1}以上",
    )
    for level, label in enumerate(labels):
        column = 27.5 + level * 5
        axes.add_patch(_cell(column, 7.7, LEVEL_COLORS[level]))
        axes.text(
            column + 1.2, 8.2, label,
            fontsize=9, color=SUB_TEXT_COLOR, va="center",
        )


def _cell(
    column: float,
    row: float,
    color: str,
    edge_color: str | None = None,
    gid: str | None = None,
) -> FancyBboxPatch:
    return FancyBboxPatch(
        (column + 0.1, row + 0.1), 0.8, 0.8,
        boxstyle="round,pad=0,rounding_size=0.15",
        facecolor=color,
        edgecolor=edge_color or "none",
        linewidth=0.6 if edge_color else 0,
        gid=gid,
    )


def _sunday_based_weekday(day: date) -> int:
    return (day.weekday() + 1) % 7


def build_recent_figure(records: list[DailyRecord]) -> Figure:
    recent = records[-RECENT_DAYS:]
    return _build_line_figure(
        [record.day for record in recent],
        [record.added_pages for record in recent],
        [f"{record.day.month}/{record.day.day}" for record in recent],
    )


def build_monthly_figure(records: list[DailyRecord]) -> Figure:
    totals: Counter[date] = Counter()
    for record in records:
        totals[record.day.replace(day=1)] += record.added_pages
    months = sorted(totals)
    return _build_line_figure(
        months,
        [totals[month] for month in months],
        [f"{month.year}/{month.month}" for month in months],
    )


def _build_line_figure(days: list[date], counts: list[int], labels: list[str]) -> Figure:
    figure = Figure(
        figsize=(IMAGE_WIDTH_INCHES, LINE_IMAGE_HEIGHT / IMAGE_DPI), dpi=IMAGE_DPI
    )
    image_width = IMAGE_WIDTH_INCHES * IMAGE_DPI
    axes = figure.add_axes(
        (
            PLOT_LEFT / image_width,
            1 - PLOT_BOTTOM / LINE_IMAGE_HEIGHT,
            (PLOT_RIGHT - PLOT_LEFT) / image_width,
            (PLOT_BOTTOM - PLOT_TOP) / LINE_IMAGE_HEIGHT,
        )
    )
    marker = "o" if len(days) <= MAX_POINTS_WITH_MARKERS else None
    axes.plot(
        days, counts,
        color=LINE_COLOR, linewidth=2, marker=marker, markersize=5, clip_on=False,
    )
    # 点が1つだけのときは中央に置く
    period = days[-1] - days[0]
    padding = (
        period * (PLOT_INSET / (PLOT_RIGHT - PLOT_LEFT - 2 * PLOT_INSET)) or timedelta(1)
    )
    first, last = (datetime.combine(day, time()) for day in (days[0], days[-1]))
    axes.set_xlim(first - padding, last + padding)
    axes.set_ylim(0, max(max(counts), 1) * PLOT_HEADROOM)
    axes.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    # 最新の日付に必ずラベルが付くよう、末尾から等間隔に選ぶ
    interval = math.ceil(len(days) / MAX_DATE_LABELS)
    axes.set_xticks(days[::-interval][::-1], labels[::-interval][::-1])
    axes.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.tick_params(length=0, labelsize=9, labelcolor=SUB_TEXT_COLOR)
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(GRID_COLOR)
    return figure
