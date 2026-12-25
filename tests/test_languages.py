"""Tests for the multilingual (--lang) checks.

Each new language gets at least two tests: one that triggers its
language-specific check and one clean entry that passes.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from zh_tw_checker import Entry, check_entries  # noqa: E402
from zh_tw_checker.languages import TRADITIONAL_TO_SIMPLIFIED  # noqa: E402


def types_of(result):
    return [issue.type for issue in result.issues]


class TestJapanese(unittest.TestCase):
    def test_halfwidth_katakana_is_error(self):
        result = check_entries(
            [Entry("1", "Settings", "ｾｯﾃｨﾝｸﾞ")], lang="ja"
        )
        self.assertIn("halfwidth_katakana", types_of(result))
        self.assertTrue(result.has_errors)

    def test_simplified_char_flagged_but_shinjitai_ok(self):
        bad = check_entries([Entry("1", "Love", "爱")], lang="ja")
        self.assertIn("simplified_chars", types_of(bad))
        # 国/学 are standard Japanese shinjitai and must not be flagged.
        good = check_entries(
            [Entry("1", "School", "学校の国語")], lang="ja"
        )
        self.assertNotIn("simplified_chars", types_of(good))

    def test_clean_japanese_passes(self):
        result = check_entries(
            [Entry("1", "Welcome!", "ようこそ！")], lang="ja"
        )
        self.assertEqual(result.issues, [])

    def test_ja_standard_joyo_kanji_not_flagged_and_cn_only_flagged(self):
        good = check_entries(
            [Entry("1", "Static", "与号将当来机状猪猫税脚静黄")], lang="ja"
        )
        self.assertNotIn("simplified_chars", types_of(good))
        bad = check_entries([Entry("1", "Relation", "关系读译")], lang="ja")
        self.assertIn("simplified_chars", types_of(bad))

    def test_ja_halfwidth_voiced_marks_flagged(self):
        result = check_entries([Entry("1", "Go", "ﾞﾟ")], lang="ja")
        self.assertIn("halfwidth_katakana", types_of(result))


class TestKorean(unittest.TestCase):
    def test_halfwidth_punct_and_simplified_warn(self):
        result = check_entries(
            [Entry("1", "Hello, love", "안녕,爱")], lang="ko"
        )
        self.assertIn("punctuation", types_of(result))
        self.assertIn("simplified_chars", types_of(result))

    def test_clean_korean_passes(self):
        result = check_entries(
            [Entry("1", "Welcome!", "환영합니다！")], lang="ko"
        )
        self.assertEqual(result.issues, [])


class TestSimplifiedChinese(unittest.TestCase):
    def test_traditional_chars_is_error(self):
        result = check_entries(
            [Entry("1", "I love my country", "我愛我的國家")], lang="zh-CN"
        )
        self.assertIn("traditional_chars", types_of(result))
        self.assertTrue(result.has_errors)

    def test_traditional_table_has_at_least_200_entries(self):
        self.assertGreaterEqual(len(TRADITIONAL_TO_SIMPLIFIED), 200)

    def test_clean_simplified_passes(self):
        result = check_entries(
            [Entry("1", "Welcome!", "欢迎！")], lang="zh-CN"
        )
        self.assertEqual(result.issues, [])


class TestFilipino(unittest.TestCase):
    def test_missing_n_tilde_warns(self):
        result = check_entries(
            [Entry("1", "Good morning, sir", "Magandang umaga, senor")],
            lang="fil",
        )
        self.assertIn("n_tilde", types_of(result))

    def test_abnormal_characters_warn(self):
        result = check_entries(
            [Entry("1", "Hello", "Kumusta 世界")], lang="fil"
        )
        self.assertIn("abnormal_characters", types_of(result))

    def test_clean_filipino_passes(self):
        result = check_entries(
            [Entry("1", "Good morning, sir", "Magandang umaga, señor")],
            lang="fil",
        )
        self.assertEqual(result.issues, [])

    def test_fil_common_names_nina_nino_not_flagged(self):
        result = check_entries(
            [Entry("1", "Hello Nina and Nino", "Kumusta Nina at Nino")],
            lang="fil",
        )
        self.assertNotIn("n_tilde", types_of(result))


class TestVietnamese(unittest.TestCase):
    def test_combining_tone_marks_warn(self):
        # "tiếng" written with combining marks instead of precomposed.
        result = check_entries(
            [Entry("1", "Vietnamese", "tie\u0302\u0301ng Vie\u0302\u0323t")],
            lang="vi",
        )
        self.assertIn("tone_marks", types_of(result))

    def test_toneless_long_sentence_warns(self):
        result = check_entries(
            [Entry(
                "1",
                "I do not know what to do in this situation at all",
                "toi khong biet phai lam the nao trong tinh huong nay",
            )],
            lang="vi",
        )
        self.assertIn("tone_marks", types_of(result))

    def test_clean_vietnamese_passes(self):
        result = check_entries(
            [Entry("1", "Welcome!", "Chào mừng bạn!")], lang="vi"
        )
        self.assertEqual(result.issues, [])

    def test_vi_curly_quote_does_not_bypass_toneless_check(self):
        result = check_entries(
            [Entry(
                "1",
                "I do not know what to do in this situation at all",
                "toi khong biet phai lam the nao trong tinh huong nay’",
            )],
            lang="vi",
        )
        self.assertIn("tone_marks", types_of(result))


class TestHindi(unittest.TestCase):
    def test_latin_only_warns(self):
        result = check_entries(
            [Entry("1", "Welcome to the game", "Welcome to the game friend")],
            lang="hi",
        )
        self.assertIn("script_ratio", types_of(result))

    def test_clean_hindi_passes(self):
        result = check_entries(
            [Entry("1", "Welcome!", "स्वागत है!")], lang="hi"
        )
        self.assertEqual(result.issues, [])


class TestEnglish(unittest.TestCase):
    def test_us_uk_mixing_warns(self):
        result = check_entries(
            [Entry("1", "Color settings", "Pick a color"),
             Entry("2", "Colour settings", "Pick a colour")],
            lang="en",
        )
        self.assertIn("spelling_consistency", types_of(result))

    def test_consistent_spelling_passes(self):
        result = check_entries(
            [Entry("1", "Color settings", "Pick a color")], lang="en"
        )
        self.assertEqual(result.issues, [])

    def test_uk_noun_verb_and_check_do_not_warn(self):
        result = check_entries(
            [Entry("1", "Licence", "Driver licence to license a car"),
             Entry("2", "Practice", "Best practice is to practise daily"),
             Entry("3", "Check", "Check your bank cheque")],
            lang="en",
        )
        self.assertNotIn("spelling_consistency", types_of(result))


class TestPortuguese(unittest.TestCase):
    def test_missing_diacritics_warn(self):
        result = check_entries(
            [Entry("1", "You cannot do that", "Voce nao pode fazer isso")],
            lang="pt",
        )
        self.assertIn("missing_diacritics", types_of(result))

    def test_clean_portuguese_passes(self):
        result = check_entries(
            [Entry("1", "You cannot do that", "Você não pode fazer isso")],
            lang="pt",
        )
        self.assertEqual(result.issues, [])


class TestIndonesian(unittest.TestCase):
    def test_foreign_characters_warn(self):
        result = check_entries(
            [Entry("1", "Thank you very much", "Terima kasih señor")],
            lang="id",
        )
        self.assertIn("abnormal_characters", types_of(result))

    def test_clean_indonesian_passes(self):
        result = check_entries(
            [Entry("1", "Thank you very much", "Terima kasih banyak")],
            lang="id",
        )
        self.assertEqual(result.issues, [])


class TestLanguageSelection(unittest.TestCase):
    def test_default_is_zh_tw(self):
        result = check_entries([Entry("1", "Love", "爱")])
        self.assertIn("simplified_chars", types_of(result))

    def test_unsupported_language_raises(self):
        with self.assertRaises(ValueError):
            check_entries([Entry("1", "Hello", "Bonjour")], lang="fr")

    def test_generic_checks_apply_to_all_languages(self):
        result = check_entries(
            [Entry("1", "Hello {name}", "こんにちは")], lang="ja"
        )
        self.assertIn("placeholder_mismatch", types_of(result))


if __name__ == "__main__":
    unittest.main()
