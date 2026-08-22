import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from gitstory.cli import main


class TestCli(unittest.TestCase):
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

    def test_exit_code_1_for_nonexistent_path(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main([str(self.repo / "does-not-exist")])
        self.assertEqual(code, 1)

    def test_empty_repo_exits_zero_with_a_message(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main([str(self.repo)])
        self.assertEqual(code, 0)
        self.assertIn("no commits found", buf.getvalue())

    def test_real_repo_prints_a_full_report(self):
        (self.repo / "a.txt").write_text("hi\n")
        self._git("add", "a.txt")
        self._git("commit", "-q", "-m", "first commit")

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main([str(self.repo), "--no-color"])
        self.assertEqual(code, 0)
        output = buf.getvalue()
        self.assertIn("gitstory —", output)
        self.assertIn("Hall of fame", output)

    def test_no_color_flag_suppresses_ansi_even_conceptually(self):
        (self.repo / "a.txt").write_text("hi\n")
        self._git("add", "a.txt")
        self._git("commit", "-q", "-m", "first commit")

        buf = io.StringIO()
        with redirect_stdout(buf):
            main([str(self.repo), "--no-color"])
        self.assertNotIn("\x1b[", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
