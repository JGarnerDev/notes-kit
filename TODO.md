# TODO

Claude keeps this list current: it removes items once they're done (git history and `CHANGELOG.md` keep the record) and adds new ones as they come up. Bigger work lives in `tasks/<name>/`, linked below.

**Next:** what the dnd engine still needs (Loose, first item), then its `scripts/validate.py` (schema migration step 5) uses notes-kit.

## Tasks

(none yet)

## Loose

- [ ] dnd engine still needs, for step 5: links that resolve through an `aliases` field as well as filenames; folders left out of the link check only (`tests/`, `spitball/`); skip patterns beyond exact names (templates, `pool` docs, `_` files). Its own rules (`exists`, historian provenance, frontmatter links echoed in the body) stay in the engine as Problems. The engine's `Session 01.md`-style names need `filename` unset and `id-field = "name"` as a warning
- [ ] The hub's `new-project` starter has its own copy of a validator (`starter/src/{{package}}/validate.py`): switch it to depend on notes-kit (from GitHub, pinned to a tag)
