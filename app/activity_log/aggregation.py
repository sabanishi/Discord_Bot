from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Literal

from app.scheduling import JST


@dataclass(frozen=True)
class DailyRecord:
    day: date
    updated_lines: int
    added_pages: int


@dataclass(frozen=True)
class PageLine:
    line_id: str
    updated: int
    user_id: str
    text: str


@dataclass(frozen=True)
class LineChange:
    kind: Literal["insert", "update", "delete"]
    line_id: str
    text: str


@dataclass(frozen=True)
class PageCommit:
    commit_id: str
    parent_id: str | None
    user_id: str
    created: int
    changes: tuple[LineChange, ...]


@dataclass(frozen=True)
class PageActivity:
    """集計に使うページの状態。commitsは古い順に並べる"""

    title: str
    created: int
    lines: tuple[PageLine, ...]
    commits: tuple[PageCommit, ...]


def to_day(timestamp: int) -> date:
    return datetime.fromtimestamp(timestamp, JST).date()


def day_start(day: date) -> int:
    return int(datetime.combine(day, time(), JST).timestamp())


def aggregate_records(
    pages: list[PageActivity],
    days: list[date],
    bot_user_id: str,
) -> list[DailyRecord]:
    updated_lines: Counter[date] = Counter()
    added_pages: Counter[date] = Counter()
    for page in pages:
        updated_lines.update(_count_updated_lines(page, bot_user_id))
        added_pages[to_day(page.created)] += 1
    return [DailyRecord(day, updated_lines[day], added_pages[day]) for day in days]


def _count_updated_lines(page: PageActivity, bot_user_id: str) -> dict[date, int]:
    from_history = _count_from_history(page.commits, bot_user_id)
    from_lines = Counter(
        to_day(line.updated)
        for line in page.lines
        if line.user_id != bot_user_id and line.text.strip()
    )
    return {
        day: (
            from_history.get(day, 0)
            if _history_covers(page.commits, day)
            else max(from_history.get(day, 0), from_lines[day])
        )
        for day in set(from_history) | set(from_lines)
    }


def _history_covers(commits: tuple[PageCommit, ...], day: date) -> bool:
    """Cosenseは古い編集履歴を返さないため、その日の履歴がすべて揃っているか判定する"""
    if not commits:
        return False
    oldest = commits[0]
    return oldest.parent_id is None or oldest.created < day_start(day)


def _count_from_history(
    commits: tuple[PageCommit, ...],
    bot_user_id: str,
) -> dict[date, int]:
    """編集履歴を日ごとに再生し、その日の終わりに残る行を数える"""
    commits_by_day: defaultdict[date, list[PageCommit]] = defaultdict(list)
    for commit in commits:
        commits_by_day[to_day(commit.created)].append(commit)

    counts: dict[date, int] = {}
    for day, day_commits in commits_by_day.items():
        has_text: dict[str, bool] = {}
        for commit in day_commits:
            for change in commit.changes:
                if change.kind == "delete":
                    has_text.pop(change.line_id, None)
                elif commit.user_id != bot_user_id or change.line_id in has_text:
                    has_text[change.line_id] = bool(change.text.strip())
        counts[day] = sum(has_text.values())
    return counts
