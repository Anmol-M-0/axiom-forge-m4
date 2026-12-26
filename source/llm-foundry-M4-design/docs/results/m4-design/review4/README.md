# Fourth review: checks

> The language has since been corrected: see [`review5/`](../review5/README.md).

Findings are in [`M4-REVIEW-4.md`](../../../M4-REVIEW-4.md). Python prototypes only: no Rust, no training, no
project data needed.

| script | checks | output |
|---|---|---|
| `gaps.py` | faults in the version 3 prototype; 17 deliberate breaks against its 52 cases | `gaps.txt` |
| `lang31.py` | the version 3.1 language on [the 132 cases of version 3.1](../../../history/cases-v3.1.json), then 200,000 random programs | `lang31.txt` |
| `mutants.py` | 67 deliberate breaks: does at least one case notice each? | `mutants.txt` |
| `suggestions.py` | how often the right rule is among the suggestions shown | `suggestions.txt` |

The prototype, cases and breaks have one author, and the breaks were picked by hand. Passing shows that the
rules are carried out and tested, not that they are the right rules. Nothing has run on the seed data.

From the package root (Python; `suggestions.py` also needs NumPy):

```bash
python3 docs/results/m4-design/review4/lang31.py docs/history/cases-v3.1.json
```

```bash
python3 docs/results/m4-design/review4/mutants.py docs/results/m4-design/review4/lang31.py docs/history/cases-v3.1.json
```

```bash
python3 docs/results/m4-design/review4/gaps.py docs/results/m4-design/review3/lang3.py docs/history/cases-v3.json
```

```bash
mkdir -p /tmp/m4rows && tar xzf docs/results/m4-design/review/runs/rows.tar.gz -C /tmp/m4rows
```

```bash
R="$PWD/docs/results/m4-design"; (cd /tmp/m4rows && python3 "$R/review4/suggestions.py" "$R/review/probe5.py")
```
