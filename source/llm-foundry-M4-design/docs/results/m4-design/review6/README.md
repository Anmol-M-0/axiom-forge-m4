# Sixth review: checks

Findings are in [`M4-REVIEW-6.md`](../../../M4-REVIEW-6.md). Python 3 only; no other packages, no training, no Rust.

| script | checks | output |
|---|---|---|
| `lang33.py` | the version 3.3 language on [`cases.json`](../../../spec/cases.json) | `lang33.txt` |
| `random33.py` | 200,000 random programs: no crash, how often each step is used, routes against a second method | `random33.txt` |
| `mutate.py` | 699 automatic breaks and the 54 in `breaks.py`: who notices each? About a minute on 4 cores | `mutate.txt` |
| `typo.py` | one link typed to another listed node: does the winner change, and is there a warning? | `typo.txt` |
| `gates.py` | can the stage 3 gates be passed, with how many people or wordings? | `gates.txt` |
| `seed_check.py` | does `seed33.py` fail when it should? | `seed-check.txt` |
| `seed33.py` | the language on the seed decisions. **Not run on the seed: the data was not here** | none |
| `made_up_rows.py` | rows shaped like the seed, used by `seed_check.py`. Ordinal questions now offer 3 to 5 labels, as in the seed | none |

From the package root:

```bash
python3 docs/results/m4-design/review6/lang33.py docs/spec/cases.json
```

```bash
python3 docs/results/m4-design/review6/seed_check.py
```

```bash
python3 docs/results/m4-design/review6/random33.py docs/results/m4-design/review6/lang33.py 50000 0
```

```bash
python3 docs/results/m4-design/review6/mutate.py docs/results/m4-design/review6/lang33.py docs/spec/cases.json random 250
```

```bash
python3 docs/results/m4-design/review6/typo.py docs/results/m4-design/review6/lang33.py
```

```bash
python3 docs/results/m4-design/review6/gates.py
```

With the project's data (fill in the path). `--write` also saves each row as a case for the Rust:

```bash
python3 docs/results/m4-design/review6/seed33.py /path/to/data/decisions/train.tsv --expect train --write seed-cases.jsonl
```

It ends with `ACCEPTANCE CHECK 2 PASSES` only if the rows and ties of every family match `ceiling.txt` (51,906 rows, 147 ties), exactly the
four known labels differ (`dm1-042932`, `dm1-043546`, `dm1-044382`, `dm1-044727`), the second method agrees everywhere and every line was read.
Otherwise it lists each `FAULT`. `--expect val` does the same for the 700 rows of `val`; `--expect none` never says `PASSES`. If rows are "not
converted", the real wording differs from what the script assumes: correct `build` in `seed33.py`, not the language. An unknown family is a
fault on purpose: look at it, then add it to `OTHER` if it does not belong to the language.

`random33.txt` adds up four runs of 50,000 (seeds 0, 50000, 100000 and 150000). The prototype, cases and breaks still have one line of
authorship: a rule that was misunderstood is wrong in all three.
