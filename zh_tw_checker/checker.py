"""Core checking logic for zh-tw-translation-checker.

The module loads translation entries from CSV, TSV or JSON files and runs
seven quality checks aimed at Traditional Chinese (zh-TW) targets:

1. ``missing_translation`` (error)   - target is blank.
2. ``untranslated`` (warning)        - target is identical to source.
3. ``placeholder_mismatch`` (error)  - placeholders / HTML tags differ.
4. ``punctuation`` (warning)         - half-width punctuation next to
                                       Chinese characters, or unbalanced
                                       CJK brackets.
5. ``simplified_chars`` (error)      - Simplified-only characters present.
6. ``term_inconsistency`` (warning)  - glossary term not used, or the same
                                       source translated in different ways.
7. ``length_ratio`` (warning)        - target much shorter/longer than
                                       source.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping, Optional, Sequence, Union

from .languages import (
    DEFAULT_LANGUAGE,
    LENGTH_RATIO_BY_LANGUAGE,
    SUPPORTED_LANGUAGES,
    check_language,
    check_language_batch,
)
from .simplified import SIMPLIFIED_TO_TRADITIONAL

PathLike = Union[str, Path]

SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"

EXCERPT_LIMIT = 80
LENGTH_RATIO_MIN = 0.15
LENGTH_RATIO_MAX = 2.00

_CJK_RE = re.compile(r"[㐀-鿿豈-﫿]")
_HALFWIDTH_PUNCT = ",.?!:;"
_BRACKET_PAIRS = {"「": "」", "『": "』", "（": "）"}
_CLOSING_BRACKETS = {v: k for k, v in _BRACKET_PAIRS.items()}

_DOUBLE_BRACE_RE = re.compile(r"\{\{[^{}]+\}\}")
_SINGLE_BRACE_RE = re.compile(r"\{[^{}]+\}")
_NAMED_PRINTF_RE = re.compile(r"%\([^)]+\)[a-zA-Z]")
_PRINTF_RE = re.compile(r"%(?!%)[-+ 0#]*\d*(?:\.\d+)?[a-zA-Z]")
_HTML_TAG_RE = re.compile(r"<(/?)([A-Za-z][A-Za-z0-9]*)(?:\s[^>]*)?/?>")


@dataclass
class Entry:
    """One source/target translation pair."""

    id: str
    source: str
    target: str


@dataclass
class Issue:
    """A single problem found in one entry."""

    id: str
    type: str
    severity: str
    message: str
    source_excerpt: str
    target_excerpt: str

    def to_dict(self) -> dict[str, str]:
        """Return the issue as a plain dictionary."""
        return {
            "id": self.id,
            "type": self.type,
            "severity": self.severity,
            "message": self.message,
            "source_excerpt": self.source_excerpt,
            "target_excerpt": self.target_excerpt,
        }


@dataclass
class CheckResult:
    """Aggregate result of checking a batch of entries."""

    total_entries: int
    issues: list[Issue] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        """Number of error-severity issues."""
        return sum(1 for i in self.issues if i.severity == SEVERITY_ERROR)

    @property
    def warning_count(self) -> int:
        """Number of warning-severity issues."""
        return sum(1 for i in self.issues if i.severity == SEVERITY_WARNING)

    @property
    def has_errors(self) -> bool:
        """True when at least one error-severity issue exists."""
        return self.error_count > 0


def _excerpt(text: str) -> str:
    """Return a single-line excerpt of *text*, truncated if needed."""
    flat = " ".join(text.split())
    if len(flat) <= EXCERPT_LIMIT:
        return flat
    return flat[: EXCERPT_LIMIT - 1] + "…"


def _make_issue(entry: Entry, type_: str, severity: str, message: str) -> Issue:
    return Issue(
        id=entry.id,
        type=type_,
        severity=severity,
        message=message,
        source_excerpt=_excerpt(entry.source),
        target_excerpt=_excerpt(entry.target),
    )


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_entries(path: PathLike) -> list[Entry]:
    """Load translation entries from a CSV, TSV or JSON file.

    CSV/TSV files need a header row with ``source`` and ``target`` columns
    and may carry an optional ``id`` column.  JSON files must contain an
    array of objects with ``source``/``target`` keys and an optional
    ``id`` key.  Entries without an id are numbered from 1 in file order.

    Raises:
        ValueError: if the file format or required fields are invalid.
    """
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".json":
        return _load_json(file_path)
    if suffix in (".csv", ".tsv"):
        delimiter = "\t" if suffix == ".tsv" else ","
        return _load_delimited(file_path, delimiter)
    raise ValueError(
        f"Unsupported input format: {file_path.suffix!r} "
        "(expected .csv, .tsv or .json)"
    )


def _load_delimited(path: Path, delimiter: str) -> list[Entry]:
    entries: list[Entry] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: missing header row")
        fields = {name.strip() for name in reader.fieldnames if name}
        if "source" not in fields or "target" not in fields:
            raise ValueError(
                f"{path}: header must contain 'source' and 'target' columns"
            )
        for index, row in enumerate(reader, start=1):
            if row is None:
                continue
            row = {(k.strip() if k else k): v for k, v in row.items()}
            source = (row.get("source") or "")
            target = (row.get("target") or "")
            if not source.strip() and not target.strip():
                continue  # skip fully blank lines
            entry_id = (row.get("id") or "").strip() or str(index)
            entries.append(Entry(id=entry_id, source=source, target=target))
    return entries


def _load_json(path: Path) -> list[Entry]:
    with path.open("r", encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"{path}: JSON input must be an array of objects")
    entries: list[Entry] = []
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: item {index} is not an object")
        if "source" not in item or "target" not in item:
            raise ValueError(
                f"{path}: item {index} must have 'source' and 'target' keys"
            )
        raw_id = item.get("id")
        entry_id = str(index if raw_id is None or raw_id == "" else raw_id)
        entries.append(
            Entry(
                id=entry_id,
                source=str(item["source"] or ""),
                target=str(item["target"] or ""),
            )
        )
    return entries


def load_glossary(path: PathLike) -> dict[str, str]:
    """Load a glossary CSV with ``source_term``/``approved_target`` columns."""
    file_path = Path(path)
    glossary: dict[str, str] = {}
    with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{file_path}: missing header row")
        fields = {name.strip() for name in reader.fieldnames if name}
        if "source_term" not in fields or "approved_target" not in fields:
            raise ValueError(
                f"{file_path}: header must contain 'source_term' and "
                "'approved_target' columns"
            )
        for row in reader:
            row = {(k.strip() if k else k): v for k, v in row.items()}
            term = (row.get("source_term") or "").strip()
            approved = (row.get("approved_target") or "").strip()
            if term and approved:
                glossary[term] = approved
    return glossary


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def _is_pure_number_or_punctuation(text: str) -> bool:
    """True when *text* contains no letters at all (digits/punct only)."""
    return not any(char.isalpha() for char in text)


def extract_placeholders(text: str) -> Counter:
    """Extract placeholders and HTML tags from *text* as a multiset.

    Recognised forms: ``{{name}}``, ``{name}``, ``%(name)s``, ``%s`` /
    ``%d`` style printf tokens, and HTML tags (compared by tag name and
    open/close direction, ignoring attributes).  ``%%`` is an escaped
    percent sign and is ignored.
    """
    found: Counter = Counter()
    remaining = text

    for match in _DOUBLE_BRACE_RE.findall(remaining):
        found[match] += 1
    remaining = _DOUBLE_BRACE_RE.sub(" ", remaining)

    for match in _SINGLE_BRACE_RE.findall(remaining):
        found[match] += 1
    remaining = _SINGLE_BRACE_RE.sub(" ", remaining)

    for match in _NAMED_PRINTF_RE.findall(remaining):
        found[match] += 1
    remaining = _NAMED_PRINTF_RE.sub(" ", remaining)

    for match in _PRINTF_RE.findall(remaining):
        found[match] += 1
    remaining = _PRINTF_RE.sub(" ", remaining)

    for closing, name in _HTML_TAG_RE.findall(remaining):
        found[f"</{name.lower()}>" if closing else f"<{name.lower()}>"] += 1

    return found


def _term_in_source(term: str, source: str) -> bool:
    """Match glossary term; ASCII terms require word boundaries."""
    if term.isascii() and any(c.isalnum() for c in term):
        return re.search(r"(?<![A-Za-z0-9_])" + re.escape(term) +
                         r"(?![A-Za-z0-9_])", source) is not None
    return term in source


def _check_placeholders(entry: Entry) -> Optional[Issue]:
    source_tokens = extract_placeholders(entry.source)
    target_tokens = extract_placeholders(entry.target)
    if source_tokens == target_tokens:
        return None
    missing = sorted((source_tokens - target_tokens).elements())
    extra = sorted((target_tokens - source_tokens).elements())
    parts: list[str] = []
    if missing:
        parts.append("譯文缺少 " + "、".join(missing))
    if extra:
        parts.append("譯文多出 " + "、".join(extra))
    return _make_issue(
        entry,
        "placeholder_mismatch",
        SEVERITY_ERROR,
        "佔位符或 HTML 標籤不一致：" + "；".join(parts),
    )


def _check_punctuation(entry: Entry) -> Optional[Issue]:
    target = entry.target
    problems: list[str] = []

    halfwidth: list[str] = []
    for index, char in enumerate(target):
        if char not in _HALFWIDTH_PUNCT:
            continue
        before = target[index - 1] if index > 0 else ""
        after = target[index + 1] if index + 1 < len(target) else ""
        if _CJK_RE.match(before) or _CJK_RE.match(after):
            halfwidth.append(char)
    if halfwidth:
        unique = " ".join(sorted(set(halfwidth)))
        problems.append(f"中文字旁出現半形標點（{unique}），應改用全形標點")

    stack: list[str] = []
    balanced = True
    for char in target:
        if char in _BRACKET_PAIRS:
            stack.append(char)
        elif char in _CLOSING_BRACKETS:
            if not stack or stack[-1] != _CLOSING_BRACKETS[char]:
                balanced = False
                break
            stack.pop()
    if stack:
        balanced = False
    if not balanced:
        problems.append("「」『』（）括號不成對")

    if not problems:
        return None
    return _make_issue(
        entry, "punctuation", SEVERITY_WARNING, "；".join(problems)
    )


def _check_simplified(entry: Entry) -> Optional[Issue]:
    found: list[str] = []
    for char in entry.target:
        if char in SIMPLIFIED_TO_TRADITIONAL and char not in found:
            found.append(char)
    if not found:
        return None
    suggestions = "、".join(
        f"{char}→{SIMPLIFIED_TO_TRADITIONAL[char]}" for char in found
    )
    return _make_issue(
        entry,
        "simplified_chars",
        SEVERITY_ERROR,
        f"譯文含簡體專用字：{suggestions}",
    )


def _check_length_ratio(
    entry: Entry, lang: str = DEFAULT_LANGUAGE
) -> Optional[Issue]:
    source_len = len(entry.source.strip())
    target_len = len(entry.target.strip())
    if source_len == 0:
        return None
    ratio = target_len / source_len
    min_ratio, max_ratio = LENGTH_RATIO_BY_LANGUAGE.get(
        lang, (LENGTH_RATIO_MIN, LENGTH_RATIO_MAX)
    )
    if min_ratio <= ratio <= max_ratio:
        return None
    return _make_issue(
        entry,
        "length_ratio",
        SEVERITY_WARNING,
        f"譯文長度為原文的 {ratio:.0%}，"
        f"超出 {min_ratio:.0%}–{max_ratio:.0%} 的合理範圍",
    )


def _check_glossary(
    entry: Entry, glossary: Mapping[str, str]
) -> list[Issue]:
    issues: list[Issue] = []
    for source_term, approved in glossary.items():
        if _term_in_source(source_term, entry.source) and approved not in entry.target:
            issues.append(
                _make_issue(
                    entry,
                    "term_inconsistency",
                    SEVERITY_WARNING,
                    f"原文含術語「{source_term}」，"
                    f"譯文未使用核定譯法「{approved}」",
                )
            )
    return issues


def _check_duplicate_sources(entries: Sequence[Entry]) -> list[Issue]:
    by_source: dict[str, list[Entry]] = defaultdict(list)
    for entry in entries:
        by_source[entry.source.strip()].append(entry)
    issues: list[Issue] = []
    for group in by_source.values():
        targets = {entry.target.strip() for entry in group}
        if len(group) > 1 and len(targets) > 1:
            for entry in group:
                issues.append(
                    _make_issue(
                        entry,
                        "term_inconsistency",
                        SEVERITY_WARNING,
                        "相同原文出現不同譯法，請統一譯文",
                    )
                )
    return issues


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def check_entries(
    entries: Iterable[Entry],
    glossary: Optional[Mapping[str, str]] = None,
    lang: str = DEFAULT_LANGUAGE,
) -> CheckResult:
    """Run all checks over *entries* and return a :class:`CheckResult`.

    ``lang`` selects the target language for language-specific checks;
    the default ``zh-TW`` preserves the original behaviour.
    """
    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported language: {lang!r} "
            f"(expected one of {', '.join(SUPPORTED_LANGUAGES)})"
        )
    entry_list = list(entries)
    issues: list[Issue] = []

    seen_ids: set[str] = set()
    for entry in entry_list:
        if entry.id in seen_ids:
            issues.append(_make_issue(entry, "duplicate_id", SEVERITY_WARNING,
                                      f"id「{entry.id}」重複出現"))
        seen_ids.add(entry.id)

    for entry in entry_list:
        if not entry.target.strip():
            issues.append(
                _make_issue(
                    entry,
                    "missing_translation",
                    SEVERITY_ERROR,
                    "譯文空白，尚未翻譯",
                )
            )
            continue  # further checks would only add noise

        if (
            entry.target.strip() == entry.source.strip()
            and not _is_pure_number_or_punctuation(entry.source)
        ):
            issues.append(
                _make_issue(
                    entry,
                    "untranslated",
                    SEVERITY_WARNING,
                    "譯文與原文相同，可能尚未翻譯",
                )
            )

        candidates: list[Optional[Issue]] = [_check_placeholders(entry)]
        if lang == "zh-TW":
            # Original zh-TW rules, unchanged for backward compatibility.
            candidates.append(_check_punctuation(entry))
            candidates.append(_check_simplified(entry))
        candidates.append(_check_length_ratio(entry, lang))
        for issue in candidates:
            if issue is not None:
                issues.append(issue)

        for type_, severity, message in check_language(entry, lang):
            issues.append(_make_issue(entry, type_, severity, message))

        if glossary:
            issues.extend(_check_glossary(entry, glossary))

    issues.extend(_check_duplicate_sources(entry_list))
    for entry, type_, severity, message in check_language_batch(entry_list, lang):
        issues.append(_make_issue(entry, type_, severity, message))
    return CheckResult(total_entries=len(entry_list), issues=issues)
