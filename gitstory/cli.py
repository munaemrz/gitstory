"""`gitstory` command-line entry point."""

from __future__ import annotations

import argparse
import os
import sys

from gitstory.git_log import NotAGitRepoError, load_commits
from gitstory.report import render
from gitstory.stats import compute_stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gitstory",
        description="Turn a git repo's history into a fun, honest terminal report.",
    )
    parser.add_argument(
        "path", nargs="?", default=".", help="path to a git repo (default: current directory)"
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="disable ANSI colors (also auto-disabled when piped)",
    )
    args = parser.parse_args(argv)

    try:
        commits = load_commits(args.path)
    except NotAGitRepoError as exc:
        print(f"gitstory: {exc}", file=sys.stderr)
        return 1

    if not commits:
        print("gitstory: no commits found (empty repo, or everything is a merge commit)")
        return 0

    stats = compute_stats(commits)
    use_color = (not args.no_color) and sys.stdout.isatty()
    repo_name = _repo_name(args.path)

    print(render(stats, repo_name=repo_name, use_color=use_color))
    return 0


def _repo_name(path: str) -> str:
    return os.path.basename(os.path.abspath(path)) or path


if __name__ == "__main__":
    sys.exit(main())
