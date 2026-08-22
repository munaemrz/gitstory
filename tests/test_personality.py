import unittest
from datetime import datetime, timedelta, timezone

from gitstory.personality import describe
from gitstory.stats import compute_stats
from tests.helpers import make_commit

_TZ = timezone(timedelta(hours=-5))


class TestPersonality(unittest.TestCase):
    def test_always_returns_nonempty_text(self):
        commits = [make_commit(sha="1")]
        stats = compute_stats(commits)
        self.assertTrue(describe(stats))

    def test_all_night_commits_trigger_after_hours_signal(self):
        commits = [
            make_commit(sha=f"n{i}", date=datetime(2024, 1, i + 1, 23, tzinfo=_TZ))
            for i in range(10)
        ]
        stats = compute_stats(commits)
        self.assertIn("after hours", describe(stats))

    def test_solo_author_signal_names_the_author(self):
        # Deliberately *not* perfectly uniform (varied hours, gap days,
        # one after-hours commit) — a too-idealized fixture simultaneously
        # maxes out unrelated signals (business-hours strictness,
        # day-to-day consistency), which then out-rank the flat-strength
        # solo-author signal on tie-broken order, hiding the thing this
        # test is actually meant to check.
        hours = [10, 11, 14, 22, 15, 16]
        days = [1, 2, 3, 5, 7, 9]
        commits = [
            make_commit(
                sha=f"s{i}",
                date=datetime(2024, 1, days[i], hours[i], tzinfo=_TZ),
                author_name="Solo Dev",
            )
            for i in range(6)
        ]
        stats = compute_stats(commits)
        self.assertIn("Solo Dev", describe(stats))

    def test_multi_author_signal_mentions_author_count(self):
        hours = [10, 11, 14, 22, 15, 16, 9, 13]
        days = [1, 2, 3, 5, 7, 9, 10, 12]
        commits = [
            make_commit(
                sha=f"p{i}",
                date=datetime(2024, 1, days[i], hours[i], tzinfo=_TZ),
                author_name=f"Person{i}",
                author_email=f"p{i}@x.com",
            )
            for i in range(8)
        ]
        stats = compute_stats(commits)
        self.assertIn("8 different people", describe(stats))


if __name__ == "__main__":
    unittest.main()
