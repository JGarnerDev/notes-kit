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
    notes, problems = make(
        tmp_path,
        {
            "notes/ana.md": note("pilot", "ana", "added: 2026-11-18\n", "Flies [[atlas]].\n"),
            "notes/atlas.md": note("mech", "atlas"),
        },
    )
    assert problems == []
    assert set(notes) == {"ana", "atlas"}


def test_schema_id_and_date(tmp_path):
    _, problems = make(tmp_path, {"notes/ana.md": note("pilot", "anna", "added: 2026-13-01\n")})
    assert any("added" in p and "date" in p for p in problems)
    assert any("id 'anna' must equal filename 'ana'" in p for p in problems)


def test_refs_and_links(tmp_path):
    files = {
        "notes/ana.md": note("pilot", "ana", "assigned: [atlas, ana, ghost]\n", "[[nope|alias]]"),
        "notes/atlas.md": note("mech", "atlas"),
    }
    _, problems = make(tmp_path, files, refs={"assigned": "mech"})
    assert "notes/ana.md: assigned -> 'ana' is a pilot, expected mech" in problems
    assert "notes/ana.md: assigned -> 'ghost' does not exist" in problems
    assert "notes/ana.md: broken link [[nope]]" in problems


def test_folders_types_filename_placeholder(tmp_path):
    files = {
        "notes/mechs/Bad.md": note("pilot", "Bad", "name: {{Name}}\n"),
        "notes/mechs/ok.md": note("mech", "ok", "", "[TBD]"),
    }
    _, problems = make(
        tmp_path,
        files,
        folders={"notes/mechs": "mech"},
        filename="kebab",
        placeholder=r"\{\{[^}]*\}\}|\[TBD\]",
    )
    assert "notes/mechs/Bad.md: line 4: leftover placeholder {{Name}}" in problems
    assert not any("bad YAML" in p for p in problems)  # placeholder explains the broken YAML
    assert "notes/mechs/ok.md: line 5: leftover placeholder [TBD]" in problems


def test_duplicates_unknown_type_missing_frontmatter(tmp_path):
    files = {
        "notes/a/x.md": note("pilot", "x"),
        "notes/b/x.md": note("pilot", "x"),
        "notes/y.md": note("tank", "y"),
        "notes/z.md": "no frontmatter",
        "notes/CLAUDE.md": "skipped",
    }
    _, problems = make(tmp_path, files)
    assert "notes/b/x.md: duplicate id 'x' (also notes/a/x.md)" in problems
    assert "notes/y.md: no schema for type 'tank'" in problems
    assert "notes/z.md: missing frontmatter" in problems
    assert len(problems) == 3


def test_split_frontmatter_bom_crlf_blank():
    meta, body = split_frontmatter(
        "\ufeff---\r\nid: a\r\nnotes:\r\nadded: 2026-01-02\r\n---\r\nbody"
    )
    assert meta == {"id": "a", "added": "2026-01-02"}
    assert body == "body"
    assert split_frontmatter("plain") == (None, "plain")


def test_warnings_and_warn_types(tmp_path):
    files = {
        "notes/ana.md": note("pilot", "anna", "", "[[nope]]"),
        "notes/atlas.md": note("mech", "atlas", "added: someday\n"),
    }
    _, problems = make(tmp_path, files, warnings=["id"], warn_types=["mech"])
    sev = {p: p.severity for p in problems}
    assert sev["notes/ana.md: id 'anna' must equal filename 'ana'"] == "warning"
    assert sev["notes/ana.md: broken link [[nope]]"] == "error"
    assert sev["notes/atlas.md: added: 'someday' is not a 'date'"] == "warning"
    assert {p.check for p in problems} == {"id", "wikilinks", "schema"}


def test_require_schema_off(tmp_path):
    _, problems = make(tmp_path, {"notes/y.md": note("tank", "y")}, require_schema=False)
    assert problems == []


def test_unknown_warning_check(tmp_path):
    import pytest

    with pytest.raises(SystemExit, match="unknown check"):
        Config(root=tmp_path, dirs=[], warnings=["typo"])


def test_report(tmp_path, capsys):
    from notes_kit import Problem, report

    problems = [
        Problem("a.md: bad", "id"),
        Problem("b.md: meh", "id", "warning"),
        "c.md: plain text",
    ]
    assert report({"a": 1}, problems) == 1
    assert capsys.readouterr().out.splitlines() == [
        "a.md: bad",
        "c.md: plain text",
        "warning: b.md: meh",
        "1 notes, 2 error(s), 1 warning(s)",
    ]
    assert report({"a": 1}, problems[1:2], quiet=True) == 0
    assert capsys.readouterr().out.splitlines() == ["ok: 1 notes, 1 warning(s) (hidden by --quiet)"]


def test_engine_style_links(tmp_path):
    files = {
        "notes/Strahd.md": "---\ntype: pilot\nid: Strahd\naliases: [the Devil]\nhome: '[[Castle]]'\n---\n"
        "[[the devil]] [[lore/Deep/Barovia#History|B]] [[Missing]] [[missing]] [[Ghost^b1]]\n",
        "notes/_template.md": "no frontmatter, skipped",
        "notes/drafts/x.md": "excluded folder",
        "lore/Deep/Barovia.md": "a link target, not a note",
    }
    _, problems = make(
        tmp_path,
        files,
        aliases="aliases",
        links_ignore_case=True,
        frontmatter_links=True,
        link_targets=["lore"],
        skip=["_*"],
        exclude=["drafts"],
    )
    assert problems == [
        "notes/Strahd.md: broken link [[Castle]]",
        "notes/Strahd.md: broken link [[Missing]]",
        "notes/Strahd.md: broken link [[Ghost]]",
    ]


def test_links_case_sensitive_by_default(tmp_path):
    files = {"notes/ana.md": note("pilot", "ana", "", "[[Ana]] [[ana]]")}
    _, problems = make(tmp_path, files)
    assert problems == ["notes/ana.md: broken link [[Ana]]"]


def test_note_head(tmp_path):
    notes, _ = make(tmp_path, {"notes/ana.md": "\ufeff" + note("pilot", "ana", "", "body\n")})
    assert notes["ana"].head == "---\ntype: pilot\nid: ana\n---\n"
    assert notes["ana"].body == "body\n"


def test_schema_refs(tmp_path):
    base = "$schema: https://json-schema.org/draft/2020-12/schema\nrequired: [name]\nproperties:\n  name: {type: string}\n"
    tank = (
        "$schema: https://json-schema.org/draft/2020-12/schema\n"
        "allOf: [{$ref: base.schema.yaml}]\n"
        "properties:\n  type: {const: tank}\n  id: {type: string}\n"
        "unevaluatedProperties: false\n"
    )
    (tmp_path / "schemas").mkdir()
    (tmp_path / "schemas" / "base.schema.yaml").write_text(base)
    (tmp_path / "schemas" / "tank.schema.yaml").write_text(tank)
    _, problems = make(
        tmp_path,
        {
            "notes/ok.md": note("tank", "ok", "name: Ok\n"),
            "notes/bad.md": note("tank", "bad", "color: red\n"),
        },
    )
    assert not any("ok.md" in p for p in problems)
    assert any("bad.md" in p and "'name' is a required property" in p for p in problems)
    assert any("bad.md" in p and "color" in p for p in problems)
