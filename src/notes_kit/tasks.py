"""Task notes across projects: find them, check them, list them.

A project is any folder holding a `tasks/` folder. Its task notes are `tasks/<name>.md`,
`tasks/<name>/TODO.md` (a task folder), and the same two shapes under `tasks/backlog/`.
The project's name is its folder's name; the task's name is the note's stem or the folder's.

Checks, per project:
- each note's frontmatter matches the bundled `task.schema.yaml`
- `status: backlog` exactly when the note is under `tasks/backlog/`
- `blocked_by` names an existing task (refs into projects outside the walk are not checked)
- `TODO.md` links every backlog task under `## Backlog` and every other task under another `##`
  section (`## Open`, or priority sections like `## P1`),
  and each link into a `tasks/` folder points at a file that exists
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from .validate import Problem, split_frontmatter

STATUSES = ("open", "active", "waiting", "backlog")
SKIP_DIRS = {"node_modules", "__pycache__", "dist", "build"}  # plus every dot folder
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
BACKLOG = "Backlog"  # the TODO.md section for backlog tasks; every other ## section is open work
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


@dataclass(frozen=True)
class Task:
    project: str  # the project folder's name
    name: str  # note stem, or the task folder's name
    path: Path
    rel: str  # path from the walked root, forward slashes
    in_backlog: bool  # under tasks/backlog/
    meta: dict

    @property
    def status(self) -> str:
        return self.meta.get("status", "")

    @property
    def ref(self) -> str:
        return f"{self.project}:{self.name}"

    def as_dict(self) -> dict:
        return {"project": self.project, "name": self.name, "path": self.rel, **self.meta}


@dataclass
class Scan:
    root: Path
    projects: dict[str, Path]  # project name -> folder
    tasks: list[Task]
    problems: dict[str, list[Problem]]  # project name -> problems

    def for_projects(self, names: list[str] | None) -> Scan:
        """The same scan narrowed to the named projects (None keeps all)."""
        if names is None:
            return self
        unknown = sorted(set(names) - set(self.projects))
        if unknown:
            raise SystemExit(f"unknown project(s) {unknown}; found: {', '.join(self.projects)}")
        keep = set(names)
        return Scan(
            self.root,
            {n: p for n, p in self.projects.items() if n in keep},
            [t for t in self.tasks if t.project in keep],
            {n: ps for n, ps in self.problems.items() if n in keep},
        )

    def all_problems(self) -> list[Problem]:
        return [p for ps in self.problems.values() for p in ps]


@cache
def schema_validator() -> Draft202012Validator:
    text = (Path(__file__).parent / "task.schema.yaml").read_text(encoding="utf-8")
    return Draft202012Validator(yaml.safe_load(text), format_checker=FormatChecker())


def find_projects(root: Path) -> list[Path]:
    """Every folder under root (root included) that holds a `tasks/` folder."""
    found: list[Path] = []

    def walk(folder: Path) -> None:
        if (folder / "tasks").is_dir():
            found.append(folder)
        for child in sorted(folder.iterdir()):
            if (
                child.is_dir()
                and child.name != "tasks"
                and not child.name.startswith(".")
                and child.name not in SKIP_DIRS
            ):
                walk(child)

    walk(root)
    return found


def task_paths(project: Path) -> tuple[list[tuple[str, Path, bool]], list[str]]:
    """((name, note path, in backlog) for each task, folders that lack a TODO.md)."""
    tasks_dir = project / "tasks"
    found: list[tuple[str, Path, bool]] = []
    missing: list[str] = []
    for base, in_backlog in ((tasks_dir, False), (tasks_dir / "backlog", True)):
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            if entry.is_file() and entry.suffix == ".md":
                found.append((entry.stem, entry, in_backlog))
            elif entry.is_dir() and not (base == tasks_dir and entry.name == "backlog"):
                todo = entry / "TODO.md"
                if todo.is_file():
                    found.append((entry.name, todo, in_backlog))
                else:
                    missing.append(entry.relative_to(project).as_posix())
    return found, missing


def read_task(
    *, project: str, name: str, path: Path, root: Path, in_backlog: bool
) -> tuple[Task, list[Problem]]:
    rel = path.relative_to(root).as_posix()
    try:
        meta, _ = split_frontmatter(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return Task(project, name, path, rel, in_backlog, {}), [
            Problem(f"{rel}: frontmatter is not valid YAML: {e}", "yaml")
        ]
    if meta is None:
        return Task(project, name, path, rel, in_backlog, {}), [
            Problem(f"{rel}: no frontmatter (task notes need type: task)", "frontmatter")
        ]
    problems = [
        Problem(f"{rel}: {'/'.join(map(str, e.absolute_path)) or '(top)'}: {e.message}", "schema")
        for e in sorted(schema_validator().iter_errors(meta), key=lambda e: list(e.absolute_path))
    ]
    task = Task(project, name, path, rel, in_backlog, meta)
    if in_backlog and task.status not in ("", "backlog"):
        problems.append(
            Problem(f"{rel}: is in tasks/backlog/ but has status {task.status}", "schema")
        )
    if task.status == "waiting" and not (meta.get("waits_on") or meta.get("blocked_by")):
        problems.append(Problem(f"{rel}: status waiting needs waits_on or blocked_by", "schema"))
    if not in_backlog and meta.get("next_by") == "jeff" and not meta.get("ask"):
        problems.append(
            Problem(f"{rel}: next_by jeff needs an ask: the one question for Jeff", "schema")
        )
    if not in_backlog and task.status == "backlog":
        problems.append(
            Problem(f"{rel}: has status backlog but is not in tasks/backlog/", "schema")
        )
    return task, problems


def resolve_ref(ref: str, *, project: str) -> str:
    """`name` -> `project:name`; `other:name` stays as written."""
    return ref if ":" in ref else f"{project}:{ref}"


def check_blocked_by(tasks: list[Task], projects: dict[str, Path]) -> list[tuple[str, Problem]]:
    known = {t.ref for t in tasks}
    found: list[tuple[str, Problem]] = []
    for t in tasks:
        for ref in t.meta.get("blocked_by", []) or []:
            if not isinstance(ref, str):
                continue  # the schema reports it
            full = resolve_ref(ref, project=t.project)
            if full.split(":", 1)[0] in projects and full not in known:
                found.append(
                    (t.project, Problem(f"{t.rel}: blocked_by {ref}: no such task", "refs"))
                )
    return found


def todo_links(todo: Path) -> list[tuple[str, Path]]:
    """(section heading, resolved target) for each link under a `##` heading of a TODO.md."""
    links: list[tuple[str, Path]] = []
    section = ""
    for line in todo.read_text(encoding="utf-8").splitlines():
        m = SECTION_RE.match(line)
        if m:
            section = m.group(1)
            continue
        if not section:
            continue
        for target in LINK_RE.findall(line):
            if "://" in target or target.startswith("#"):
                continue
            path = target.split("#", 1)[0]
            links.append((section, (todo.parent / path).resolve()))
    return links


def task_of(target: Path, projects: dict[str, Path]) -> tuple[str, str, bool] | None:
    """(project, task name, in backlog) when target lies inside a project's tasks/ folder."""
    for name, folder in projects.items():
        try:
            parts = target.relative_to((folder / "tasks").resolve()).parts
        except ValueError:
            continue
        in_backlog = len(parts) > 1 and parts[0] == "backlog"
        if in_backlog:
            parts = parts[1:]
        if not parts:
            return None
        return name, Path(parts[0]).stem if len(parts) == 1 else parts[0], in_backlog
    return None


def check_todo(
    *, project: str, folder: Path, tasks: list[Task], projects: dict[str, Path], root: Path
) -> list[Problem]:
    todo = folder / "TODO.md"
    rel = todo.relative_to(root).as_posix()
    mine = [t for t in tasks if t.project == project]
    if not todo.is_file():
        return [Problem(f"{rel}: missing; the project has task notes", "refs")] if mine else []
    problems: list[Problem] = []
    # (project, task, in backlog) -> sections linking it; an open task and a backlog task may
    # share a name, so the folder is part of the key.
    linked: dict[tuple[str, str, bool], set[str]] = {}
    for section, target in todo_links(todo):
        hit = task_of(target, projects)
        if hit is None:
            continue
        if not target.exists():
            shown = target.relative_to(root).as_posix() if target.is_relative_to(root) else target
            problems.append(Problem(f"{rel}: links {shown}, which does not exist", "refs"))
            continue
        linked.setdefault(hit, set()).add(section)
    for t in mine:
        sections = linked.get((t.project, t.name, t.in_backlog), set())
        open_sections = sorted(sections - {BACKLOG})
        if t.in_backlog:
            if BACKLOG not in sections:
                problems.append(Problem(f"{rel}: no line under ## {BACKLOG} links {t.rel}", "refs"))
            for s in open_sections:
                problems.append(Problem(f"{rel}: ## {s} links {t.rel}, a backlog task", "refs"))
        else:
            if not open_sections:
                problems.append(
                    Problem(f"{rel}: no line outside ## {BACKLOG} links {t.rel}", "refs")
                )
            if BACKLOG in sections:
                problems.append(Problem(f"{rel}: ## {BACKLOG} links {t.rel}, an open task", "refs"))
    return problems


def scan(root: Path) -> Scan:
    """Find and check every task note under root."""
    root = root.resolve()
    projects: dict[str, Path] = {}
    problems: dict[str, list[Problem]] = {}
    for folder in find_projects(root):
        name = folder.name
        if name in projects:
            other = projects[name].relative_to(root).as_posix() or "."
            problems.setdefault(name, []).append(
                Problem(
                    f"{folder.relative_to(root).as_posix()}: project name {name} is also used by {other}",
                    "duplicate",
                )
            )
            continue
        projects[name] = folder
        problems[name] = []
    tasks: list[Task] = []
    for name, folder in projects.items():
        found, missing = task_paths(folder)
        for m in missing:
            shown = (folder / m).relative_to(root).as_posix()
            problems[name].append(Problem(f"{shown}: task folder has no TODO.md", "frontmatter"))
        for tname, path, in_backlog in found:
            task, ps = read_task(
                project=name, name=tname, path=path, root=root, in_backlog=in_backlog
            )
            tasks.append(task)
            problems[name] += ps
    for project, p in check_blocked_by(tasks, projects):
        problems[project].append(p)
    for name, folder in projects.items():
        problems[name] += check_todo(
            project=name, folder=folder, tasks=tasks, projects=projects, root=root
        )
    return Scan(root, projects, tasks, problems)


def select(
    tasks: list[Task], *, statuses: list[str] | None, by: str | None, backlog: bool
) -> list[Task]:
    """Tasks matching the filters. Backlog tasks only show with backlog=True or status backlog."""
    show_backlog = backlog or (statuses is not None and "backlog" in statuses)
    return [
        t
        for t in tasks
        if (show_backlog or not t.in_backlog)
        and (statuses is None or t.status in statuses)
        and (by is None or t.meta.get("next_by") == by)
    ]


def format_rows(tasks: list[Task]) -> list[str]:
    """One aligned line per task: project, status, next_by, name, summary, then what it waits on."""
    rows = [
        (
            t.project,
            t.status or "?",
            t.meta.get("next_by", "?"),
            t.name,
            t.meta.get("summary", ""),
            t,
        )
        for t in tasks
    ]
    widths = [max((len(str(r[i])) for r in rows), default=0) for i in range(4)]
    lines = []
    for *cols, summary, t in rows:
        line = (
            "  ".join(str(c).ljust(w) for c, w in zip(cols, widths, strict=True)) + f"  {summary}"
        )
        waits = [*(t.meta.get("waits_on") or []), *(t.meta.get("blocked_by") or [])]
        if waits:
            line += f"  (waits on: {', '.join(map(str, waits))})"
        lines.append(line.rstrip())
    return lines
