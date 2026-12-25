"""zh-tw-translation-checker: Traditional Chinese translation QA checks."""

from .checker import (
    CheckResult,
    Entry,
    Issue,
    check_entries,
    extract_placeholders,
    load_entries,
    load_glossary,
)
from .report import render_html, render_markdown
from .simplified import SIMPLIFIED_TO_TRADITIONAL

__version__ = "0.1.0"

__all__ = [
    "CheckResult",
    "Entry",
    "Issue",
    "SIMPLIFIED_TO_TRADITIONAL",
    "__version__",
    "check_entries",
    "extract_placeholders",
    "load_entries",
    "load_glossary",
    "render_html",
    "render_markdown",
]
