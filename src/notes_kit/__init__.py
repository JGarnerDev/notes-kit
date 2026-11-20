"""Shared validator for markdown notes with YAML frontmatter: JSON Schemas, ids, references and wikilinks, configured per project."""

from .cli import report
from .validate import CHECKS, Config, Note, Problem, check, load, split_frontmatter, validate

__all__ = [
    "CHECKS",
    "Config",
    "Note",
    "Problem",
    "check",
    "load",
    "report",
    "split_frontmatter",
    "validate",
]
