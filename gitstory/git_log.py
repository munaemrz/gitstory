"""Extract commits from a git repository as structured data.

Split deliberately into a pure parser (`parse_log`) and a thin
subprocess wrapper (`load_commits`) so the parsing logic — the part
worth getting right — is testable against canned text, with no real
git repo or subprocess call involved.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import datetime

# \x1f (unit separator) delimits fields within one commit's pretty line;
# \x01 (start-of-heading) marks the start of each commit's chunk. Neither
# character is realistically going to appear in a commit subject.
_FIELD_SEP = "\x1f"
_RECORD_START = "\x01"
_PRETTY_FORMAT = _RECORD_START + _FIELD_SEP.join(["%H", "%an", "%ae", "%aI", "%s"])


@dataclass(frozen=True)
class Commit:
    sha: str
    author_name: str
    author_email: str
    date: datetime  # timezone-aware, from the author's local %aI offset
    subject: str
    insertions: int
    deletions: int
    files: tuple[str, ...]

    @property
    def lines_changed(self) -> int:
        return self.insertions + self.deletions


class NotAGitRepoError(Exception):
    pass


def load_commits(repo_path: str = ".") -> list[Commit]:
    """Run `git log` against `repo_path` and parse its output. Raises
    NotAGitRepoError if `repo_path` isn't inside a git working tree."""
    try:
        result = subprocess.run(
            [
                "git",
                "-C",
                repo_path,
                "log",
                "--no-merges",
                "--numstat",
                f"--pretty=format:{_PRETTY_FORMAT}",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError as exc:
        raise NotAGitRepoError("git is not installed or not on PATH") from exc
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        if "does not have any commits yet" in stderr:
            # A real, valid repo — it's just empty. Not an error condition;
            # the caller (cli.main) already handles an empty commit list.
            return []
        if "not a git repository" in stderr:
            raise NotAGitRepoError(f"{repo_path!r} is not a git repository") from exc
        raise NotAGitRepoError(f"git log failed in {repo_path!r}: {stderr or exc}") from exc

    return parse_log(result.stdout)


def parse_log(raw: str) -> list[Commit]:
    """Parse `git log`'s output (produced with the format/flags
    `load_commits` uses) into a list of Commit, oldest first."""
    commits: list[Commit] = []

    for chunk in raw.split(_RECORD_START):
        chunk = chunk.strip("\n")
        if not chunk:
            continue

        lines = chunk.split("\n")
        header = lines[0].split(_FIELD_SEP)
        if len(header) != 5:
            continue  # malformed/truncated chunk — skip rather than crash
        sha, author_name, author_email, date_iso, subject = header

        insertions = 0
        deletions = 0
        files: list[str] = []
        for numstat_line in lines[1:]:
            if not numstat_line.strip():
                continue
            parts = numstat_line.split("\t")
            if len(parts) != 3:
                continue
            added, removed, filename = parts
            insertions += int(added) if added.isdigit() else 0
            deletions += int(removed) if removed.isdigit() else 0
            files.append(filename)

        commits.append(
            Commit(
                sha=sha,
                author_name=author_name,
                author_email=author_email,
                date=datetime.fromisoformat(date_iso),
                subject=subject,
                insertions=insertions,
                deletions=deletions,
                files=tuple(files),
            )
        )

    commits.reverse()  # git log is newest-first; report reads oldest-first
    return commits
