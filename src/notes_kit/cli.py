"""`notes-kit` command line. Run `uv run notes-kit --help`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .tasks import STATUSES, format_rows, scan, select
from .validate import Config, validate


def report(notes: dict, problems: list[str], quiet: bool = False) -> int:
    """Print errors, then warnings (unless quiet), then a summary line; return the exit code.

    Plain strings count as errors, so projects can append their own findings as text.
    """
    errors = [p for p in problems if getattr(p, "severity", "error") == "error"]
    warnings = [p for p in problems if getattr(p, "severity", "error") == "warning"]
    for p in errors:
        print(p)
    if not quiet:
        for p in warnings:
            print(f"warning: {p}")
    summary = f"{len(notes)} notes, {len(errors)} error(s)" if errors else f"ok: {len(notes)} notes"
    if warnings:
        summary += f", {len(warnings)} warning(s)" + (" (hidden by --quiet)" if quiet else "")
    print(summary)
    return 1 if errors else 0


def cmd_validate(args) -> int:
    return report(*validate(Config.load(Path(args.root).resolve())), quiet=args.quiet)


def cmd_tasks(args) -> int:
    found = scan(Path(args.root)).for_projects(args.project)
    problems = found.all_problems()
    if not args.check:
        chosen = select(found.tasks, statuses=args.status, by=args.by, backlog=args.backlog)
        if args.json:
            print(json.dumps([t.as_dict() for t in chosen], indent=2, ensure_ascii=False))
        else:
            for line in format_rows(chosen):
                print(line)
    for p in problems:
        print(p, file=sys.stderr if args.json else sys.stdout)
    count = f"{len(found.tasks)} tasks in {len(found.projects)} project(s)"
    summary = f"{count}, {len(problems)} problem(s)" if problems else f"ok: {count}"
    print(summary, file=sys.stderr if args.json else sys.stdout)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="notes-kit", description="Validate markdown notes with YAML frontmatter."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate", help="check notes against the project's [tool.notes-kit] config")
    v.add_argument(
        "--root", default=".", help="project folder holding pyproject.toml (default: current)"
    )
    v.add_argument("--quiet", action="store_true", help="print errors only, not warnings")
    v.set_defaults(func=cmd_validate)
    t = sub.add_parser(
        "tasks", help="list task notes across projects and check them and each TODO.md"
    )
    t.add_argument("root", nargs="?", default=".", help="folder to walk (default: current)")
    t.add_argument(
        "--status", action="append", choices=STATUSES, help="only this status (repeatable)"
    )
    t.add_argument("--by", help="only tasks whose next_by is this name")
    t.add_argument("--project", action="append", help="only this project folder name (repeatable)")
    t.add_argument("--backlog", action="store_true", help="include backlog tasks")
    t.add_argument("--json", action="store_true", help="print tasks as JSON; problems go to stderr")
    t.add_argument("--check", action="store_true", help="print problems only, not the task list")
    t.set_defaults(func=cmd_tasks)
    args = parser.parse_args(argv)
    use_utf8_output()
    return args.func(args)


def use_utf8_output() -> None:
    """Print UTF-8 whatever the console's code page: notes hold emoji and accents, and
    Windows' default cp1252 stdout raises UnicodeEncodeError on them."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
