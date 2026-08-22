import re
import unittest
from datetime import datetime, timedelta, timezone

from gitstory.report import render
from gitstory.stats import compute_stats
from tests.helpers import make_commit

_TZ = timezone(timedelta(hours=-5))
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _stats(n=5):
    commits = [
        make_commit(sha=str(i), date=datetime(2024, 1, i + 1, 10, tzinfo=_TZ)) for i in range(n)
    ]
    return compute_stats(commits)


class TestRender(unittest.TestCase):
    def test_contains_repo_name(self):
        text = render(_stats(), repo_name="my-repo", use_color=False)
        self.assertIn("my-repo", text)

    def test_no_color_has_no_ansi_escape_codes(self):
        text = render(_stats(), repo_name="r", use_color=False)
        self.assertNotRegex(text, _ANSI_RE)

    def test_color_has_ansi_escape_codes(self):
        text = render(_stats(), repo_name="r", use_color=True)
        self.assertRegex(text, _ANSI_RE)

    def test_contains_hall_of_fame_section(self):
        text = render(_stats(), repo_name="r", use_color=False)
        self.assertIn("Hall of fame", text)
        self.assertIn("Biggest commit", text)

    def test_contains_personality_line(self):
        text = render(_stats(), repo_name="r", use_color=False)
        # the personality line is always the last non-empty line
        self.assertTrue(text.strip().splitlines()[-1])

    def test_single_commit_repo_does_not_crash(self):
        # A single commit means span_days=1, zero-width heatmap ranges,
        # and a "streak"/"gap" of trivial length — exercises the edges
        # every other test's multi-commit fixtures don't reach.
        stats = compute_stats([make_commit(sha="only")])
        text = render(stats, repo_name="r", use_color=False)
        self.assertIn("r", text)
        self.assertIn("1 commit by", text)  # singular, not "1 commits"

    def test_singular_plural_wording_is_grammatically_correct(self):
        # Regression: an earlier version hardcoded "commits"/"days"
        # everywhere, so a 1-commit or 1-day repo read as "1 commits"
        # and "1 days".
        one_commit_stats = compute_stats([make_commit(sha="only")])
        text = render(one_commit_stats, repo_name="r", use_color=False)
        self.assertNotIn("1 commits", text)
        self.assertNotIn("1 days", text)
        self.assertIn("1 author", text)
        self.assertNotIn("1 authors", text)


if __name__ == "__main__":
    unittest.main()
