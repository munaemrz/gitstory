import subprocess
import tempfile
import unittest
from pathlib import Path

from gitstory.git_log import _FIELD_SEP, _RECORD_START, NotAGitRepoError, load_commits, parse_log


def _raw_chunk(sha, author, email, date_iso, subject, numstat_lines=()):
    header = _FIELD_SEP.join([sha, author, email, date_iso, subject])
    body = "".join(f"\n{line}" for line in numstat_lines)
    return f"{_RECORD_START}{header}{body}"


class TestParseLog(unittest.TestCase):
    def test_empty_input_returns_empty_list(self):
        self.assertEqual(parse_log(""), [])

    def test_single_commit_no_files(self):
        raw = _raw_chunk(
            "abc123", "Alice", "a@x.com", "2024-01-01T10:00:00-05:00", "initial commit"
        )
        commits = parse_log(raw)
        self.assertEqual(len(commits), 1)
        c = commits[0]
        self.assertEqual(c.sha, "abc123")
        self.assertEqual(c.author_name, "Alice")
        self.assertEqual(c.subject, "initial commit")
        self.assertEqual(c.insertions, 0)
        self.assertEqual(c.deletions, 0)
        self.assertEqual(c.files, ())

    def test_commit_with_numstat_sums_insertions_and_deletions(self):
        raw = _raw_chunk(
            "abc123",
            "Alice",
            "a@x.com",
            "2024-01-01T10:00:00-05:00",
            "add stuff",
            numstat_lines=["10\t2\tfoo.py", "5\t0\tbar.py"],
        )
        c = parse_log(raw)[0]
        self.assertEqual(c.insertions, 15)
        self.assertEqual(c.deletions, 2)
        self.assertEqual(c.files, ("foo.py", "bar.py"))

    def test_binary_file_numstat_counts_as_zero_lines_but_still_a_touched_file(self):
        raw = _raw_chunk(
            "abc123",
            "Alice",
            "a@x.com",
            "2024-01-01T10:00:00-05:00",
            "add image",
            numstat_lines=["-\t-\tlogo.png"],
        )
        c = parse_log(raw)[0]
        self.assertEqual(c.insertions, 0)
        self.assertEqual(c.deletions, 0)
        self.assertEqual(c.files, ("logo.png",))

    def test_multiple_commits_are_returned_oldest_first(self):
        # git log itself emits newest-first; parse_log reverses that.
        raw = _raw_chunk(
            "newer", "A", "a@x.com", "2024-01-02T10:00:00-05:00", "second"
        ) + _raw_chunk("older", "A", "a@x.com", "2024-01-01T10:00:00-05:00", "first")
        commits = parse_log(raw)
        self.assertEqual([c.sha for c in commits], ["older", "newer"])

    def test_malformed_chunk_is_skipped_not_crashed_on(self):
        raw = _RECORD_START + "not enough fields"
        self.assertEqual(parse_log(raw), [])


class TestLoadCommitsAgainstRealRepo(unittest.TestCase):
    """Exercises the real subprocess + git plumbing, not just the parser."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self._git("init", "-q")
        self._git("config", "user.name", "Test User")
        self._git("config", "user.email", "test@example.com")

    def tearDown(self):
        self._tmp.cleanup()

    def _git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)

    def test_repo_with_no_commits_returns_empty_list_not_an_error(self):
        self.assertEqual(load_commits(str(self.repo)), [])

    def test_not_a_git_repo_raises(self):
        with tempfile.TemporaryDirectory() as not_a_repo, self.assertRaises(NotAGitRepoError):
            load_commits(not_a_repo)

    def test_real_commits_round_trip(self):
        (self.repo / "a.txt").write_text("hello\n")
        self._git("add", "a.txt")
        self._git("commit", "-q", "-m", "first commit")

        (self.repo / "a.txt").write_text("hello\nworld\n")
        self._git("add", "a.txt")
        self._git("commit", "-q", "-m", "second commit")

        commits = load_commits(str(self.repo))
        self.assertEqual(len(commits), 2)
        self.assertEqual([c.subject for c in commits], ["first commit", "second commit"])
        self.assertEqual(commits[1].insertions, 1)
        self.assertEqual(commits[1].files, ("a.txt",))


if __name__ == "__main__":
    unittest.main()
