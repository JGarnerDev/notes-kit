"""Shared validator for markdown notes with YAML frontmatter: JSON Schemas, ids, references and wikilinks, configured per project."""

from .cli import report
from .validate import Config, Note, check, load, split_frontmatter, validate

__all__ = ["Config", "Note", "check", "load", "report", "split_frontmatter", "validate"]
