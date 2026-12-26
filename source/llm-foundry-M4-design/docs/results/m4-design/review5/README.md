# Fifth review: checks

> The language and `seed32.py` have since been corrected: see [`review6/`](../review6/README.md). **Do not use `seed32.py`:** it
> can pass on unreadable or wrongly labelled rows.

Findings are in [`M4-REVIEW-5.md`](../../../M4-REVIEW-5.md). Python 3 only; no other packages, no training.

| script | checks | output |
|---|---|---|
| `lang32.py` | the version 3.2 language on [the 365 cases of version 3.2](../../../history/cases-v3.2.json) | `lang32.txt` |
| `random32.py` | 200,000 mostly valid random programs: no crash, how often each step is used, routes against a second method | `random32.txt` |
| `mutate.py` | 637 automatic breaks and the 46 in `breaks.py`: who notices each? About a minute on 4 cores | `mutate.txt` |
| `seed32.py` | the language on the seed decisions, and the open questions about them. **Not run on the seed: the data was not here** | none |
| `made_up_rows.py` | makes rows shaped like the seed, to test `seed32.py` | `seed32-made-up.txt` |

From the package root:

```bash
cd docs/results/m4-design/review5 && python3 lang32.py ../../../history/cases-v3.2.json
```

```bash
cd docs/results/m4-design/review5 && python3 random32.py lang32.py 50000 0
```

```bash
cd docs/results/m4-design/review5 && python3 mutate.py lang32.py ../../../history/cases-v3.2.json random 250 ../review4/lang31.py
```

With the project's data (fill in the path). `--write` also saves each row as a case for the Rust:

```bash
python3 docs/results/m4-design/review5/seed32.py /path/to/data/decisions/train.tsv --write seed-cases.jsonl
```

It ends with `ACCEPTANCE CHECK 2 PASSES` or `FAILS`. Expected on `train.tsv`, from earlier reviews: 51,902 of 51,906 right, 147
of them ties, and four rows reported as "label differs" (`dm1-042932`, `dm1-043546`, `dm1-044382`, `dm1-044727`). If rows are "not
converted", the real wording differs from what `made_up_rows.py` assumes; correct `build` in `seed32.py`, not the language.

`random32.txt` adds up four runs of 50,000 (seeds 0, 50000, 100000 and 150000). In `mutate.txt`, the columns for random programs
use 250 programs per break; more programs notice more. The prototype, cases and breaks have the same author.
