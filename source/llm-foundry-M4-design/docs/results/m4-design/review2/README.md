# Second review: checks

Reanalysis of the existing probe rows, no training. The findings are in
[`M4-REVIEW-2.md`](../../../M4-REVIEW-2.md) and [`M4-PHRASE-LEARNING.md`](../../../M4-PHRASE-LEARNING.md).

| script | checks | output |
|---|---|---|
| `baselines.py` | keyword and word-count baselines, ranges by wording, voting against one reader | `baselines.txt` |
| `language_checks.py` | duplicate and misspelled fields, units, missing facts, divide by zero | `language_checks.txt` |
| `phrase_memory.py` | answer voting and phrase memory | `phrase_memory.txt` |

These need only Python and NumPy, not the project data. From the package root:

```bash
mkdir -p /tmp/m4rows && tar xzf docs/results/m4-design/review/runs/rows.tar.gz -C /tmp/m4rows
```

```bash
R="$PWD/docs/results/m4-design"; cd /tmp/m4rows && python3 "$R/review2/baselines.py" "$R/review/probe5.py" && python3 "$R/review2/language_checks.py" "$R/review/dsl.py" && python3 "$R/review2/phrase_memory.py" "$R"
```
