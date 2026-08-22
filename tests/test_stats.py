import unittest
from datetime import datetime, timedelta, timezone

from gitstory.stats import compute_stats
from tests.helpers import make_commit

_TZ = timezone(timedelta(hours=-5))


def _dt(day, hour=12, minute=0):
    return datetime(2024, 1, day, hour, minute, tzinfo=_TZ)


class TestComputeStats(unittest.TestCase):
    def test_empty_commit_list_raises(self):
        with self.assertRaises(ValueError):
            compute_stats([])

    def test_basic_counts(self):
        commits = [
            make_commit(sha="1", date=_dt(1), author_email="a@x.com"),
            make_commit(sha="2", date=_dt(2), author_email="a@x.com"),
            make_commit(sha="3", date=_dt(3), author_email="b@x.com"),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.total_commits, 3)
        self.assertEqual(stats.total_authors, 2)
        self.assertEqual(stats.span_days, 3)
        self.assertEqual(stats.active_days, 3)

    def test_night_owl_commit_is_the_latest_at_night_not_the_longest_message(self):
        # Regression test: an earlier version of _night_score was
        # inverted and picked a 2pm commit over an 11:30pm one.
        commits = [
            make_commit(sha="daytime", date=_dt(1, hour=14), subject="short"),
            make_commit(sha="midnight", date=_dt(1, hour=23, minute=30), subject="x"),
            make_commit(sha="morning", date=_dt(2, hour=9), subject="short too"),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.latest_night_commit.sha, "midnight")

    def test_night_owl_prefers_3am_over_11pm(self):
        commits = [
            make_commit(sha="eleven_pm", date=_dt(1, hour=23)),
            make_commit(sha="three_am", date=_dt(2, hour=3)),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.latest_night_commit.sha, "three_am")

    def test_biggest_commit_by_total_lines_changed(self):
        commits = [
            make_commit(sha="small", date=_dt(1), insertions=1, deletions=0),
            make_commit(sha="big", date=_dt(2), insertions=100, deletions=50),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.biggest_commit.sha, "big")

    def test_longest_message_commit(self):
        commits = [
            make_commit(sha="short", date=_dt(1), subject="fix"),
            make_commit(sha="long", date=_dt(2), subject="a much longer commit message here"),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.longest_message_commit.sha, "long")

    def test_longest_streak_counts_consecutive_active_days_only(self):
        # active: day 1,2,3 (streak of 3), then gap, then day 6 (streak of 1)
        commits = [make_commit(sha=str(d), date=_dt(d)) for d in (1, 2, 3, 6)]
        stats = compute_stats(commits)
        self.assertEqual(stats.longest_streak_days, 3)

    def test_longest_gap_counts_consecutive_inactive_days_within_span(self):
        # commits on day 1 and day 10 -> 8 fully-inactive days between them (2..9)
        commits = [make_commit(sha="a", date=_dt(1)), make_commit(sha="b", date=_dt(10))]
        stats = compute_stats(commits)
        self.assertEqual(stats.longest_gap_days, 8)

    def test_busiest_date_picks_day_with_most_commits(self):
        commits = [
            make_commit(sha="1", date=_dt(1)),
            make_commit(sha="2", date=_dt(2)),
            make_commit(sha="3", date=_dt(2, hour=15)),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.busiest_date, _dt(2).date())
        self.assertEqual(stats.busiest_date_count, 2)

    def test_top_contributors_ordered_by_commit_count_descending(self):
        commits = [
            make_commit(sha=f"a{i}", date=_dt(1), author_name="Alice", author_email="a@x.com")
            for i in range(3)
        ] + [make_commit(sha="b1", date=_dt(1), author_name="Bob", author_email="b@x.com")]
        stats = compute_stats(commits)
        self.assertEqual(stats.top_contributors[0].name, "Alice")
        self.assertEqual(stats.top_contributors[0].commits, 3)
        self.assertEqual(stats.top_contributors[1].name, "Bob")

    def test_top_files_counts_distinct_commits_touching_each_file(self):
        commits = [
            make_commit(sha="1", date=_dt(1), files=("hot.py", "cold.py")),
            make_commit(sha="2", date=_dt(2), files=("hot.py",)),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.top_files[0], ("hot.py", 2))

    def test_after_hours_ratio(self):
        commits = [
            make_commit(sha="work", date=_dt(1, hour=10)),  # 10am: business hours
            make_commit(sha="night", date=_dt(1, hour=22)),  # 10pm: after hours
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.after_hours_ratio, 0.5)

    def test_weekend_ratio(self):
        # 2024-01-06 is a Saturday
        commits = [
            make_commit(sha="weekday", date=datetime(2024, 1, 4, 10, tzinfo=_TZ)),
            make_commit(sha="weekend", date=datetime(2024, 1, 6, 10, tzinfo=_TZ)),
        ]
        stats = compute_stats(commits)
        self.assertEqual(stats.weekend_ratio, 0.5)


if __name__ == "__main__":
    unittest.main()
