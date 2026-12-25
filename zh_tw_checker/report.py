"""Markdown and HTML report rendering."""

from __future__ import annotations

import html
from collections import Counter

from .checker import CheckResult, Issue, SEVERITY_ERROR, SEVERITY_WARNING

_TYPE_ORDER = [
    "missing_translation",
    "untranslated",
    "placeholder_mismatch",
    "punctuation",
    "simplified_chars",
    "traditional_chars",
    "halfwidth_katakana",
    "term_inconsistency",
    "duplicate_id",
    "length_ratio",
    "spelling_consistency",
    "missing_diacritics",
    "abnormal_characters",
    "n_tilde",
    "tone_marks",
    "script_ratio",
]


def _counts_by_type(result: CheckResult) -> Counter:
    return Counter(issue.type for issue in result.issues)


def _ordered_types(result: CheckResult) -> list[str]:
    counts = _counts_by_type(result)
    known = [t for t in _TYPE_ORDER if counts.get(t)]
    extra = sorted(t for t in counts if t not in _TYPE_ORDER)
    return known + extra


def render_markdown(result: CheckResult) -> str:
    """Render *result* as a Markdown report."""
    counts = _counts_by_type(result)
    lines: list[str] = [
        "# 繁體中文翻譯品質檢查報告",
        "",
        f"- 檢查筆數：{result.total_entries}",
        f"- 問題總數：{len(result.issues)}"
        f"（error {result.error_count}、warning {result.warning_count}）",
        "",
        "## 依類型統計",
        "",
        "| 類型 | 數量 |",
        "| --- | ---: |",
    ]
    if result.issues:
        for type_ in _ordered_types(result):
            lines.append(f"| {type_} | {counts[type_]} |")
    else:
        lines.append("| （無問題） | 0 |")

    lines += ["", "## 問題清單", ""]
    if not result.issues:
        lines.append("未發現任何問題。")
    else:
        lines += [
            "| id | 類型 | 嚴重程度 | 說明 | 原文節錄 | 譯文節錄 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for issue in result.issues:
            lines.append(
                "| {id} | {type} | {severity} | {message} | "
                "{source} | {target} |".format(
                    id=_md_cell(issue.id),
                    type=_md_cell(issue.type),
                    severity=_md_cell(issue.severity),
                    message=_md_cell(issue.message),
                    source=_md_cell(issue.source_excerpt),
                    target=_md_cell(issue.target_excerpt),
                )
            )
    lines.append("")
    return "\n".join(lines)


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_html(result: CheckResult) -> str:
    """Render *result* as a standalone HTML report."""
    counts = _counts_by_type(result)
    esc = html.escape

    type_rows = "\n".join(
        f"<tr><td>{esc(type_)}</td><td>{counts[type_]}</td></tr>"
        for type_ in _ordered_types(result)
    ) or '<tr><td colspan="2">（無問題）</td></tr>'

    if result.issues:
        issue_rows = "\n".join(_html_issue_row(issue) for issue in result.issues)
        issue_table = (
            "<table>\n<thead><tr><th>id</th><th>類型</th><th>嚴重程度</th>"
            "<th>說明</th><th>原文節錄</th><th>譯文節錄</th></tr></thead>\n"
            f"<tbody>\n{issue_rows}\n</tbody>\n</table>"
        )
    else:
        issue_table = "<p>未發現任何問題。</p>"

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>繁體中文翻譯品質檢查報告</title>
<style>
body {{ font-family: sans-serif; margin: 2em; line-height: 1.6; }}
table {{ border-collapse: collapse; margin: 1em 0; }}
th, td {{ border: 1px solid #ccc; padding: 0.4em 0.8em; text-align: left; }}
th {{ background: #f0f0f0; }}
tr.error td.severity {{ color: #b00020; font-weight: bold; }}
tr.warning td.severity {{ color: #b26a00; font-weight: bold; }}
</style>
</head>
<body>
<h1>繁體中文翻譯品質檢查報告</h1>
<ul>
<li>檢查筆數：{result.total_entries}</li>
<li>問題總數：{len(result.issues)}（error {result.error_count}、warning {result.warning_count}）</li>
</ul>
<h2>依類型統計</h2>
<table>
<thead><tr><th>類型</th><th>數量</th></tr></thead>
<tbody>
{type_rows}
</tbody>
</table>
<h2>問題清單</h2>
{issue_table}
</body>
</html>
"""


def _html_issue_row(issue: Issue) -> str:
    esc = html.escape
    css = SEVERITY_ERROR if issue.severity == SEVERITY_ERROR else SEVERITY_WARNING
    return (
        f'<tr class="{css}">'
        f"<td>{esc(issue.id)}</td>"
        f"<td>{esc(issue.type)}</td>"
        f'<td class="severity">{esc(issue.severity)}</td>'
        f"<td>{esc(issue.message)}</td>"
        f"<td>{esc(issue.source_excerpt)}</td>"
        f"<td>{esc(issue.target_excerpt)}</td>"
        "</tr>"
    )
