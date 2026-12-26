# Third review: checks

> The language has since been corrected: see [`review4/`](../review4/README.md).

Findings are in [`M4-REVIEW-3.md`](../../../M4-REVIEW-3.md). No training; no project data needed.

| script | checks | output |
|---|---|---|
| `phrase_keys.py` | phrase memory when parameter order counts; how agreed errors were read | `phrase_keys.txt` |
| `parser_cases.py` | inputs the prototype accepts wrongly | `parser_cases.txt` |
| `vector_gain.py` | gain from word vectors, paired by wording | `vector_gain.txt` |
| `gate_size.py` | questions needed for a 5% gate | `gate_size.txt` |
| `lang3.py` | the version 3 language on [the 52 cases of version 3](../../../history/cases-v3.json), then 200,000 random programs | `lang3.txt` |

`lang3.py` and the cases have the same author, so passing shows that the rules can be carried out
together, not that they are the right rules. It has not run on the seed data.

From the package root (Python and NumPy):

```bash
mkdir -p /tmp/m4rows && tar xzf docs/results/m4-design/review/runs/rows.tar.gz -C /tmp/m4rows
```

```bash
R="$PWD/docs/results/m4-design"; (cd /tmp/m4rows && python3 "$R/review3/phrase_keys.py" "$R" && python3 "$R/review3/parser_cases.py" "$R/review/dsl.py" && python3 "$R/review3/vector_gain.py" && python3 "$R/review3/gate_size.py")
```

```bash
python3 docs/results/m4-design/review3/lang3.py docs/history/cases-v3.json
```
