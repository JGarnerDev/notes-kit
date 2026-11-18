# Changelog

Newest first. Bump rules are in `CLAUDE.md` (Versioning).

## 0.2.0 — 2026-11-18

### Added

- Warnings. Each finding is a `Problem` (still a plain string) with `.check` and `.severity`. Config: `warnings` (checks that only warn), `warn-types` (types whose schema findings only warn), `require-schema = false` (types without a schema pass). `report()` prints warnings after errors with a `warning:` prefix, and only errors fail; `notes-kit validate --quiet` hides warnings

## 0.1.0 — 2026-11-18

### Added

- `notes_kit` library and `notes-kit validate`, taken from Battletech notes' and Cooking's validators: schemas per type, id = filename, unique ids, folder types, filename pattern, placeholders, references, wikilinks. Configured under `[tool.notes-kit]`
