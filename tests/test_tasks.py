import json
from pathlib import Path

from notes_kit.cli import main
from notes_kit.tasks import scan, select


def task(status: str = "open", extra: str = "") -> str:
    return (
        f"---\ntype: task\nsummary: Do the thing\nstatus: {status}\nnext_by: claude\n"
        f"updated: 2026-11-28\n{extra}---\n\n# Thing\n"
    )


TODO = """\
# TODO

**Next:** [alpha](tasks/alpha.md).

## Open

- [ ] Alpha: [`tasks/alpha.md`](tasks/alpha.md)
- [ ] Beta, see its plan: [`tasks/beta/PLAN.md`](tasks/beta/PLAN.md)
- [ ] Small item with no notes

## Backlog

- Gamma: [`tasks/backlog/gamma.md`](tasks/backlog/gamma.md)
"""


def write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def project(root: Path, name: str = "proj", **overrides: str) -> None:
    files = {
        f"{name}/TODO.md": TODO,
        f"{name}/tasks/alpha.md": task(),
        f"{name}/tasks/beta/TODO.md": task("active"),
        f"{name}/tasks/beta/PLAN.md": "# Plan\n",
        f"{name}/tasks/backlog/gamma.md": task("backlog"),
        f"{name}/tasks/.gitkeep": "",
    }
    files.update({f"{name}/{k}": v for k, v in overrides.items()})
    write(root, files)


def test_clean(tmp_path):
    project(tmp_path)
    found = scan(tmp_path)
    assert found.all_problems() == []
    assert sorted(t.ref for t in found.tasks) == ["proj:alpha", "proj:beta", "proj:gamma"]


def test_skips_dot_and_node_modules(tmp_path):
    project(tmp_path)
    write(tmp_path, {".claude/starter/tasks/x.md": "x", "app/node_modules/m/tasks/y.md": "y"})
    assert list(scan(tmp_path).projects) == ["proj"]


def test_schema_problems(tmp_path):
    project(
        tmp_path,
        **{
            "tasks/alpha.md": "# no frontmatter\n",
            "tasks/beta/TODO.md": task("waiting").replace("summary: Do the thing\n", ""),
        },
    )
    problems = scan(tmp_path).all_problems()
    assert "proj/tasks/alpha.md: no frontmatter (task notes need type: task)" in problems
    assert any("tasks/beta/TODO.md: (top): 'summary' is a required property" in p for p in problems)
    # waiting needs waits_on or blocked_by
    assert "proj/tasks/beta/TODO.md: status waiting needs waits_on or blocked_by" in problems


def test_unknown_field_and_bad_date(tmp_path):
    project(
        tmp_path,
        **{"tasks/alpha.md": task(extra="owner: jeff\n").replace("2026-11-28", "2026-13-01")},
    )
    problems = scan(tmp_path).all_problems()
    assert any("'owner' was unexpected" in p for p in problems)
    assert any("updated: '2026-13-01' is not a 'date'" in p for p in problems)


def test_next_by_jeff_needs_a_question(tmp_path):
    for_jeff = task().replace("next_by: claude", "next_by: jeff")
    project(
        tmp_path,
        **{
            "tasks/alpha.md": for_jeff,
            "tasks/beta/TODO.md": task("active", extra="ask: Keep it short\n"),
            "tasks/backlog/gamma.md": task("backlog").replace("next_by: claude", "next_by: jeff"),
        },
    )
    problems = scan(tmp_path).all_problems()
    assert "proj/tasks/alpha.md: next_by jeff needs an ask: the one question for Jeff" in problems
    # an ask is a question
    assert any("tasks/beta/TODO.md: ask: 'Keep it short' does not match" in p for p in problems)
    # backlog notes wait on no one yet
    assert not any("gamma" in p for p in problems)


def test_next_by_jeff_with_an_ask_is_clean(tmp_path):
    for_jeff = task(extra="ask: Ship it this week?\n").replace("next_by: claude", "next_by: jeff")
    project(tmp_path, **{"tasks/alpha.md": for_jeff})
    found = scan(tmp_path)
    assert found.all_problems() == []
    assert next(t for t in found.tasks if t.name == "alpha").meta["ask"] == "Ship it this week?"


def test_backlog_status_matches_folder(tmp_path):
    project(
        tmp_path,
        **{"tasks/alpha.md": task("backlog"), "tasks/backlog/gamma.md": task("open")},
    )
    problems = scan(tmp_path).all_problems()
    assert "proj/tasks/alpha.md: has status backlog but is not in tasks/backlog/" in problems
    assert "proj/tasks/backlog/gamma.md: is in tasks/backlog/ but has status open" in problems


def test_blocked_by_refs(tmp_path):
    project(
        tmp_path, "one", **{"tasks/alpha.md": task("waiting", "blocked_by: [beta, two:alpha]\n")}
    )
    project(
        tmp_path,
        "two",
        **{"tasks/beta/TODO.md": task("waiting", "blocked_by: [one:nope, elsewhere:x]\n")},
    )
    problems = scan(tmp_path).all_problems()
    # same-project and cross-project refs resolve; refs into unscanned projects are not checked
    assert problems == ["two/tasks/beta/TODO.md: blocked_by one:nope: no such task"]


def test_todo_must_link_each_task_in_its_section(tmp_path):
    project(tmp_path, **{"tasks/delta.md": task()})
    write(
        tmp_path,
        {
            "proj/TODO.md": TODO.replace("- Gamma", "- [ ] Gamma moved").replace(
                "## Backlog", "## Later"
            )
        },
    )
    problems = scan(tmp_path).all_problems()
    assert "proj/TODO.md: no line outside ## Backlog links proj/tasks/delta.md" in problems
    assert "proj/TODO.md: no line under ## Backlog links proj/tasks/backlog/gamma.md" in problems


def test_open_and_backlog_tasks_may_share_a_name(tmp_path):
    todo = TODO.replace("- [ ] Small", "- [ ] Gamma now: [g](tasks/gamma.md)\n- [ ] Small")
    project(tmp_path, **{"tasks/gamma.md": task(), "TODO.md": todo})
    assert scan(tmp_path).all_problems() == []


def test_todo_wrong_section_and_broken_link(tmp_path):
    project(tmp_path)
    broken = TODO.replace(
        "## Backlog",
        "- [ ] Gone: [x](tasks/gone.md)\n- [ ] [g](tasks/backlog/gamma.md)\n\n## Backlog",
    )
    write(tmp_path, {"proj/TODO.md": broken})
    problems = scan(tmp_path).all_problems()
    assert "proj/TODO.md: links proj/tasks/gone.md, which does not exist" in problems
    assert "proj/TODO.md: ## Open links proj/tasks/backlog/gamma.md, a backlog task" in problems


def test_folder_without_todo_and_missing_todo_md(tmp_path):
    project(tmp_path, **{"tasks/loose/PLAN.md": "# plan\n"})
    (tmp_path / "proj/TODO.md").unlink()
    problems = scan(tmp_path).all_problems()
    assert "proj/tasks/loose: task folder has no TODO.md" in problems
    assert "proj/TODO.md: missing; the project has task notes" in problems


def test_select_filters(tmp_path):
    project(tmp_path)
    tasks = scan(tmp_path).tasks
    assert [t.name for t in select(tasks, statuses=None, by=None, backlog=False)] == [
        "alpha",
        "beta",
    ]
    assert [t.name for t in select(tasks, statuses=["backlog"], by=None, backlog=False)] == [
        "gamma"
    ]
    assert [t.name for t in select(tasks, statuses=["active"], by="claude", backlog=False)] == [
        "beta"
    ]
    assert select(tasks, statuses=None, by="jeff", backlog=True) == []


def test_cli_list_json_and_project_filter(tmp_path, capsys):
    project(tmp_path, "one")
    project(tmp_path, "two", **{"tasks/alpha.md": "# broken\n"})
    assert main(["tasks", str(tmp_path), "--project", "one", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [(t["project"], t["name"], t["status"]) for t in out] == [
        ("one", "alpha", "open"),
        ("one", "beta", "active"),
    ]
    assert main(["tasks", str(tmp_path), "--check"]) == 1
    assert "two/tasks/alpha.md: no frontmatter" in capsys.readouterr().out


def test_any_section_but_backlog_counts_as_open(tmp_path):
    project(tmp_path)
    write(tmp_path, {"proj/TODO.md": TODO.replace("## Open", "## P1: make it good")})
    assert scan(tmp_path).all_problems() == []
