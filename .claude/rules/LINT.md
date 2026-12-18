---
paths:
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.js"
  - "**/*.jsx"
  - "**/*.mjs"
  - "**/*.cjs"
  - "**/*.py"
---

# Lint rules

The pre-commit hook formats staged code (Prettier, `ruff format`) and lints it (oxlint, `ruff check`). Lint errors block the commit. Configs: `.oxlintrc.json`, `ruff.toml`, `.prettierrc.json`, all shared across Jeff's projects.

Run by hand:

- JS/TS: `npm run lint`, `npm run format`
- Python: `uvx ruff@0.17.6 check --fix .`, `uvx ruff@0.17.6 format .`

**When you fix a lint error, add a line below** on how to write the code so it doesn't come back: the rule id, then what to do instead. Write code that follows these from the start. If an entry would help every project, also add it to the `## Lint` section of the hub starter's `AGENTS.md` (`Organized/.claude/skills/new-project/starter/AGENTS.md`).

## How to avoid each error

- `ruff B007` (loop variable not used): name it `_` or `_name`.
