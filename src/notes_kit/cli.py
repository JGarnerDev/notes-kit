"""`notes-kit` command line. Run `uv run notes-kit --help`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .validate import Config, validate


def report(notes: dict, problems: list[str]) -> int:
    """Print problems and a summary line; return the exit code. Projects reuse this."""
    for p in problems:
        print(p)
    print(f"{len(notes)} notes, {len(problems)} problem(s)" if problems else f"ok: {len(notes)} notes")
    return 1 if problems else 0


def cmd_validate(args) -> int:
    return report(*validate(Config.load(Path(args.root).resolve())))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="notes-kit", description="Validate markdown notes with YAML frontmatter.")
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate", help="check notes against the project's [tool.notes-kit] config")
    v.add_argument("--root", default=".", help="project folder holding pyproject.toml (default: current)")
    v.set_defaults(func=cmd_validate)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
