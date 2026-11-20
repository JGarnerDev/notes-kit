"""Validate a folder of markdown notes against the project's `[tool.notes-kit]` config.

Notes are keyed by filename stem. References resolve against those stems; [[wikilinks]] also
resolve against `link-targets` files and `aliases`, optionally ignoring case.
Checks: frontmatter present and parseable, schema per type, id field = filename, unique ids,
expected type per folder, filename pattern, leftover placeholders, references, wikilinks.

Each finding is a `Problem`: a plain string that also carries its check name and severity.
Checks listed in `warnings` (and schema findings for types in `warn-types`) are warnings;
everything else is an error. Only errors fail validation.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

KEBAB = r"^[a-z0-9]+(-[a-z0-9]+)*$"
WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")
FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n(.*))?\Z", re.S)


class Loader(yaml.SafeLoader):
    """SafeLoader that keeps dates as strings, so `format: date` checks them as written."""


Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


CHECKS = (
    "frontmatter",
    "yaml",
    "duplicate",
    "placeholder",
    "filename",
    "folder",
    "schema",
    "id",
    "refs",
    "wikilinks",
)


class Problem(str):
    """A finding: `<path>: <what is wrong>`, plus `.check` and `.severity` ("error" or "warning")."""

    check: str
    severity: str

    def __new__(cls, text: str, check: str = "", severity: str = "error") -> Problem:
        self = super().__new__(cls, text)
        self.check, self.severity = check, severity
        return self

    @property
    def is_error(self) -> bool:
        return self.severity == "error"


@dataclass
class Config:
    root: Path
    dirs: list[str]  # scanned recursively for *.md
    schemas: str = "schemas"  # folder of <name>.schema.yaml
    types: dict[str, str] = field(default_factory=dict)  # type -> schema name; default: same name
    folders: dict[str, str] = field(
        default_factory=dict
    )  # folder -> type every note in it must have
    refs: dict[str, str] = field(default_factory=dict)  # field -> target type ("" = any note)
    id_field: str = "id"  # must equal the filename stem; "" turns the check off
    filename: str = ""  # regex for filename stems, or "kebab"
    placeholder: str = ""  # regex for unfilled template text
    wikilinks: bool = True
    skip: list[str] = field(default_factory=lambda: ["CLAUDE.md", "README.md"])  # filename globs
    exclude: list[str] = field(
        default_factory=lambda: [".git", ".venv", "node_modules"]
    )  # folder names never read
    link_targets: list[str] = field(
        default_factory=list
    )  # more folders whose *.md files links may point at
    aliases: str = ""  # frontmatter field whose values are also link targets
    links_ignore_case: bool = False
    frontmatter_links: bool = False  # also check [[links]] written in the frontmatter
    warnings: list[str] = field(default_factory=list)  # checks (see CHECKS) that only warn
    warn_types: list[str] = field(default_factory=list)  # types whose schema findings only warn
    require_schema: bool = True  # a type with no schema is a "schema" finding; False skips it

    def __post_init__(self):
        unknown = set(self.warnings) - set(CHECKS)
        if unknown:
            raise SystemExit(
                f"[tool.notes-kit] warnings: unknown check(s) {sorted(unknown)}; known: {', '.join(CHECKS)}"
            )

    def problem(self, text: str, check: str, kind=None) -> Problem:
        warn = check in self.warnings or (check == "schema" and kind in self.warn_types)
        return Problem(text, check, "warning" if warn else "error")

    @classmethod
    def load(cls, root: Path) -> Config:
        """Read `[tool.notes-kit]` from root/pyproject.toml."""
        data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        try:
            raw = data["tool"]["notes-kit"]
        except KeyError:
            raise SystemExit(f"{root / 'pyproject.toml'}: no [tool.notes-kit] table") from None
        return cls(root=root, **{k.replace("-", "_"): v for k, v in raw.items()})


@dataclass
class Note:
    path: Path
    rel: str  # path relative to the project root, with forward slashes
    meta: dict
    body: str
    head: str = ""  # the raw frontmatter block, `---` lines included

    @property
    def stem(self) -> str:
        return self.path.stem

    @property
    def type(self):
        return self.meta.get("type")


def split_frontmatter(text: str) -> tuple[dict | None, str]:
    """Return (frontmatter, body). Frontmatter is None when the file has none.

    Raises yaml.YAMLError for frontmatter that isn't valid YAML. Blank fields are dropped,
    since a blank template field means "not set".
    """
    text = text.removeprefix("\ufeff")
    m = FM_RE.match(text)
    if not m:
        return None, text
    meta = yaml.load(m.group(1), Loader=Loader)
    if not isinstance(meta, dict):
        meta = {}
    return {k: v for k, v in meta.items() if v is not None}, m.group(2) or ""


def _md_files(cfg: Config, dirs: list[str]):
    for d in dirs:
        for path in sorted((cfg.root / d).rglob("*.md")):
            if not any(part in cfg.exclude for part in path.relative_to(cfg.root).parts[:-1]):
                yield path


def note_files(cfg: Config):
    for path in _md_files(cfg, cfg.dirs):
        if not any(fnmatchcase(path.name, pat) for pat in cfg.skip):
            yield path


def link_target(raw: str) -> str:
    """`[[folder/Name#Heading|label]]` -> `Name`: drop the label, heading, block id and folders."""
    for sep in "|#^":
        raw = raw.split(sep)[0]
    return re.split(r"[\\/]", raw)[-1].strip()


def load_validators(cfg: Config) -> dict[str, Draft202012Validator]:
    """One validator per `<name>.schema.yaml`. Schemas can `$ref` each other by filename
    (`$ref: entity.schema.yaml`), or by `$id` when they declare one."""
    schemas = {
        p.name: yaml.load(p.read_text(encoding="utf-8"), Loader=Loader)
        for p in sorted((cfg.root / cfg.schemas).glob("*.schema.yaml"))
    }
    resources = [
        (f, Resource.from_contents(s, default_specification=DRAFT202012))
        for f, s in schemas.items()
    ]
    registry = Registry().with_resources(resources)
    registry = registry.with_resources((r.id(), r) for _, r in resources if r.id())
    return {
        f.removesuffix(".schema.yaml"): Draft202012Validator(
            s, registry=registry, format_checker=FormatChecker()
        )
        for f, s in schemas.items()
    }


def load(cfg: Config) -> tuple[dict[str, Note], list[Problem]]:
    """Read every note. Returns (notes by stem, problems found while reading)."""
    notes: dict[str, Note] = {}
    problems: list[Problem] = []
    placeholder = re.compile(cfg.placeholder) if cfg.placeholder else None
    for path in note_files(cfg):
        rel = path.relative_to(cfg.root).as_posix()
        text = path.read_text(encoding="utf-8")
        leftovers = list(placeholder.finditer(text)) if placeholder else []
        for m in leftovers:
            line = text[: m.start()].count("\n") + 1
            problems.append(
                cfg.problem(f"{rel}: line {line}: leftover placeholder {m.group()}", "placeholder")
            )
        try:
            meta, body = split_frontmatter(text)
        except yaml.YAMLError as e:
            # Unfilled placeholders often break YAML; then the leftovers above are the report.
            if not leftovers:
                problems.append(cfg.problem(f"{rel}: bad YAML: {e}", "yaml"))
            continue
        if meta is None:
            problems.append(cfg.problem(f"{rel}: missing frontmatter", "frontmatter"))
            continue
        if path.stem in notes:
            problems.append(
                cfg.problem(
                    f"{rel}: duplicate id '{path.stem}' (also {notes[path.stem].rel})", "duplicate"
                )
            )
            continue
        text = text.removeprefix("\ufeff")
        notes[path.stem] = Note(path, rel, meta, body, text[: len(text) - len(body)])
    return notes, problems


def check(cfg: Config, notes: dict[str, Note]) -> list[Problem]:
    """Per-note checks plus references and wikilinks across notes."""
    validators = load_validators(cfg)
    filename = (
        re.compile(KEBAB if cfg.filename == "kebab" else cfg.filename) if cfg.filename else None
    )
    problems: list[Problem] = []
    targets = _link_targets(cfg, notes) if cfg.wikilinks else set()

    for note in notes.values():
        rel, meta = note.rel, note.meta

        def add(text: str, check: str, rel: str = rel, note=note) -> None:
            problems.append(cfg.problem(f"{rel}: {text}", check, note.type))

        if filename and not filename.match(note.stem):
            add(f"filename '{note.stem}' does not match {filename.pattern}", "filename")
        want = _folder_type(cfg, note)
        if want and note.type != want:
            add(f"type '{note.type}' does not match its folder ({want})", "folder")
        schema = cfg.types.get(note.type, note.type)
        if not isinstance(schema, str) or schema not in validators:
            if cfg.require_schema:
                add(f"no schema for type '{note.type}'", "schema")
        else:
            for e in validators[schema].iter_errors(meta):
                loc = "/".join(str(p) for p in e.absolute_path) or "(root)"
                add(f"{loc}: {e.message}", "schema")
        if cfg.id_field and meta.get(cfg.id_field) != note.stem:
            add(
                f"{cfg.id_field} '{meta.get(cfg.id_field)}' must equal filename '{note.stem}'", "id"
            )

        for fld, target_type in cfg.refs.items():
            vals = meta.get(fld)
            for v in vals if isinstance(vals, list) else [vals] if vals else []:
                target = notes.get(v) if isinstance(v, str) else None
                if target is None:
                    add(f"{fld} -> '{v}' does not exist", "refs")
                elif target_type and target.type != target_type:
                    add(f"{fld} -> '{v}' is a {target.type}, expected {target_type}", "refs")
        if cfg.wikilinks:
            seen = set()
            for raw in WIKILINK.findall((note.head if cfg.frontmatter_links else "") + note.body):
                link = link_target(raw)
                key = link.lower() if cfg.links_ignore_case else link
                if link and key not in targets and key not in seen:
                    seen.add(key)
                    add(f"broken link [[{link}]]", "wikilinks")
    return problems


def _link_targets(cfg: Config, notes: dict[str, Note]) -> set[str]:
    """Everything a [[link]] may name: note stems, `link-targets` files, aliases."""
    names = set(notes) | {p.stem for p in _md_files(cfg, cfg.link_targets)}
    if cfg.aliases:
        for note in notes.values():
            vals = note.meta.get(cfg.aliases)
            names.update(
                str(v) for v in (vals if isinstance(vals, list) else [vals] if vals else [])
            )
    return {n.lower() for n in names} if cfg.links_ignore_case else names


def _folder_type(cfg: Config, note: Note) -> str | None:
    """The type required by the deepest configured folder containing the note."""
    best = None
    for folder, kind in cfg.folders.items():
        prefix = folder.rstrip("/") + "/"
        if note.rel.startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, kind)
    return best[1] if best else None


def validate(cfg: Config) -> tuple[dict[str, Note], list[Problem]]:
    """Load and check everything. Returns the notes (for project-specific checks) and the problems."""
    notes, problems = load(cfg)
    return notes, problems + check(cfg, notes)
