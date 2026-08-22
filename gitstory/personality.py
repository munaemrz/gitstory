"""Turn RepoStats into a couple of punchy, human sentences about the
repo's "personality" — deterministic and rule-based, not an LLM: each
rule below proposes a sentence plus a strength score if its condition
is met, and the two strongest, distinct observations win.
"""

from __future__ import annotations

from dataclasses import dataclass

from gitstory.stats import RepoStats


@dataclass(frozen=True)
class _Candidate:
    text: str
    strength: float  # roughly 0..1, how strongly this signal stands out


def describe(stats: RepoStats) -> str:
    candidates = [c for c in _all_candidates(stats) if c.strength > 0]
    candidates.sort(key=lambda c: c.strength, reverse=True)
    chosen = candidates[:2]
    if not chosen:
        chosen = [_Candidate("A steady, ordinary repo — no wild patterns jump out.", 0)]
    return " ".join(c.text for c in chosen)


def _all_candidates(s: RepoStats) -> list[_Candidate]:
    pct_after_hours = round(s.after_hours_ratio * 100)
    pct_weekend = round(s.weekend_ratio * 100)
    pct_active = round((s.active_days / s.span_days) * 100) if s.span_days else 0

    return [
        _Candidate(
            f"This repo comes alive after hours — {pct_after_hours}% of commits "
            "land outside the 9-to-5 window.",
            strength=_ramp(s.after_hours_ratio, low=0.35, high=0.75),
        ),
        _Candidate(
            "Strictly business hours — almost every commit happens on the clock.",
            strength=_ramp(1 - s.after_hours_ratio, low=0.85, high=0.98),
        ),
        _Candidate(
            f"Weekends aren't off-limits — {pct_weekend}% of commits happened on "
            "a Saturday or Sunday.",
            strength=_ramp(s.weekend_ratio, low=0.25, high=0.5),
        ),
        _Candidate(
            f"Remarkably consistent: something landed on {pct_active}% of days "
            "since this repo started.",
            strength=_ramp(pct_active / 100, low=0.55, high=0.9) if s.span_days >= 7 else 0,
        ),
        _Candidate(
            f"This repo runs in bursts — there's a {s.longest_gap_days}-day stretch "
            "of total silence somewhere in its history.",
            strength=_ramp(s.longest_gap_days / max(s.span_days, 1), low=0.3, high=0.7)
            if s.span_days >= 14
            else 0,
        ),
        _Candidate(
            f"A one-person show — every single commit is {s.top_contributors[0].name}'s.",
            strength=0.6 if s.total_authors == 1 and s.total_commits >= 5 else 0,
        ),
        _Candidate(
            f"A real team effort: {s.total_authors} different people have committed here.",
            strength=_ramp(s.total_authors / 10, low=0.4, high=0.8),
        ),
        _Candidate(
            f"Longest streak on record: {s.longest_streak_days} days in a row "
            "without missing a beat.",
            strength=_ramp(s.longest_streak_days / max(s.span_days, 1), low=0.3, high=0.6)
            if s.longest_streak_days >= 5
            else 0,
        ),
        _Candidate(
            "Brand new — this whole history spans under a week.",
            strength=0.5 if s.span_days <= 7 else 0,
        ),
        _Candidate(
            f"There's a real night owl in here: a commit landed at "
            f"{_format_time(s.latest_night_commit.date)} on "
            f"{s.latest_night_commit.date.strftime('%B')} "
            f"{s.latest_night_commit.date.day}.",
            strength=_ramp(_hour_lateness(s.latest_night_commit.date.hour), low=0.3, high=0.55),
        ),
    ]


def _ramp(value: float, *, low: float, high: float) -> float:
    """Map `value` linearly to 0..1 over [low, high], clamped — a smooth
    "how strongly does this signal stand out" score rather than a hard
    threshold cutoff."""
    if high <= low:
        return 0.0
    return max(0.0, min(1.0, (value - low) / (high - low)))


def _format_time(dt) -> str:
    """12-hour clock with no leading zero, portably (strftime's '-'
    no-pad flag is a GNU/macOS extension, not available on Windows)."""
    hour_12 = dt.hour % 12 or 12
    am_pm = "AM" if dt.hour < 12 else "PM"
    return f"{hour_12}:{dt.minute:02d} {am_pm}"


def _hour_lateness(hour: int) -> float:
    """0..1, how late/early the hour is — peaks at 2-4am."""
    raw_distance = abs(hour - 3) % 24
    circular_distance = min(raw_distance, 24 - raw_distance)
    return 1 - (circular_distance / 12)
