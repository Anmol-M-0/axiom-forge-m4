# Design probes for M4

> Later checks: [`review2/`](review2/README.md), [`review3/`](review3/README.md),
> [`review4/`](review4/README.md), [`review5/`](review5/README.md), [`review6/`](review6/README.md) and [`review7/`](review7/README.md). A keyword rule matches
> the 82.8% in section 5, and 4.3% wrong in the same section has a range of 0.2-11%.

Quick prototypes that steered [`../../M4-ARCHITECTURE.md`](../../M4-ARCHITECTURE.md). They are JAX
and Python scripts, not project code, and **not M4 results**. They use the M3 training split and
generated cases only; no locked split was read.

## 1. Are the answers computable? (`ceiling.py`, `ceiling.txt`)

A short exact program per family gives the seed's answer in 51,902 of 51,906 training cases (147 of
those are ties that include it). The other 4 are ordinal cases, not investigated. In tree, "most
children" also gives the answer in all 5,488 cases where the goal is not itself an option: a
shortcut in the generator.

## 2. Do typed inputs or loops fix it end to end? (`probe.py`, one seed, 2400 steps, 189,056 parameters)

Accuracy % on 400 held-out training cases per family; the last row is generated trees on which
the shortcut is wrong.

| | digits (like M3) | typed | typed, 6 loops | same + shortcut-free training trees |
|---|---:|---:|---:|---:|
| numeric | 28.2 | **62.2** | 20.5 | 24.2 |
| ranking | 74.5 | 77.8 | 75.2 | 78.0 |
| constrained | 93.2 | 93.0 | 90.8 | 95.0 |
| binary | 72.2 | 72.8 | 67.5 | 60.8 |
| ordinal | 44.6 | 37.5 | 37.5 | 37.5 |
| tree | 36.8 | 33.8 | 39.0 | 32.8 |
| shortcut-free tree | 44.8 | 38.8 | 35.8 | 35.8 |
| training seconds | 1051 | 976 | 3372 | 3242 |

One seed and one recipe: it shows these did not work at this size, not that they cannot.

## 3. Read the rule, then compute (`probe2.py`, `probe3.py`, 3 folds)

Numeric choice with 5 operations and 10 hand-written wordings each, 3 of them held out per fold.
"Big" has numbers up to 200,000 (trained up to 1,000) and 12-18 options (trained 4-8).

| accuracy %, mean of 3 folds | trained wording | trained wording, big | new wording | new wording, big |
|---|---:|---:|---:|---:|
| end to end, typed inputs | 64.2 | 18.1 | 34.2 | 15.7 |
| reader that sees values + exact code | 100 | 69.5 | 45.2 | 30.5 |
| **reader that cannot see values + exact code** | **100** | **100** | 41.6 | 34.7 |

New-wording accuracy of the last row by number of training wordings per operation: 1: 36.2, 2:
40.6, 4: 49.7, 7: 41.6. Folds range from 31 to 65, so there is no reliable trend.

The comparison is not like for like: the reader learns from program labels, the end-to-end model
from answers only, with three times the steps. The wordings were written by one author, and a wrong
operation can still give the right answer by luck.

`logs/`: `r-` probe 2, `q-reader` / `q-blind` / `q-direct` probe 3, `w-N-` N training wordings.

---

# Review probes (`review/`)

Run to test the first version of the guide. Same limits: prototypes, not M4 results.

## 4. One language for all seven families (`dsl.py`)

One general front end, one small language and one evaluator reproduce 51,902 of 51,906 training
answers (147 are ties that include the answer) and all 700 in `val`. The front end was corrected on
`train`; `val` was not used for that. Question-to-program rules are per template.

The 4 misses are **wrong labels in the seed** (`ordinal.txt`): the exact score is 60 (`high`), and
floating-point rounding to 59.99999999999999 gave `moderate`.

## 5. New wording with pretrained word vectors (`probe6.py`, `ana2.py`)

The task of probe 3, big numbers, 8 training wordings and 2 unseen per fold, 5 folds. The score is
stricter: the *program* must be right, not just the answer.

| reader | seeds | new wording, program right | range over runs |
|---|---:|---:|---:|
| from scratch | 2 | 51.8 | 31-70 |
| from scratch, 20% of words hidden | 2 | 64.4 | 37-96 |
| **with word vectors** | 3 | **82.8** | 72-100 |
| with word vectors, 20% of words hidden | 2 | 67.5 | 17-100 |

- Vectors: `en_core_web_lg` 3.8.0 (343k words x 300). The smaller `md` file is unusable here: it
  stores `above`, `below`, `cap` and `floor` as one vector (`probe4.py`, invalid run).
- 35 of 50 wording-operation pairs were right at least 95% of the time; 5 were wrong in every run, four of them
  indirect ("the number that no other option exceeds", "prefer more over less").
- The best arm was picked on these same folds, so expect a somewhat lower figure on fresh wording.

Knowing when it has misread, for the word-vector reader on new wording:

| rule | answers | wrong among answered |
|---|---:|---:|
| always answer | 100% | 17.2% |
| confidence threshold from *trained* wording | 34% | 4.4% |
| confidence threshold from *other unseen* wordings, 10% target | 90% | 9.3% |
| **three readers must agree** | **75%** | **4.3%** |

Without vectors, the threshold from trained wording left 31% wrong among the answered (`ana.py`).

## 6. Routing by meaning, no training (`wordslg.py`)

| accuracy % | 636 workflows (`train`) | 25 workflows (`val`) |
|---|---:|---:|
| chance | 16.7 | 16.9 |
| exact word overlap | 66.6 | 71.0 |
| **best-match word vectors** | **84.4** | 100 |

M3 scored 19 to 30% on `test`, a different split.
