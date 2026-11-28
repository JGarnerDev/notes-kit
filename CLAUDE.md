---
type: doc
purpose: Working rules for Claude in this repo. Start at README.md for what the project is.
audience: [claude]
updated: 2026-11-18
see_also: [README.md, TODO.md]
---

# notes-kit

Shared validator for markdown notes with YAML frontmatter: JSON Schemas, ids, references and wikilinks, configured per project.

## Layout

| Path | Contents |
| --- | --- |
| `src/notes_kit/validate.py` | `Config` (read from a project's `[tool.notes-kit]`), loading notes, the checks |
| `src/notes_kit/cli.py` | `notes-kit validate` and `notes-kit tasks`, and `report()` for projects' own commands |
| `src/notes_kit/tasks.py`, `task.schema.yaml` | task notes across projects: the bundled schema, the checks, the listing |
| `tests/` | pytest, each test builds a small vault in a temp folder |
| `tasks/<name>/` | one folder per piece of work: `TODO.md` checklist and `PLAN.md` |

## Rules

- **Users:** Cooking and Battletech notes depend on this folder by path (`../notes-kit`, editable). The dnd engine will install it from GitHub pinned to a tag, because it has collaborators. After a change, run `uv run python -m pytest` here and `uv run cook validate` / `uv run bt validate` in those projects.
- **Generic only.** A check belongs here when it is driven by config and would make sense in any notes project. A project's own rules (Cooking's nested ingredient refs, Battletech's career folders) stay in that project and run on the `notes` that `validate()` returns.
- Problems are plain strings, `<path>: <what is wrong>`, one per line. Keep that shape: projects print them as is.
- **Keep `TODO.md` current:** remove items once done (git and `CHANGELOG.md` keep the record), add new ones, keep the **Next:** line true. Bigger work gets `tasks/<name>/`.
- **Backlog:** "put it in the backlog" moves an item's notes to `tasks/backlog/<name>.md` (a task folder to `tasks/backlog/<name>/`) and leaves only its name and link under `## Backlog` at the bottom of `TODO.md`. Don't read `tasks/backlog/` or suggest its items unless Jeff asks; pulling one back reverses the move.
- **Versioning:** a change that breaks a config key, the API or the problem format bumps MAJOR, a new check or option bumps MINOR, a fix bumps PATCH. A bump edits `VERSION`, `pyproject.toml` and prepends a dated `CHANGELOG.md` entry, committed together. Tag releases `vX.Y.Z` (the engine pins to tags).
- Commit only when Jeff says so, straight to the default branch.
