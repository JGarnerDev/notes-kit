---
type: doc
purpose: What notes-kit is, how a project configures it, and how to resume work.
audience: [claude, human]
updated: 2026-11-18
see_also: [AGENTS.md, TODO.md]
---

# notes-kit

Shared validator for markdown notes with YAML frontmatter: JSON Schemas, ids, references and wikilinks, configured per project. Used by Cooking and Battletech notes; the dnd engine is next.

## What it checks

For every `*.md` under the configured folders (except `CLAUDE.md` and `README.md`):

- frontmatter is present and valid YAML (dates stay strings, so `format: date` checks them as written; blank fields count as unset)
- it matches `schemas/<type>.schema.yaml` (JSON Schema 2020-12, in YAML). Schemas can share a base through `$ref: <name>.schema.yaml`
- the id field equals the filename, and no two notes share a filename
- optional: the type a folder requires, a filename pattern, leftover template placeholders
- reference fields point at existing notes, optionally of a given type; `[[wikilinks]]` in the body resolve

Notes are keyed by filename stem; references and links resolve against those.

Every finding is an error unless the config makes it a warning. Only errors fail validation (exit code 1). `notes-kit validate --quiet` prints errors only.

## Using it in a project

```toml
[project]
dependencies = ["notes-kit"]

[tool.uv.sources]
notes-kit = { path = "../notes-kit", editable = true }
# or, for a repo with collaborators:
# notes-kit = { git = "https://github.com/JGarnerDev/notes-kit", tag = "v0.1.0" }

[tool.notes-kit]
dirs = ["notes"]              # scanned recursively
schemas = "schemas"           # default
id-field = "id"               # default; "" turns the check off
filename = "kebab"            # or a regex; default: no check
placeholder = '\{\{[^}]*\}\}' # default: no check
wikilinks = true              # default
warnings = ["id"]             # checks that only warn: frontmatter, yaml, duplicate, placeholder,
                              # filename, folder, schema, id, refs, wikilinks. Default: none
warn-types = ["spell"]        # types whose schema findings only warn (not yet enforced)
require-schema = true         # default; false lets types without a schema pass
skip = ["CLAUDE.md", "_*"]    # filename globs; default CLAUDE.md, README.md
exclude = ["drafts"]          # folder names never read; default .git, .venv, node_modules
link-targets = ["."]          # more folders whose *.md files links may name
aliases = "aliases"           # field whose values links may name; default: none
links-ignore-case = false     # default
frontmatter-links = false     # default; true checks [[links]] in frontmatter too

[tool.notes-kit.types]        # type -> schema name, when they differ
mechanic = "knowledge"

[tool.notes-kit.folders]      # folder -> type every note in it must have
"notes/mechs" = "mech"

[tool.notes-kit.refs]         # field -> target type ("" = any note)
assigned = "mech"
related = ""
```

Then `uv run notes-kit validate`, or from a project's own command:

```python
from notes_kit import Config, report, validate

notes, problems = validate(Config.load(ROOT))
problems += my_project_checks(notes)   # notes: {stem: Note(path, rel, meta, body)}
# a plain string is an error; Problem(text, check, "warning") is a warning
sys.exit(report(notes, problems))
```

## Task notes

`notes-kit tasks [ROOT]` lists open work across projects and checks it. It needs no config: it walks ROOT (dot folders and `node_modules` skipped), and every folder holding a `tasks/` folder is a project, named after its folder. Its task notes are `tasks/<name>.md`, `tasks/<name>/TODO.md` and the same under `tasks/backlog/`. Each starts with:

```yaml
---
type: task
summary: Switch oxlint to ESLint          # one line, at most 150 characters
status: waiting                           # open | active | waiting | backlog
next_by: jeff                             # who acts next: jeff, claude, ben…
ask: Switch now, or wait for TS 7 support? # the one question for Jeff (needed when next_by is jeff)
waits_on: [typescript-eslint TS 7 support] # people or outside things, free text
blocked_by: [local-models:setup]          # other tasks: <name> or <project>:<name>
updated: 2026-11-28
---
```

The schema is `src/notes_kit/task.schema.yaml`; no other fields are allowed. The checks on top of it:

- `next_by: jeff` needs `ask`: one plain question, ending in `?`, that he can answer without opening the note (backlog notes excepted)
- `waiting` needs `waits_on` or `blocked_by`; `backlog` exactly when the note is under `tasks/backlog/`
- `blocked_by` names an existing task (refs into projects outside ROOT are not checked)
- the project's `TODO.md` links each backlog task under `## Backlog` and every other task under some other `##` section, and every link into a `tasks/` folder resolves. Items with no notes stay plain lines

```sh
notes-kit tasks ~/Desktop/Organized                 # every open task, then any problems
notes-kit tasks . --by jeff --status waiting        # what waits on Jeff
notes-kit tasks . --project gym --backlog --json    # one project, backlog included, as JSON
notes-kit tasks . --project gym --check             # problems only, for a pre-commit hook
```

Exit code 1 when any selected project has a problem.

## How to resume

1. Read [`TODO.md`](TODO.md); its **Next:** line says where to start.
1. Install: `uv sync`. Test: `uv run python -m pytest`.
1. Once per clone: `git config core.hooksPath .githooks` (Markdown auto-fix on commit).

## Files

| Path | Contents |
| --- | --- |
| `AGENTS.md`, `CLAUDE.md` | working rules for every agent, and Claude's additions |
| `TODO.md` | next step, loose items, index of `tasks/` |
| `VERSION`, `CHANGELOG.md` | current version and what changed |
| `src/notes_kit/` | the library and CLI |
| `tests/` | pytest |
