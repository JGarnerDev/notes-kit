from pathlib import Path

from notes_kit import Config, split_frontmatter, validate

SCHEMA = """\
$schema: https://json-schema.org/draft/2020-12/schema
type: object
required: [type, id]
properties:
  type: {const: TYPE}
  id: {type: string}
  added: {type: string, format: date}
"""


def make(tmp: Path, files: dict[str, str], **cfg) -> tuple[dict, list[str]]:
    for kind in ("pilot", "mech"):
        (tmp / "schemas").mkdir(exist_ok=True)
        (tmp / "schemas" / f"{kind}.schema.yaml").write_text(SCHEMA.replace("TYPE", kind))
    for rel, text in files.items():
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return validate(Config(root=tmp, dirs=["notes"], **cfg))


def note(kind: str, nid: str, extra: str = "", body: str = "") -> str:
    return f"---\ntype: {kind}\nid: {nid}\n{extra}---\n{body}"


def test_clean(tmp_path):
    notes, problems = make(tmp_path, {"notes/ana.md": note("pilot", "ana", "added: 2026-11-18\n", "Flies [[atlas]].\n"),
                                      "notes/atlas.md": note("mech", "atlas")})
    assert problems == []
    assert set(notes) == {"ana", "atlas"}


def test_schema_id_and_date(tmp_path):
    _, problems = make(tmp_path, {"notes/ana.md": note("pilot", "anna", "added: 2026-13-01\n")})
    assert any("added" in p and "date" in p for p in problems)
    assert any("id 'anna' must equal filename 'ana'" in p for p in problems)


def test_refs_and_links(tmp_path):
    files = {"notes/ana.md": note("pilot", "ana", "assigned: [atlas, ana, ghost]\n", "[[nope|alias]]"),
             "notes/atlas.md": note("mech", "atlas")}
    _, problems = make(tmp_path, files, refs={"assigned": "mech"})
    assert "notes/ana.md: assigned -> 'ana' is a pilot, expected mech" in problems
    assert "notes/ana.md: assigned -> 'ghost' does not exist" in problems
    assert "notes/ana.md: broken link [[nope]]" in problems


def test_folders_types_filename_placeholder(tmp_path):
    files = {"notes/mechs/Bad.md": note("pilot", "Bad", "name: {{Name}}\n"),
             "notes/mechs/ok.md": note("mech", "ok", "", "[TBD]")}
    _, problems = make(tmp_path, files, folders={"notes/mechs": "mech"}, filename="kebab",
                       placeholder=r"\{\{[^}]*\}\}|\[TBD\]")
    assert "notes/mechs/Bad.md: line 4: leftover placeholder {{Name}}" in problems
    assert not any("bad YAML" in p for p in problems)  # placeholder explains the broken YAML
    assert "notes/mechs/ok.md: line 5: leftover placeholder [TBD]" in problems


def test_duplicates_unknown_type_missing_frontmatter(tmp_path):
    files = {"notes/a/x.md": note("pilot", "x"), "notes/b/x.md": note("pilot", "x"),
             "notes/y.md": note("tank", "y"), "notes/z.md": "no frontmatter",
             "notes/CLAUDE.md": "skipped"}
    _, problems = make(tmp_path, files)
    assert "notes/b/x.md: duplicate id 'x' (also notes/a/x.md)" in problems
    assert "notes/y.md: no schema for type 'tank'" in problems
    assert "notes/z.md: missing frontmatter" in problems
    assert len(problems) == 3


def test_split_frontmatter_bom_crlf_blank():
    meta, body = split_frontmatter("\ufeff---\r\nid: a\r\nnotes:\r\nadded: 2026-01-02\r\n---\r\nbody")
    assert meta == {"id": "a", "added": "2026-01-02"}
    assert body == "body"
    assert split_frontmatter("plain") == (None, "plain")
