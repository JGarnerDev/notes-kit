# TODO

Claude keeps this list current: it removes items once they're done (git history and `CHANGELOG.md` keep the record) and adds new ones as they come up. Bigger work lives in `tasks/<name>/`, linked below.

**Next:** push to GitHub and tag `v0.1.0`, then the dnd engine's `scripts/validate.py` (its schema migration step 5) uses notes-kit.

## Tasks

(none yet)

## Loose

- [ ] dnd engine needs: notes keyed by Title Case filenames (no `filename` pattern), `id-field = "name"` or off (name != filename is only a warning there), warnings as well as errors (`validate.ps1` has both), and `exists: false` rules. Add warnings as a severity before the engine switches
- [ ] The hub's `new-project` starter has its own copy of a validator (`starter/src/{{package}}/validate.py`): switch it to depend on notes-kit once notes-kit is on GitHub
