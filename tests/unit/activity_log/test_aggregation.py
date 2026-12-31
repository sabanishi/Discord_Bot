import unittest
from datetime import date, datetime

from app.activity_log.aggregation import (
    DailyRecord,
    LineChange,
    PageActivity,
    PageCommit,
    PageLine,
    aggregate_records,
)
from app.scheduling import JST

BOT = "bot"
USER = "user"
DAY = date(2026, 12, 30)


def at(day: int, hour: int, minute: int = 0) -> int:
    return int(datetime(2026, 12, day, hour, minute, tzinfo=JST).timestamp())


def commit(created: int, *changes: LineChange, user: str = USER, parent: str | None = "p") -> PageCommit:
    return PageCommit(f"c{created}", parent, user, created, changes)


def insert(line_id: str, text: str = "本文") -> LineChange:
    return LineChange("insert", line_id, text)


def update(line_id: str, text: str = "変更") -> LineChange:
    return LineChange("update", line_id, text)


def delete(line_id: str) -> LineChange:
    return LineChange("delete", line_id, "")


def page(*commits: PageCommit, created: int = at(1, 0), lines: tuple[PageLine, ...] = ()) -> PageActivity:
    return PageActivity("ページ", created, lines, commits)


def lines_on(target: PageActivity, day: date = DAY) -> int:
    return aggregate_records([target], [day], BOT)[0].updated_lines


class UpdatedLinesFromHistoryTests(unittest.TestCase):
    def test_counts_inserted_and_updated_lines_once_per_day(self):
        target = page(
            commit(at(29, 10), insert("old")),
            commit(at(30, 10), insert("a"), update("old")),
            commit(at(30, 11), update("a"), update("old")),
        )
        self.assertEqual(lines_on(target), 2)

    def test_same_line_is_counted_on_each_day_it_changes(self):
        target = page(commit(at(29, 10), insert("a")), commit(at(30, 10), update("a")))
        records = aggregate_records([target], [date(2026, 12, 29), DAY], BOT)
        self.assertEqual([record.updated_lines for record in records], [1, 1])

    def test_excludes_deleted_blank_and_bot_lines(self):
        target = page(
            commit(at(29, 10), insert("old")),
            commit(at(30, 10), insert("deleted"), insert("blank", " 　\t"), insert("cleared"), insert("kept")),
            commit(at(30, 11), delete("deleted"), update("cleared", "")),
            commit(at(30, 12), insert("bot-line"), update("old"), user=BOT),
        )
        self.assertEqual(lines_on(target), 1)

    def test_line_edited_by_both_user_and_bot_is_counted(self):
        target = page(
            commit(at(29, 10), insert("a")),
            commit(at(30, 10), update("a")),
            commit(at(30, 11), update("a"), user=BOT),
        )
        self.assertEqual(lines_on(target), 1)

    def test_line_deleted_on_a_later_day_stays_counted(self):
        target = page(
            commit(at(29, 10), insert("a")),
            commit(at(30, 10), insert("b")),
            commit(at(31, 0, 5), delete("b")),
        )
        self.assertEqual(lines_on(target), 1)

    def test_day_boundary_is_midnight_in_japan(self):
        target = page(
            commit(at(29, 23, 59), insert("before")),
            commit(at(30, 0), insert("first")),
            commit(at(30, 23, 59), insert("last")),
            commit(at(31, 0), insert("after")),
        )
        self.assertEqual(lines_on(target), 2)

    def test_complete_history_takes_priority_over_line_timestamps(self):
        target = page(
            commit(at(29, 10), insert("a")),
            commit(at(30, 12), update("a"), user=BOT),
            lines=(PageLine("a", at(30, 12), USER, "本文"),),
        )
        self.assertEqual(lines_on(target), 0)


class UpdatedLinesWithoutCompleteHistoryTests(unittest.TestCase):
    def test_uses_last_updated_time_of_remaining_lines(self):
        target = page(
            lines=(
                PageLine("a", at(30, 10), USER, "本文"),
                PageLine("b", at(30, 11), BOT, "Bot"),
                PageLine("c", at(30, 12), USER, " "),
                PageLine("d", at(29, 12), USER, "前日"),
            )
        )
        self.assertEqual(lines_on(target), 1)

    def test_uses_larger_value_when_history_starts_in_the_middle_of_the_day(self):
        lines = (PageLine("a", at(30, 9), USER, "a"), PageLine("b", at(30, 15), USER, "b"))
        self.assertEqual(lines_on(page(commit(at(30, 15), insert("b")), lines=lines)), 2)

        many = commit(at(30, 15), insert("b"), insert("c"), insert("d"))
        self.assertEqual(lines_on(page(many, lines=lines)), 3)


class AddedPagesTests(unittest.TestCase):
    def test_counts_pages_created_on_the_day_and_ignores_icon_pages(self):
        pages = [
            page(created=at(30, 0)),
            page(created=at(30, 23, 59)),
            page(created=at(31, 0)),
            page(created=1),
        ]
        self.assertEqual(
            aggregate_records(pages, [DAY], BOT),
            [DailyRecord(DAY, updated_lines=0, added_pages=2)],
        )


if __name__ == "__main__":
    unittest.main()
