# TODO

Claude keeps this list current: it removes items once they're done (git history and `CHANGELOG.md` keep the record) and adds new ones as they come up. Bigger work lives in `tasks/<name>/`, linked below.

**Next:** the engine dry run (Loose, first item), then its `scripts/validate.py` (schema migration step 5) uses notes-kit.

## Tasks

(none yet)

## Loose

- [ ] Before the engine switches: dry-run notes-kit on the engine with an in-memory config (dirs `data`, `historian`, `scheduler`; `link-targets = ["."]`; `aliases`; ignore case; frontmatter links; skip `CLAUDE.md`, `*template*`, `*pool*`, `_*`; exclude `tests`, `spitball`, `.obsidian`) and compare its broken links with `validate.ps1 -Scope links`. The engine's own rules (`exists`, historian provenance, frontmatter links echoed in the body, `--scope`) go in its `scripts/validate.py`, filtering on `Problem.check`
- [ ] The hub's `new-project` starter has its own copy of a validator (`starter/src/{{package}}/validate.py`): switch it to depend on notes-kit (from GitHub, pinned to a tag)
