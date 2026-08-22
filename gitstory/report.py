"""Render a RepoStats + personality line as a terminal report.

One pure function, `render`, returns the full report as a string — the
CLI just prints it. Keeping rendering separate from printing means the
whole report is testable (substring checks on the returned text)
without capturing stdout.
"""

from __future__ import annotations

from datetime import date, timedelta

from gitstory.personality import describe
from gitstory.stats import RepoStats

_WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_HEATMAP_SHADES = [" ", "░", "▒", "▓", "█"]
_MAX_HEATMAP_WEEKS = 20

_RESET = "\x1b[0m"
_BOLD = "\x1b[1m"
_DIM = "\x1b[2m"
_CYAN = "\x1b[36m"
_YELLOW = "\x1b[33m"
_MAGENTA = "\x1b[35m"


def render(stats: RepoStats, *, repo_name: str, use_color: bool = True) -> str:
    c = _Colorizer(use_color)
    lines: list[str] = []

    lines.append(c.bold(f"gitstory — {repo_name}"))
    lines.append(
        f"{stats.total_commits:,} {_plural(stats.total_commits, 'commit')} by "
        f"{stats.total_authors} {_plural(stats.total_authors, 'author')}, "
        f"{stats.first_date.isoformat()} → {stats.last_date.isoformat()} "
        f"({stats.span_days:,} {_plural(stats.span_days, 'day')})"
    )
    lines.append("")

    lines.append(c.dim("Commit activity"))
    lines.extend(_render_heatmap(stats, c))
    lines.append("")

    lines.append(c.dim("By day of week"))
    lines.extend(_render_weekday_bars(stats, c))
    lines.append("")

    lines.append(c.dim("Hall of fame"))
    lines.extend(_render_hall_of_fame(stats, c))
    lines.append("")

    if stats.top_contributors:
        lines.append(c.dim("Top contributors"))
        lines.extend(_render_contributors(stats, c))
        lines.append("")

    if stats.top_files:
        lines.append(c.dim("Most-touched files"))
        lines.extend(_render_top_files(stats, c))
        lines.append("")

    lines.append(c.magenta(describe(stats)))

    return "\n".join(lines)


def _render_heatmap(stats: RepoStats, c: _Colorizer) -> list[str]:
    end = stats.last_date
    start = max(stats.first_date, end - timedelta(weeks=_MAX_HEATMAP_WEEKS - 1))
    # Align the grid to start on a Monday so columns are clean calendar weeks.
    grid_start = start - timedelta(days=start.weekday())

    counts = stats.commits_by_date
    visible_counts = [n for d, n in counts.items() if grid_start <= d <= end]
    max_count = max(visible_counts, default=0)

    weeks: list[list[date]] = []
    day = grid_start
    while day <= end:
        week = [day + timedelta(days=i) for i in range(7)]
        weeks.append(week)
        day += timedelta(days=7)

    rows = []
    for weekday_idx, weekday_name in enumerate(_WEEKDAY_NAMES):
        row_cells = []
        for week in weeks:
            d = week[weekday_idx]
            if d < stats.first_date or d > stats.last_date:
                row_cells.append(" ")
                continue
            n = counts.get(d, 0)
            row_cells.append(c.shade(_shade_for(n, max_count)))
        rows.append(f"  {weekday_name} {''.join(row_cells)}")

    caption = f"  {c.dim(f'{start.isoformat()} .. {end.isoformat()}, darker = more commits')}"
    return rows + [caption]


def _shade_for(count: int, max_count: int) -> str:
    if count == 0 or max_count == 0:
        return _HEATMAP_SHADES[0]
    ratio = count / max_count
    # buckets 1..4 (0 is reserved for "no commits")
    bucket = min(4, 1 + int(ratio * 3))
    return _HEATMAP_SHADES[bucket]


def _render_weekday_bars(stats: RepoStats, c: _Colorizer) -> list[str]:
    max_count = max(stats.commits_by_weekday.values(), default=0)
    lines = []
    for idx, name in enumerate(_WEEKDAY_NAMES):
        count = stats.commits_by_weekday.get(idx, 0)
        bar_len = round((count / max_count) * 30) if max_count else 0
        marker = " ← busiest" if idx == stats.most_active_weekday and count else ""
        lines.append(f"  {name} {c.cyan('█' * bar_len)} {count}{marker}")
    return lines


def _render_hall_of_fame(stats: RepoStats, c: _Colorizer) -> list[str]:
    big = stats.biggest_commit
    msg = stats.longest_message_commit
    night = stats.latest_night_commit
    return [
        f"  Biggest commit      {c.yellow(big.sha[:7])} "
        f"+{big.insertions}/-{big.deletions} on {big.date.date().isoformat()} "
        f'— "{_truncate(big.subject, 50)}"',
        f"  Longest message      {c.yellow(msg.sha[:7])} "
        f'({len(msg.subject)} chars) — "{_truncate(msg.subject, 50)}"',
        f"  Night owl commit     {c.yellow(night.sha[:7])} at "
        f"{night.date.strftime('%H:%M')} on {night.date.date().isoformat()}",
        f"  Busiest single day   {stats.busiest_date.isoformat()} "
        f"({stats.busiest_date_count} {_plural(stats.busiest_date_count, 'commit')})",
        f"  Longest streak       {stats.longest_streak_days} consecutive active "
        f"{_plural(stats.longest_streak_days, 'day')}",
        f"  Longest quiet spell  {stats.longest_gap_days} "
        f"{_plural(stats.longest_gap_days, 'day')} without a commit",
    ]


def _render_contributors(stats: RepoStats, c: _Colorizer) -> list[str]:
    max_count = stats.top_contributors[0].commits if stats.top_contributors else 0
    lines = []
    for person in stats.top_contributors:
        bar_len = round((person.commits / max_count) * 20) if max_count else 0
        lines.append(
            f"  {person.name:<20} {c.cyan('█' * bar_len)} {person.commits} "
            f"{_plural(person.commits, 'commit')} "
            f"({person.first_date.isoformat()} → {person.last_date.isoformat()})"
        )
    return lines


def _render_top_files(stats: RepoStats, c: _Colorizer) -> list[str]:
    max_count = stats.top_files[0][1] if stats.top_files else 0
    lines = []
    for filename, count in stats.top_files:
        bar_len = round((count / max_count) * 20) if max_count else 0
        lines.append(f"  {c.cyan('█' * bar_len)} {count:>4}  {filename}")
    return lines


def _truncate(text: str, max_len: int) -> str:
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def _plural(count: int, word: str) -> str:
    return word if count == 1 else f"{word}s"


class _Colorizer:
    def __init__(self, enabled: bool):
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"{code}{text}{_RESET}" if self.enabled else text

    def bold(self, text: str) -> str:
        return self._wrap(_BOLD, text)

    def dim(self, text: str) -> str:
        return self._wrap(_DIM, text)

    def cyan(self, text: str) -> str:
        return self._wrap(_CYAN, text)

    def yellow(self, text: str) -> str:
        return self._wrap(_YELLOW, text)

    def magenta(self, text: str) -> str:
        return self._wrap(_MAGENTA, text)

    def shade(self, char: str) -> str:
        return char  # shading is conveyed by the block character itself
