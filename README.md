# zh-tw-translation-checker

A zero-dependency Python tool that checks Traditional Chinese (zh-TW)
translation quality. It reads source/target pairs from CSV, TSV or JSON
files and reports common problems: missing translations, leftover
Simplified Chinese characters, broken placeholders, half-width
punctuation, inconsistent terminology, and more.

- Pure Python 3.10+ standard library — no dependencies to install.
- Markdown or HTML reports with per-type and per-severity statistics.
- Exit code `1` when any error-severity issue is found, `0` otherwise,
  so it drops straight into CI pipelines.

## Usage

```bash
python -m zh_tw_checker input.csv
python -m zh_tw_checker input.csv --format html --output report.html
python -m zh_tw_checker input.json --glossary glossary.csv --output report.md
```

| Option | Description |
| --- | --- |
| `input` | Input file: `.csv`, `.tsv` or `.json` |
| `--format md\|html` | Report format (default `md`) |
| `--output PATH` | Write the report to a file instead of stdout |
| `--glossary PATH` | Optional glossary CSV for terminology checks |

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
| `length_ratio` | warning | Target length below 30% or above 300% of the source length |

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
- 問題總數：9（error 3、warning 6）

## 依類型統計

| 類型 | 數量 |
| --- | ---: |
| missing_translation | 1 |
| untranslated | 1 |
| placeholder_mismatch | 1 |
| punctuation | 1 |
| simplified_chars | 1 |
| term_inconsistency | 1 |
| length_ratio | 3 |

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
