"""Validate a folder of markdown notes against the project's `[tool.notes-kit]` config.

Notes are keyed by filename stem. References and [[wikilinks]] resolve against those stems.
Checks: frontmatter present and parseable, schema per type, id field = filename, unique ids,
expected type per folder, filename pattern, leftover placeholders, references, wikilinks.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

KEBAB = r"^[a-z0-9]+(-[a-z0-9]+)*$"
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n(.*))?\Z", re.S)


class Loader(yaml.SafeLoader):
    """SafeLoader that keeps dates as strings, so `format: date` checks them as written."""


Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


@dataclass
class Config:
    root: Path
    dirs: list[str]  # scanned recursively for *.md
    schemas: str = "schemas"  # folder of <name>.schema.yaml
    types: dict[str, str] = field(default_factory=dict)  # type -> schema name; default: same name
    folders: dict[str, str] = field(default_factory=dict)  # folder -> type every note in it must have
    refs: dict[str, str] = field(default_factory=dict)  # field -> target type ("" = any note)
    id_field: str = "id"  # must equal the filename stem; "" turns the check off
    filename: str = ""  # regex for filename stems, or "kebab"
    placeholder: str = ""  # regex for unfilled template text
    wikilinks: bool = True
    skip: list[str] = field(default_factory=lambda: ["CLAUDE.md", "README.md"])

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
    text = text.removeprefix("﻿")
    m = FM_RE.match(text)
    if not m:
        return None, text
    meta = yaml.load(m.group(1), Loader=Loader)
    if not isinstance(meta, dict):
        meta = {}
    return {k: v for k, v in meta.items() if v is not None}, m.group(2) or ""


def note_files(cfg: Config):
    for d in cfg.dirs:
        for path in sorted((cfg.root / d).rglob("*.md")):
            if path.name not in cfg.skip:
                yield path


def load_validators(cfg: Config) -> dict[str, Draft202012Validator]:
    return {
        p.name.removesuffix(".schema.yaml"): Draft202012Validator(
            yaml.load(p.read_text(encoding="utf-8"), Loader=Loader), format_checker=FormatChecker()
        )
        for p in sorted((cfg.root / cfg.schemas).glob("*.schema.yaml"))
    }


def load(cfg: Config) -> tuple[dict[str, Note], list[str]]:
    """Read every note. Returns (notes by stem, problems found while reading)."""
    notes: dict[str, Note] = {}
    problems: list[str] = []
    placeholder = re.compile(cfg.placeholder) if cfg.placeholder else None
    for path in note_files(cfg):
        rel = path.relative_to(cfg.root).as_posix()
        text = path.read_text(encoding="utf-8")
        leftovers = list(placeholder.finditer(text)) if placeholder else []
        for m in leftovers:
            line = text[: m.start()].count("\n") + 1
            problems.append(f"{rel}: line {line}: leftover placeholder {m.group()}")
        try:
            meta, body = split_frontmatter(text)
        except yaml.YAMLError as e:
            # Unfilled placeholders often break YAML; then the leftovers above are the report.
            if not leftovers:
                problems.append(f"{rel}: bad YAML: {e}")
            continue
        if meta is None:
            problems.append(f"{rel}: missing frontmatter")
            continue
        if path.stem in notes:
            problems.append(f"{rel}: duplicate id '{path.stem}' (also {notes[path.stem].rel})")
            continue
        notes[path.stem] = Note(path, rel, meta, body)
    return notes, problems


def check(cfg: Config, notes: dict[str, Note]) -> list[str]:
    """Per-note checks plus references and wikilinks across notes."""
    validators = load_validators(cfg)
    filename = re.compile(KEBAB if cfg.filename == "kebab" else cfg.filename) if cfg.filename else None
    problems: list[str] = []

    for note in notes.values():
        rel, meta = note.rel, note.meta
        if filename and not filename.match(note.stem):
            problems.append(f"{rel}: filename '{note.stem}' does not match {filename.pattern}")
        want = _folder_type(cfg, note)
        if want and note.type != want:
            problems.append(f"{rel}: type '{note.type}' does not match its folder ({want})")
        schema = cfg.types.get(note.type, note.type)
        if not isinstance(schema, str) or schema not in validators:
            problems.append(f"{rel}: no schema for type '{note.type}'")
        else:
            for e in validators[schema].iter_errors(meta):
                loc = "/".join(str(p) for p in e.absolute_path) or "(root)"
                problems.append(f"{rel}: {loc}: {e.message}")
        if cfg.id_field and meta.get(cfg.id_field) != note.stem:
            problems.append(f"{rel}: {cfg.id_field} '{meta.get(cfg.id_field)}' must equal filename '{note.stem}'")

        for fld, target_type in cfg.refs.items():
            vals = meta.get(fld)
            for v in vals if isinstance(vals, list) else [vals] if vals else []:
                target = notes.get(v) if isinstance(v, str) else None
                if target is None:
                    problems.append(f"{rel}: {fld} -> '{v}' does not exist")
                elif target_type and target.type != target_type:
                    problems.append(f"{rel}: {fld} -> '{v}' is a {target.type}, expected {target_type}")
        if cfg.wikilinks:
            for link in WIKILINK.findall(note.body):
                if link.strip() not in notes:
                    problems.append(f"{rel}: broken link [[{link}]]")
    return problems


def _folder_type(cfg: Config, note: Note) -> str | None:
    """The type required by the deepest configured folder containing the note."""
    best = None
    for folder, kind in cfg.folders.items():
        prefix = folder.rstrip("/") + "/"
        if note.rel.startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, kind)
    return best[1] if best else None


def validate(cfg: Config) -> tuple[dict[str, Note], list[str]]:
    """Load and check everything. Returns the notes (for project-specific checks) and the problems."""
    notes, problems = load(cfg)
    return notes, problems + check(cfg, notes)
