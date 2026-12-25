"""Language-specific checks for the supported target languages.

Generic checks (missing/untranslated/placeholder/term/length/duplicate id)
live in :mod:`zh_tw_checker.checker` and are shared by every language.
This module adds the per-language rules selected with ``--lang``:

- ``zh-TW`` (default): Simplified-only characters, CJK punctuation.
- ``zh-CN``: Traditional-only characters.
- ``ja``: half-width katakana, Simplified-only characters (excluding
  common Japanese shinjitai), half-width punctuation next to Japanese.
- ``ko``: half-width punctuation next to Hangul, Simplified-only chars.
- ``en``: US/UK spelling mixing.
- ``pt``: common words missing their diacritics.
- ``id``: characters that do not occur in Indonesian orthography.
- ``fil``: ``ñ`` written decomposed or missing in common loanwords,
  abnormal non-Latin characters.
- ``vi``: combining vs precomposed tone marks, suspicious toneless text.
- ``hi``: abnormal Latin-letter ratio in Devanagari text.

All rules are deliberately conservative to avoid false positives.
Messages are in Traditional Chinese, matching the rest of the tool.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional

from .simplified import SIMPLIFIED_TO_TRADITIONAL

SUPPORTED_LANGUAGES = (
    "zh-TW", "en", "hi", "vi", "id", "fil", "ko", "zh-CN", "ja", "pt",
)
DEFAULT_LANGUAGE = "zh-TW"

# (min_ratio, max_ratio) of target length to source length, per language.
# CJK targets are naturally much shorter than alphabetic sources.
LENGTH_RATIO_BY_LANGUAGE: dict[str, tuple[float, float]] = {
    "zh-TW": (0.15, 2.00),
    "zh-CN": (0.15, 2.00),
    "ja": (0.15, 2.00),
    "ko": (0.15, 2.00),
    "en": (0.30, 3.00),
    "hi": (0.30, 3.00),
    "vi": (0.30, 3.00),
    "id": (0.30, 3.00),
    "fil": (0.30, 3.00),
    "pt": (0.30, 3.00),
}

# Traditional-only character -> Simplified equivalent, derived by inverting
# the Simplified table.  Only unambiguous pairs are present because the
# source table itself only contains unambiguous pairs.
TRADITIONAL_TO_SIMPLIFIED: dict[str, str] = {
    traditional: simplified
    for simplified, traditional in SIMPLIFIED_TO_TRADITIONAL.items()
}

# Simplified-looking characters that are standard Japanese shinjitai/joyo
# kanji and must not be flagged in Japanese text.
# Note: CN-only simplified forms whose Japanese equivalents use different
# codepoints (e.g. 关 vs 関, 权 vs 権, 译 vs 訳, 读 vs 読) are NOT listed.
_JAPANESE_SHINJITAI = set(
    "国学会写医乱体担数断旧楼没湿点触"
    "与号将当来机状猪猫税脚静黄"
    "仏変弁宝豊様揺頼歴恋労湾桜沢浜仮覚観帰偽拠峡強恐暁区勲径恵掲渓継"
    "蛍芸倹圏献県厳戸効広鉱黒砕斎参残児辞実舎寿渋獣縦称寝図粋髄声摂専戦"
    "浅潜繊増総臓続堕滞滝沢痴昼虫徴懲届徳悩覇廃麦発姫払余謡猟涙塁礼励戻"
    "霊錬楼"
)

_HALFWIDTH_PUNCT = ",.?!:;"
_HALFWIDTH_KATAKANA_RE = re.compile(r"[ｦ-ﾟ]")
_JAPANESE_RE = re.compile(r"[぀-ヿ一-鿿]")
_HANGUL_RE = re.compile(r"[가-힣ᄀ-ᇿ㄰-㆏]")
_DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿĀ-ỹ]+")

# (US spelling, UK spelling) pairs for the English consistency check.
# Excludes pairs that legitimately coexist in UK English (license/licence,
# practice/practise noun vs verb, and check/cheque).
_EN_SPELLING_PAIRS = [
    ("color", "colour"), ("colors", "colours"),
    ("organize", "organise"), ("organized", "organised"),
    ("center", "centre"), ("behavior", "behaviour"),
    ("favorite", "favourite"), ("traveled", "travelled"),
    ("program", "programme"), ("gray", "grey"),
    ("realize", "realise"), ("recognize", "recognise"),
    ("minimize", "minimise"), ("maximize", "maximise"),
    ("utilize", "utilise"), ("analyze", "analyse"),
    ("defense", "defence"), ("offense", "offence"),
    ("mom", "mum"),
]

# Portuguese words that are almost always written with diacritics.
_PT_MISSING_DIACRITICS = {
    "nao": "não", "voce": "você", "voces": "vocês",
    "tambem": "também", "portugues": "português",
    "coracao": "coração", "atencao": "atenção",
    "informacao": "informação", "opcao": "opção",
    "funcao": "função", "musica": "música",
    "numero": "número", "pagina": "página",
    "facil": "fácil", "dificil": "difícil",
    "possivel": "possível", "historia": "história",
    "memoria": "memória", "vitoria": "vitória",
    "familia": "família", "agua": "água",
}

# Filipino/Spanish loanwords normally written with ñ.
# Excludes nina/nino to avoid false positives on common given names.
_FIL_N_TILDE_WORDS = {
    "senor": "señor", "senora": "señora", "senorita": "señorita",
    "pinata": "piñata", "manana": "mañana", "espanol": "español",
}

# Toneless Vietnamese function words; several together in a long,
# diacritic-free sentence strongly suggest missing tone marks.
_VI_TONELESS_MARKERS = {
    "khong", "duoc", "nguoi", "tieng", "viet", "cam", "xin", "chao",
    "cua", "trong", "mot", "nhung", "khi", "se", "da", "la", "va",
    "cho", "voi", "nay", "do", "rat", "nhieu", "lam", "the", "nao",
}

# Characters that do not occur in standard Indonesian orthography.
_ID_FOREIGN_CHARS = set("ãõçñÃÕÇÑ")


def _halfwidth_punct_next_to(text: str, script_re: re.Pattern) -> list[str]:
    found: list[str] = []
    for index, char in enumerate(text):
        if char not in _HALFWIDTH_PUNCT:
            continue
        before = text[index - 1] if index > 0 else ""
        after = text[index + 1] if index + 1 < len(text) else ""
        if script_re.match(before) or script_re.match(after):
            found.append(char)
    return found


def _simplified_chars_in(text: str, exclude: Iterable[str] = ()) -> list[str]:
    excluded = set(exclude)
    found: list[str] = []
    for char in text:
        if (
            char in SIMPLIFIED_TO_TRADITIONAL
            and char not in excluded
            and char not in found
        ):
            found.append(char)
    return found


def check_language(entry, lang: str) -> list[tuple[str, str, str]]:
    """Return ``(type, severity, message)`` language-specific issues.

    ``entry`` is a :class:`zh_tw_checker.checker.Entry`.  The zh-TW rules
    (Simplified characters and CJK punctuation) are handled by the generic
    checker for backward compatibility and are not repeated here.
    """
    target = entry.target
    issues: list[tuple[str, str, str]] = []

    if lang == "ja":
        halfwidth = sorted(set(_HALFWIDTH_KATAKANA_RE.findall(target)))
        if halfwidth:
            issues.append((
                "halfwidth_katakana", "error",
                "譯文含半形片假名：" + "".join(halfwidth)
                + "，應改用全形片假名",
            ))
        simplified = _simplified_chars_in(target, _JAPANESE_SHINJITAI)
        if simplified:
            suggestions = "、".join(
                f"{c}→{SIMPLIFIED_TO_TRADITIONAL[c]}" for c in simplified
            )
            issues.append((
                "simplified_chars", "error",
                f"日文譯文混入簡體專用字：{suggestions}",
            ))
        punct = _halfwidth_punct_next_to(target, _JAPANESE_RE)
        if punct:
            issues.append((
                "punctuation", "warning",
                "日文字旁出現半形標點（"
                + " ".join(sorted(set(punct))) + "），應改用全形標點",
            ))

    elif lang == "ko":
        punct = _halfwidth_punct_next_to(target, _HANGUL_RE)
        if punct:
            issues.append((
                "punctuation", "warning",
                "韓文字旁出現半形標點（"
                + " ".join(sorted(set(punct))) + "），應改用全形標點",
            ))
        simplified = _simplified_chars_in(target)
        if simplified:
            suggestions = "、".join(
                f"{c}→{SIMPLIFIED_TO_TRADITIONAL[c]}" for c in simplified
            )
            issues.append((
                "simplified_chars", "warning",
                f"韓文譯文混入簡體專用字：{suggestions}",
            ))

    elif lang == "zh-CN":
        traditional: list[str] = []
        for char in target:
            if char in TRADITIONAL_TO_SIMPLIFIED and char not in traditional:
                traditional.append(char)
        if traditional:
            suggestions = "、".join(
                f"{c}→{TRADITIONAL_TO_SIMPLIFIED[c]}" for c in traditional
            )
            issues.append((
                "traditional_chars", "error",
                f"簡體譯文含繁體專用字：{suggestions}",
            ))

    elif lang == "fil":
        if "ñ" in target or "Ñ" in target:
            issues.append((
                "n_tilde", "warning",
                "ñ 使用了組合字元（n + 組合波浪號），建議改用預組字元 ñ",
            ))
        words = {w.lower() for w in _WORD_RE.findall(target)}
        missing = sorted(words & _FIL_N_TILDE_WORDS.keys())
        if missing:
            suggestions = "、".join(
                f"{w}→{_FIL_N_TILDE_WORDS[w]}" for w in missing
            )
            issues.append((
                "n_tilde", "warning",
                f"常見借詞可能缺少 ñ：{suggestions}",
            ))
        abnormal = sorted({
            char for char in target
            if ord(char) > 0x24F and not char.isspace()
            and unicodedata.category(char)[0] in "LM"
        })
        if abnormal:
            issues.append((
                "abnormal_characters", "warning",
                "譯文含非拉丁字母的異常字元：" + "".join(abnormal),
            ))

    elif lang == "vi":
        if any(unicodedata.combining(char) for char in target):
            issues.append((
                "tone_marks", "warning",
                "譯文含組合式聲調符號，與預組字元混用可能造成不一致，"
                "建議統一為 NFC 預組字元",
            ))
        words = [w.lower() for w in _WORD_RE.findall(target)]
        has_diacritics = any(
            ord(char) > 127 and unicodedata.category(char)[0] in "LM"
            for char in target
        )
        markers = [w for w in words if w in _VI_TONELESS_MARKERS]
        if len(words) >= 8 and not has_diacritics and len(markers) >= 3:
            issues.append((
                "tone_marks", "warning",
                "長句完全沒有聲調符號且含多個常見越南語詞，"
                "可能遺漏聲調符號",
            ))

    elif lang == "hi":
        devanagari = len(_DEVANAGARI_RE.findall(target))
        latin = len(_LATIN_RE.findall(target))
        if latin >= 20 and devanagari == 0:
            issues.append((
                "script_ratio", "warning",
                "印地語譯文完全沒有天城文字元，疑似未翻譯或貼錯語言",
            ))
        elif devanagari > 0 and latin > devanagari:
            issues.append((
                "script_ratio", "warning",
                "印地語譯文拉丁字母比例異常偏高，請確認是否混入未翻譯文字",
            ))

    elif lang == "pt":
        words = {w.lower() for w in _WORD_RE.findall(target)}
        missing = sorted(words & _PT_MISSING_DIACRITICS.keys())
        if missing:
            suggestions = "、".join(
                f"{w}→{_PT_MISSING_DIACRITICS[w]}" for w in missing
            )
            issues.append((
                "missing_diacritics", "warning",
                f"常見葡萄牙語詞可能缺少變音符號：{suggestions}",
            ))

    elif lang == "id":
        foreign = sorted({c for c in target if c in _ID_FOREIGN_CHARS})
        if foreign:
            issues.append((
                "abnormal_characters", "warning",
                "譯文含印尼語正字法不使用的字元：" + "".join(foreign)
                + "，請確認是否混入其他語言",
            ))

    return issues


def check_language_batch(entries, lang: str) -> list[tuple[object, str, str, str]]:
    """Batch-level language checks.

    Returns ``(entry, type, severity, message)`` tuples.  Currently this
    covers English US/UK spelling mixing across the whole batch.
    """
    issues: list[tuple[object, str, str, str]] = []
    if lang != "en":
        return issues

    entry_list = list(entries)
    us_entries: dict[str, list] = {}
    uk_entries: dict[str, list] = {}
    for entry in entry_list:
        words = {w.lower() for w in _WORD_RE.findall(entry.target)}
        for us, uk in _EN_SPELLING_PAIRS:
            if us in words:
                us_entries.setdefault(us, []).append(entry)
            if uk in words:
                uk_entries.setdefault(uk, []).append(entry)

    if us_entries and uk_entries:
        flagged: set[int] = set()
        for group in (us_entries, uk_entries):
            for entries_for_word in group.values():
                for entry in entries_for_word:
                    if id(entry) in flagged:
                        continue
                    flagged.add(id(entry))
                    issues.append((
                        entry, "spelling_consistency", "warning",
                        "英文譯文混用美式與英式拼字，請統一拼字風格",
                    ))
    return issues
