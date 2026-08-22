"""Turn a flat list of Commits into the aggregate numbers the report
and the personality summary are built from. One function, one pure
data class — no I/O, fully testable against hand-built commit lists.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from gitstory.git_log import Commit


@dataclass(frozen=True)
class ContributorStats:
    name: str
    email: str
    commits: int
    first_date: date
    last_date: date


@dataclass(frozen=True)
class RepoStats:
    total_commits: int
    total_authors: int
    first_date: date
    last_date: date
    span_days: int

    commits_by_date: dict[date, int]
    commits_by_weekday: dict[int, int]  # 0=Monday .. 6=Sunday
    commits_by_hour: dict[int, int]  # 0..23, local to each commit's own offset

    active_days: int
    longest_streak_days: int
    longest_gap_days: int
    busiest_date: date
    busiest_date_count: int

    biggest_commit: Commit
    longest_message_commit: Commit
    latest_night_commit: Commit
    most_active_weekday: int
    most_active_hour: int

    top_files: list[tuple[str, int]] = field(default_factory=list)
    top_contributors: list[ContributorStats] = field(default_factory=list)

    after_hours_ratio: float = 0.0  # fraction of commits outside 09:00-18:00 local
    weekend_ratio: float = 0.0  # fraction of commits on Sat/Sun


def compute_stats(commits: list[Commit], *, top_n: int = 5) -> RepoStats:
    if not commits:
        raise ValueError("cannot compute stats for an empty commit list")

    by_date: Counter[date] = Counter()
    by_weekday: Counter[int] = Counter()
    by_hour: Counter[int] = Counter()
    by_file: Counter[str] = Counter()
    by_author: dict[str, list[Commit]] = defaultdict(list)

    for commit in commits:
        d = commit.date.date()
        by_date[d] += 1
        by_weekday[commit.date.weekday()] += 1
        by_hour[commit.date.hour] += 1
        for f in commit.files:
            by_file[f] += 1
        by_author[commit.author_email].append(commit)

    first_date = commits[0].date.date()
    last_date = commits[-1].date.date()
    span_days = (last_date - first_date).days + 1

    active_days = len(by_date)
    longest_streak = _longest_streak(sorted(by_date))
    longest_gap = _longest_gap(first_date, last_date, active_days=set(by_date))

    busiest_date, busiest_count = max(by_date.items(), key=lambda kv: (kv[1], kv[0]))

    biggest_commit = max(commits, key=lambda c: (c.lines_changed, c.date))
    longest_message_commit = max(commits, key=lambda c: (len(c.subject), c.date))
    latest_night_commit = max(commits, key=lambda c: (_night_score(c.date.hour), c.date))

    most_active_weekday = by_weekday.most_common(1)[0][0]
    most_active_hour = by_hour.most_common(1)[0][0]

    top_contributors = [
        ContributorStats(
            name=author_commits[-1].author_name,
            email=email,
            commits=len(author_commits),
            first_date=min(c.date.date() for c in author_commits),
            last_date=max(c.date.date() for c in author_commits),
        )
        for email, author_commits in by_author.items()
    ]
    top_contributors.sort(key=lambda c: c.commits, reverse=True)

    after_hours = sum(1 for c in commits if not (9 <= c.date.hour < 18))
    weekend = sum(1 for c in commits if c.date.weekday() >= 5)

    return RepoStats(
        total_commits=len(commits),
        total_authors=len(by_author),
        first_date=first_date,
        last_date=last_date,
        span_days=span_days,
        commits_by_date=dict(by_date),
        commits_by_weekday=dict(by_weekday),
        commits_by_hour=dict(by_hour),
        active_days=active_days,
        longest_streak_days=longest_streak,
        longest_gap_days=longest_gap,
        busiest_date=busiest_date,
        busiest_date_count=busiest_count,
        biggest_commit=biggest_commit,
        longest_message_commit=longest_message_commit,
        latest_night_commit=latest_night_commit,
        most_active_weekday=most_active_weekday,
        most_active_hour=most_active_hour,
        top_files=by_file.most_common(top_n),
        top_contributors=top_contributors[:top_n],
        after_hours_ratio=after_hours / len(commits),
        weekend_ratio=weekend / len(commits),
    )


def _night_score(hour: int) -> int:
    """Higher = more "the middle of the night" — peaks at 3am, lowest at
    3pm, using circular (wraparound) distance on the 24-hour clock."""
    raw_distance = abs(hour - 3) % 24
    circular_distance = min(raw_distance, 24 - raw_distance)
    return 12 - circular_distance


def _longest_streak(active_days_sorted: list[date]) -> int:
    """Longest run of calendar-consecutive days in a sorted list of days
    that each had at least one commit."""
    longest = current = 0
    prev: date | None = None
    for d in active_days_sorted:
        current = current + 1 if prev is not None and (d - prev).days == 1 else 1
        longest = max(longest, current)
        prev = d
    return longest


def _longest_gap(start: date, end: date, *, active_days: set[date]) -> int:
    """Longest run of calendar-consecutive days with *no* commit,
    anywhere within [start, end]."""
    longest = current = 0
    day = start
    while day <= end:
        current = current + 1 if day not in active_days else 0
        longest = max(longest, current)
        day += timedelta(days=1)
    return longest
