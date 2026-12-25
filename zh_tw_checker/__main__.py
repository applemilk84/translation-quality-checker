"""Command-line interface: ``python -m zh_tw_checker``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from .checker import check_entries, load_entries, load_glossary
from .languages import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES
from .report import render_html, render_markdown


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="zh_tw_checker",
        description=(
            "Check Traditional Chinese (zh-TW) translation quality "
            "in a CSV, TSV or JSON file."
        ),
    )
    parser.add_argument(
        "input",
        help="input file (.csv, .tsv or .json) with source/target fields",
    )
    parser.add_argument(
        "--format",
        choices=("md", "html"),
        default="md",
        help="report format (default: md)",
    )
    parser.add_argument(
        "--output",
        help="write the report to this file instead of stdout",
    )
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGUAGES,
        default=DEFAULT_LANGUAGE,
        help="target language (default: zh-TW)",
    )
    parser.add_argument(
        "--glossary",
        help="optional glossary CSV (source_term,approved_target)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI. Returns 1 if any error-severity issue is found."""
    args = build_parser().parse_args(argv)

    try:
        entries = load_entries(args.input)
        glossary = load_glossary(args.glossary) if args.glossary else None
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    result = check_entries(entries, glossary=glossary, lang=args.lang)
    report = (
        render_html(result) if args.format == "html" else render_markdown(result)
    )

    if args.output:
        try:
            Path(args.output).write_text(report, encoding="utf-8")
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    else:
        print(report)

    return 1 if result.has_errors else 0


if __name__ == "__main__":
    sys.exit(main())
