# gitstory

Point it at any git repo and it turns the commit history into a fun,
honest terminal report: a GitHub-style activity heatmap, busiest
days/hours, a "hall of fame" (biggest commit, longest message, latest
night-owl commit, most-touched files), top contributors, and an
auto-generated one-line "personality" summary of the repo.

Zero dependencies — pure Python standard library, shells out to `git
log` under the hood. No `pip install` required to try it.

## Quick start

```bash
python -m gitstory.cli /path/to/some/repo        # or omit the path for cwd
```

Or install it properly for a `gitstory` command on your PATH:

```bash
pip install -e .
gitstory /path/to/some/repo
```

## Example output

```
$ gitstory ~/projects/IronRail --no-color
gitstory — IronRail
16 commits by 1 author, 2026-08-22 → 2026-08-23 (2 days)

Commit activity
  Mon
  Tue
  Wed
  Thu
  Fri
  Sat ▒
  Sun █
  2026-08-22 .. 2026-08-23, darker = more commits

By day of week
  Mon  0
  Tue  0
  Wed  0
  Thu  0
  Fri  0
  Sat ██████████ 4
  Sun ██████████████████████████████ 12 ← busiest

Hall of fame
  Biggest commit      5d96913 +1224/-0 on 2026-08-22 — "chore: set up Python 3.12 venv..."
  Longest message      eaad094 (89 chars) — "fix(ci): docs/evaluation.md failed ruff format..."
  Night owl commit     eaad094 at 01:03 on 2026-08-23
  Busiest single day   2026-08-23 (12 commits)
  Longest streak       2 consecutive active days
  Longest quiet spell  0 days without a commit

Top contributors
  munaemrz             ████████████████████ 16 commits (2026-08-22 → 2026-08-23)

Most-touched files
  ████████████████████    4  README.md
  ███████████████    3  app/core/exceptions.py
  ...

This repo comes alive after hours — 100% of commits land outside the
9-to-5 window. Weekends aren't off-limits — 100% of commits happened on
a Saturday or Sunday.
```

(Colors are on by default in a real terminal — `--no-color` here is just
for a readable code block.)

## How the heatmap/report work

- Each cell in the activity heatmap is one calendar day, shaded by how
  many commits landed that day relative to the busiest day shown
  (`░▒▓█`, blank = zero) — the last 20 weeks, or the whole repo history
  if it's younger than that.
- The "hall of fame" picks real, specific commits — not just aggregate
  stats — so you can go look at exactly what happened.
- The personality line is **rule-based, not an LLM call**: a handful of
  signals (after-hours ratio, weekend ratio, day-to-day consistency,
  burstiness, team size, streaks) each score themselves against the
  actual numbers, and the strongest two win. Deterministic, instant, and
  it'll never make something up.

## Running the tests

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m unittest discover tests -v
```

36 tests, no network access or fixtures beyond real temporary git repos
created on the fly (`tests/test_git_log.py`, `tests/test_cli.py`) and
synthetic in-memory commit lists for everything else.

## Design notes

- **Parsing is separated from subprocess execution** (`git_log.py`'s
  `parse_log` vs. `load_commits`) specifically so the parsing logic —
  the part with actual edge cases (binary files, malformed lines,
  commit ordering) — is unit-testable against canned text, with no real
  git repo needed for most of the coverage.
- **An empty repo is not an error.** `git log` on a repo with zero
  commits fails with "does not have any commits yet," which is easy to
  mistake for "not a git repository" if you only pattern-match on the
  subprocess exit code — `load_commits` checks the actual stderr text to
  tell the two apart.
- **Rendering returns a string, not print()-as-you-go.** `report.render`
  is a pure function; the CLI just prints its return value. That makes
  the entire report — colors and all — testable with plain substring
  assertions.

## License

[MIT](LICENSE)
