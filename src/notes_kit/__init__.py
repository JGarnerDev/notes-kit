"""Shared validator for markdown notes with YAML frontmatter: JSON Schemas, ids, references and wikilinks, configured per project."""

from .cli import report
from .tasks import Task, scan
from .validate import CHECKS, Config, Note, Problem, check, load, split_frontmatter, validate

__all__ = [
    "CHECKS",
    "Config",
    "Note",
    "Problem",
    "Task",
    "check",
    "load",
    "report",
    "scan",
    "split_frontmatter",
    "validate",
]
