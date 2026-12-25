"""Unit tests for zh_tw_checker (standard-library unittest only)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from zh_tw_checker import (  # noqa: E402
    Entry,
    check_entries,
    extract_placeholders,
    load_entries,
    load_glossary,
    render_html,
    render_markdown,
)
from zh_tw_checker.__main__ import main  # noqa: E402
from zh_tw_checker.simplified import SIMPLIFIED_TO_TRADITIONAL  # noqa: E402


def types_of(result):
    return [issue.type for issue in result.issues]


class TestChecks(unittest.TestCase):
    def test_missing_translation_is_error(self):
        result = check_entries([Entry("1", "Hello", "  ")])
        self.assertEqual(types_of(result), ["missing_translation"])
        self.assertTrue(result.has_errors)

    def test_untranslated_warning(self):
        result = check_entries([Entry("1", "Settings", "Settings")])
        self.assertIn("untranslated", types_of(result))

    def test_untranslated_exempts_numbers_and_punctuation(self):
        result = check_entries([Entry("1", "2026", "2026"),
                                Entry("2", "...", "...")])
        self.assertNotIn("untranslated", types_of(result))

    def test_placeholder_mismatch_braces(self):
        result = check_entries(
            [Entry("1", "Hello {name}", "你好")]
        )
        self.assertIn("placeholder_mismatch", types_of(result))

    def test_placeholder_mismatch_printf_and_html(self):
        result = check_entries(
            [Entry("1", "<b>%s</b> files", "<b>檔案</b>"),
             Entry("2", "%(count)d items", "%(count)d 個項目")]
        )
        mismatches = [i for i in result.issues
                      if i.type == "placeholder_mismatch"]
        self.assertEqual([i.id for i in mismatches], ["1"])

    def test_placeholder_multiset_counts_duplicates(self):
        self.assertEqual(
            extract_placeholders("{a} {a} {{b}} %%"),
            extract_placeholders("{{b}} {a} {a}"),
        )

    def test_punctuation_halfwidth_next_to_chinese(self):
        result = check_entries([Entry("1", "Hello, world", "你好,世界")])
        self.assertIn("punctuation", types_of(result))

    def test_punctuation_fullwidth_is_fine(self):
        result = check_entries([Entry("1", "Hello, world", "你好，世界")])
        self.assertNotIn("punctuation", types_of(result))

    def test_punctuation_unbalanced_brackets(self):
        result = check_entries([Entry("1", "Note", "注意「事項")])
        self.assertIn("punctuation", types_of(result))

    def test_simplified_chars_is_error(self):
        result = check_entries(
            [Entry("1", "I love my country", "我爱我的国家")]
        )
        issues = [i for i in result.issues if i.type == "simplified_chars"]
        self.assertEqual(len(issues), 1)
        self.assertIn("爱→愛", issues[0].message)
        self.assertIn("国→國", issues[0].message)

    def test_simplified_table_has_at_least_200_entries(self):
        self.assertGreaterEqual(len(SIMPLIFIED_TO_TRADITIONAL), 200)

    def test_term_inconsistency_glossary(self):
        result = check_entries(
            [Entry("1", "Open the file", "開啟檔案"),
             Entry("2", "Save the file", "儲存文件")],
            glossary={"file": "檔案"},
        )
        issues = [i for i in result.issues
                  if i.type == "term_inconsistency"]
        self.assertEqual([i.id for i in issues], ["2"])

    def test_term_inconsistency_same_source_different_target(self):
        result = check_entries(
            [Entry("1", "Save", "儲存"), Entry("2", "Save", "保存")]
        )
        issues = [i for i in result.issues
                  if i.type == "term_inconsistency"]
        self.assertEqual({i.id for i in issues}, {"1", "2"})

    def test_length_ratio_too_short_and_too_long(self):
        result = check_entries(
            [Entry("1", "This is a fairly long source sentence.", "好"),
             Entry("2", "Hi", "這是一段非常非常長的譯文內容喔")]
        )
        issues = [i for i in result.issues if i.type == "length_ratio"]
        self.assertEqual({i.id for i in issues}, {"1", "2"})

    def test_clean_entry_has_no_issues(self):
        result = check_entries(
            [Entry("1", "Welcome, {name}!", "歡迎，{name}！")]
        )
        self.assertEqual(result.issues, [])


class TestLoadingAndReports(unittest.TestCase):
    def _write(self, name, content):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_load_csv_tsv_json(self):
        csv_path = self._write(
            "a.csv", "id,source,target\nx1,Hello,你好\n,Bye,再見\n"
        )
        entries = load_entries(csv_path)
        self.assertEqual([e.id for e in entries], ["x1", "2"])

        tsv_path = self._write("a.tsv", "source\ttarget\nHello\t你好\n")
        self.assertEqual(load_entries(tsv_path)[0].target, "你好")

        json_path = self._write(
            "a.json",
            json.dumps([{"id": "j1", "source": "Hello", "target": "你好"}],
                       ensure_ascii=False),
        )
        self.assertEqual(load_entries(json_path)[0].id, "j1")

    def test_load_glossary(self):
        path = self._write(
            "g.csv", "source_term,approved_target\nfile,檔案\n"
        )
        self.assertEqual(load_glossary(path), {"file": "檔案"})

    def test_reports_contain_stats_and_issues(self):
        result = check_entries([Entry("1", "Hello", "")])
        md = render_markdown(result)
        self.assertIn("missing_translation", md)
        self.assertIn("error 1", md)
        html = render_html(result)
        self.assertIn("<html", html)
        self.assertIn("missing_translation", html)

    def test_cli_exit_codes(self):
        bad = self._write("bad.csv", "source,target\nHello,\n")
        good = self._write("good.csv", "source,target\nHello,你好\n")
        out = bad.parent / "report.md"
        self.assertEqual(main([str(bad), "--output", str(out)]), 1)
        self.assertTrue(out.exists())
        self.assertEqual(main([str(good), "--output", str(out)]), 0)



class TestReviewFixes(unittest.TestCase):

    def test_valid_traditional_chars_not_flagged(self):
        result = check_entries([Entry("1", "At 1am", "丑時，人云亦云，拮据")])
        self.assertNotIn("simplified_chars", {i.type for i in result.issues})

    def test_glossary_word_boundary(self):
        result = check_entries(
            [Entry("1", "Edit your profile", "編輯個人資料")],
            glossary={"file": "檔案"})
        self.assertNotIn("term_inconsistency", {i.type for i in result.issues})

    def test_header_whitespace(self):
        import tempfile, pathlib
        from zh_tw_checker.checker import load_entries
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "x.csv"
            f.write_text("id, source, target\n1, Hello, 你好\n", encoding="utf-8")
            entries = load_entries(f)
        self.assertEqual(entries[0].target.strip(), "你好")

    def test_duplicate_id_warns(self):
        result = check_entries([Entry("1", "Hello", "你好"),
                                Entry("1", "World", "世界")])
        self.assertIn("duplicate_id", {i.type for i in result.issues})

    def test_printf_width_precision(self):
        result = check_entries([Entry("1", "Value %.2f", "數值")])
        self.assertIn("placeholder_mismatch", {i.type for i in result.issues})


if __name__ == "__main__":
    unittest.main()
