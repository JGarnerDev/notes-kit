# notes-kit

Shared validator for markdown notes with YAML frontmatter: JSON Schemas, ids, references and wikilinks, configured per project.

Start at `README.md` for what the project is. Rules shared by all of Jeff's projects are in the hub's `../AGENTS.md`; this file wins inside this project.

## Project

- **Users:** Cooking and Battletech notes depend on this folder by path (`../notes-kit`, editable). The dnd engine will install it from GitHub pinned to a tag, because it has collaborators.
- **Generic only.** A check belongs here when it is driven by config and would make sense in any notes project. A project's own rules (Cooking's nested ingredient refs, Battletech's career folders) stay in that project and run on the `notes` that `validate()` returns.
- Problems are plain strings, `<path>: <what is wrong>`, one per line. Keep that shape: projects print them as is.
- **Keep `TODO.md` current:** remove items once done (git and `CHANGELOG.md` keep the record), add new ones, keep the **Next:** line true. Bigger work gets `tasks/<name>/`.
- **Backlog:** "put it in the backlog" moves an item's notes to `tasks/backlog/<name>.md` (a task folder to `tasks/backlog/<name>/`) and leaves only its name and link under `## Backlog` at the bottom of `TODO.md`. Don't read `tasks/backlog/` or suggest its items unless Jeff asks; pulling one back reverses the move.

## Layout

| Path | Contents |
| --- | --- |
| `src/notes_kit/validate.py` | `Config` (read from a project's `[tool.notes-kit]`), loading notes, the checks |
| `src/notes_kit/cli.py` | `notes-kit validate` and `notes-kit tasks`, and `report()` for projects' own commands |
| `src/notes_kit/tasks.py`, `task.schema.yaml` | task notes across projects: the bundled schema, the checks, the listing |
| `tests/` | pytest, each test builds a small vault in a temp folder |
| `tasks/<name>/` | one folder per piece of work: `TODO.md` checklist and `PLAN.md` |

## Testing

- After a change, run `uv run python -m pytest` here and `uv run cook validate` / `uv run bt validate` in the projects that use it.

## Lint

The pre-commit hook formats staged code (`ruff format`) and lints it (`ruff check`). Lint errors block the commit. Config: `ruff.toml`, shared across Jeff's projects. By hand: `uvx ruff@0.17.6 check --fix .`, `uvx ruff@0.17.6 format .`

**When you fix a lint error, add a line below** on how to write the code so it doesn't come back: the rule id, then what to do instead. Write code that follows these from the start. If it would help every project, also add it to the hub starter's copy (`Organized/.claude/skills/new-project/starter/AGENTS.md`).

- `ruff B007` (loop variable not used): name it `_` or `_name`.

## Git

- **Versioning:** a change that breaks a config key, the API or the problem format bumps MAJOR, a new check or option bumps MINOR, a fix bumps PATCH. A bump edits `VERSION`, `pyproject.toml` and prepends a dated `CHANGELOG.md` entry, committed together. Tag releases `vX.Y.Z` (the engine pins to tags).
- Commit only when Jeff says so, straight to the default branch.
