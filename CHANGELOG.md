# Changelog

Newest first. Bump rules are in `CLAUDE.md` (Versioning).

## 0.7.0 — 2026-12-19

### Added

- Task notes take `ask`, the one plain question for Jeff (ending in `?`, at most 200 characters); `notes-kit tasks --check` requires it on every open note with `next_by: jeff`, so a note waiting on him always says what it asks

## 0.6.2 — 2026-12-05

### Fixed

- `notes-kit tasks` no longer mixes up an open task and a backlog task with the same name (`tasks/x.md` and `tasks/backlog/x.md`) when checking which `TODO.md` section links each

## 0.6.1 — 2026-12-05

### Fixed

- The CLI prints UTF-8 on every console: on Windows' default cp1252 code page, a note with an emoji made `notes-kit tasks` crash with `UnicodeEncodeError`

## 0.6.0 — 2026-11-28

### Added

- `notes-kit tasks [ROOT]`: finds every project under ROOT that has a `tasks/` folder, checks each task note's frontmatter against the bundled `task.schema.yaml` (`type: task`, `summary`, `status` open/active/waiting/backlog, `next_by`, optional `waits_on` and `blocked_by`, `updated`), checks `blocked_by` refs and that each `TODO.md` links its tasks in the right section, then lists the tasks. Filters `--status`, `--by`, `--project`, `--backlog`; `--json` for scripts, `--check` for hooks. `scan()` and `Task` are exported for projects' own scripts

## 0.5.0 — 2026-11-20

### Added

- Schemas can `$ref` each other by filename (`allOf: [{$ref: entity.schema.yaml}]`), or by `$id` when they declare one, so types can share a base schema. Pair it with `unevaluatedProperties: false` in the type schema, since `additionalProperties` does not see the base's fields

## 0.4.0 — 2026-11-20

### Added

- Shared formatting and lint setup from the hub starter: `.editorconfig`, `.gitattributes`, `ruff.toml` (ruff 0.17.6 via `uvx`), and `.claude/rules/LINT.md`, which says how to avoid each lint error (a line is added after each hand fix). The pre-commit hook formats and lints staged code; ruff errors block the commit.

### Changed

- Code reformatted with `ruff format`, and `ruff check` fixes applied; no behavior change.

## 0.3.0 — 2026-11-18

### Added

- Link options for vaults like the dnd engine's: `aliases` (a field whose values are link targets), `link-targets` (more folders whose files links may name), `links-ignore-case`, `frontmatter-links` (check links in frontmatter too), `exclude` (folder names never read). `Note.head` holds the raw frontmatter

### Changed

- `skip` takes filename globs (`_*`, `*template*`); plain names work as before
- A link's folder path and `^block` id are dropped before it is resolved, as Obsidian does, and each broken target is reported once per note

## 0.2.0 — 2026-11-18

### Added

- Warnings. Each finding is a `Problem` (still a plain string) with `.check` and `.severity`. Config: `warnings` (checks that only warn), `warn-types` (types whose schema findings only warn), `require-schema = false` (types without a schema pass). `report()` prints warnings after errors with a `warning:` prefix, and only errors fail; `notes-kit validate --quiet` hides warnings

## 0.1.0 — 2026-11-18

### Added

- `notes_kit` library and `notes-kit validate`, taken from Battletech notes' and Cooking's validators: schemas per type, id = filename, unique ids, folder types, filename pattern, placeholders, references, wikilinks. Configured under `[tool.notes-kit]`
