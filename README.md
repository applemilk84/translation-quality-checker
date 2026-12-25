# zh-tw-translation-checker

A zero-dependency Python tool that checks translation quality for ten
target languages: Traditional Chinese (zh-TW, the default), English,
Hindi, Vietnamese, Indonesian, Filipino, Korean, Simplified Chinese
(zh-CN), Japanese and Portuguese. It reads source/target pairs from
CSV, TSV or JSON files and reports common problems: missing
translations, broken placeholders, script mix-ups (Simplified vs
Traditional characters, half-width katakana), half-width punctuation,
inconsistent terminology, and more.

- Pure Python 3.10+ standard library — no dependencies to install.
- Markdown or HTML reports with per-type and per-severity statistics.
- Exit code `1` when any error-severity issue is found, `0` otherwise,
  so it drops straight into CI pipelines.

## Usage

```bash
python -m zh_tw_checker input.csv
python -m zh_tw_checker input.csv --format html --output report.html
python -m zh_tw_checker input.json --glossary glossary.csv --output report.md
python -m zh_tw_checker input.csv --lang ja --output report-ja.md
```

| Option | Description |
| --- | --- |
| `input` | Input file: `.csv`, `.tsv` or `.json` |
| `--format md\|html` | Report format (default `md`) |
| `--output PATH` | Write the report to a file instead of stdout |
| `--glossary PATH` | Optional glossary CSV for terminology checks |
| `--lang LANG` | Target language: `zh-TW` (default), `en`, `hi`, `vi`, `id`, `fil`, `ko`, `zh-CN`, `ja`, `pt` |

### Input format

CSV/TSV files need a header row with `source` and `target` columns and
may include an optional `id` column:

```csv
id,source,target
welcome,"Welcome, {name}!","歡迎，{name}！"
bye,Goodbye,再見
```

JSON input is an array of objects with the same fields:

```json
[
  {"id": "welcome", "source": "Welcome, {name}!", "target": "歡迎，{name}！"},
  {"source": "Goodbye", "target": "再見"}
]
```

Entries without an `id` are numbered from 1 in file order.

### Glossary format

A CSV with `source_term` and `approved_target` columns:

```csv
source_term,approved_target
file,檔案
settings,設定
user,使用者
```

## Checks

Every issue reports the entry `id`, issue `type`, `severity`
(`error` or `warning`), a Traditional Chinese message, and excerpts of
the source and target.

| Type | Severity | What it catches |
| --- | --- | --- |
| `missing_translation` | error | Target is blank |
| `untranslated` | warning | Target is identical to source (pure numbers/punctuation exempt) |
| `placeholder_mismatch` | error | `{name}`, `{{name}}`, `%s`, `%d`, `%(name)s` or HTML tags differ between source and target (multiset comparison) |
| `punctuation` | warning | Half-width `, . ? ! : ;` next to a Chinese character, or unbalanced `「」『』（）` brackets |
| `simplified_chars` | error | Simplified-only characters in the target, with Traditional suggestions (built-in table of 370+ unambiguous characters) |
| `term_inconsistency` | warning | Source contains a glossary term but the target misses the approved translation; also flags identical sources translated in different ways |
| `length_ratio` | warning | Target length outside the per-language range (zh-TW/zh-CN/ja/ko: 15%–200%; en/hi/vi/id/fil/pt: 30%–300%) |
| `duplicate_id` | warning | The same entry id appears more than once |

### Language-specific checks

Selected with `--lang`. Generic checks above apply to every language;
the rules below are added per target language and are deliberately
conservative to avoid false positives. Report messages stay in
Traditional Chinese.

| Language | Type | Severity | What it catches |
| --- | --- | --- | --- |
| `zh-TW` | `simplified_chars`, `punctuation` | error / warning | Simplified-only characters (372-character table); half-width punctuation next to Chinese characters, unbalanced `「」『』（）` |
| `zh-CN` | `traditional_chars` | error | Traditional-only characters in Simplified text (372-character reverse table) |
| `ja` | `halfwidth_katakana` | error | Half-width katakana (ｱｲｳ…) mixed into Japanese text |
| `ja` | `simplified_chars` | error | Simplified-only characters, excluding common Japanese shinjitai (国, 学, 会, …) |
| `ja` / `ko` | `punctuation` | warning | Half-width `, . ? ! : ;` next to Japanese / Hangul characters |
| `ko` | `simplified_chars` | warning | Simplified-only characters mixed into Korean text |
| `en` | `spelling_consistency` | warning | US and UK spellings mixed in one batch (color/colour, organize/organise, …) |
| `pt` | `missing_diacritics` | warning | Common words missing diacritics (nao→não, voce→você, tambem→também, …) |
| `id` | `abnormal_characters` | warning | Characters outside Indonesian orthography (ã, õ, ç, ñ) |
| `fil` | `n_tilde` | warning | `ñ` written as combining character, or missing in common loanwords (senor→señor, nino→niño, …) |
| `fil` | `abnormal_characters` | warning | Non-Latin letters (e.g. CJK, Cyrillic) in Filipino text |
| `vi` | `tone_marks` | warning | Combining tone marks instead of precomposed characters; long toneless sentences with several Vietnamese function words |
| `hi` | `script_ratio` | warning | No Devanagari at all, or Latin letters outnumbering Devanagari |

## Example

The `examples/` folder contains a sample file with one deliberate
mistake of each kind, plus a small glossary:

```bash
python -m zh_tw_checker examples/sample.csv --glossary examples/glossary.csv
echo $?   # 1, because error-severity issues were found
```

Output (abridged):

```markdown
# 繁體中文翻譯品質檢查報告

- 檢查筆數：8
- 問題總數：7（error 3、warning 4）

## 依類型統計

| 類型 | 數量 |
| --- | ---: |
| missing_translation | 1 |
| untranslated | 1 |
| placeholder_mismatch | 1 |
| punctuation | 1 |
| simplified_chars | 1 |
| term_inconsistency | 1 |
| length_ratio | 1 |

## 問題清單

| id | 類型 | 嚴重程度 | 說明 | 原文節錄 | 譯文節錄 |
| --- | --- | --- | --- | --- | --- |
| missing1 | missing_translation | error | 譯文空白，尚未翻譯 | Please sign in to continue |  |
| simplified1 | simplified_chars | error | 譯文含簡體專用字：爱→愛、国→國 | I love my country | 我爱我的国家 |
| ... | ... | ... | ... | ... | ... |
```

## Running the tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
