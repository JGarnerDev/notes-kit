# TODO

Claude keeps this list current: it removes items once they're done (git history and `CHANGELOG.md` keep the record) and adds new ones as they come up. Bigger work lives in `tasks/<name>/`, linked below.

**Next:** the engine's `scripts/validate.py` (schema migration step 5) uses notes-kit.

## Tasks

(none yet)

## Loose

- [ ] The dnd engine's `scripts/validate.py` (its schema migration step 5) builds on notes-kit. Dry run 2026-11-18, config in memory (dirs `data`, `historian`, `scheduler`; `schemas = "meta/schemas"`; `id-field = "name"` as a warning; `require-schema = false`; `link-targets = ["."]`; `aliases`; ignore case; frontmatter links; skip `CLAUDE.md`, `*template*`, `*pool*`, `_*`; exclude `.git`, `.obsidian`, `node_modules`, `tests`, `spitball`): the same 15 broken links as `validate.ps1 -Scope links`. Differences, both fixes: 3 duplicate filenames the old script never checked (`Acolyte` and `Noble` in monsters and backgrounds, `The Winery Druid` in npcs and antagonists), and `Tser Pool Encampment.md`, which `validate.ps1` skipped because `pool` matched without case. Still for the engine itself: `exists`, historian provenance, frontmatter links echoed in the body, `--scope` (filter on `Problem.check`), and its output format
- [ ] The hub's `new-project` starter has its own copy of a validator (`starter/src/{{package}}/validate.py`): switch it to depend on notes-kit (from GitHub, pinned to a tag)
