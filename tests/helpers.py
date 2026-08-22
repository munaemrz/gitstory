"""Shared test helpers: build synthetic Commit objects without needing a
real git repository."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from gitstory.git_log import Commit

_TZ = timezone(timedelta(hours=-5))


def make_commit(
    sha: str = "abc1234",
    author_name: str = "Alice",
    author_email: str = "alice@example.com",
    date: datetime | None = None,
    subject: str = "a commit",
    insertions: int = 1,
    deletions: int = 0,
    files: tuple[str, ...] = ("file.py",),
) -> Commit:
    return Commit(
        sha=sha,
        author_name=author_name,
        author_email=author_email,
        date=date or datetime(2024, 1, 1, 12, 0, tzinfo=_TZ),
        subject=subject,
        insertions=insertions,
        deletions=deletions,
        files=files,
    )
