# Second review of the M4 guide

2026-12-24. Reviews [version 2 of the guide](history/M4-ARCHITECTURE-v2.md). [Version 3](M4-ARCHITECTURE.md) takes in
these findings. The new design
idea that came out of this review is in [`M4-PHRASE-LEARNING.md`](M4-PHRASE-LEARNING.md).

## Verdict

The split into exact compute, a value-blind reader, and answer/confirm/abstain is sound. Build stage 1
(language, checker, executor) after settling the language rules below. Do not adopt the word-vector
reader yet: a simple keyword rule matches its score.

**What was checked.** All 91 checksums of the package as received; `ana2.py` rerun with identical
output; the other quoted probe figures against their logs. **Not checked:** anything that needs
`data/decisions/` (the 51,902 labels, the 84% routing score). No model was retrained.

Scripts and output: [`results/m4-design/review2/`](results/m4-design/review2/README.md).

## Findings about the evidence

### 1. The wording test is too easy

All 30 cap, floor and target questions contain the word "cap", "floor" or "target". Spotting it
solves three of the five operations.

| method, new wording | program right |
|---|---:|
| keyword rule, always "max" otherwise | 76.7% |
| word counts alone (naive Bayes on the training wordings) | 67.5% |
| **reader with word vectors** | **82.8%** |
| keyword rule, then word counts for max or min | **83.4%** |

The keyword rule was written after seeing the questions, which favours it. By operation the reader
gets near 96%, floor 93%, cap 89%, min 73%, max 66%.

**Change:** make this rule a required baseline, and test wordings where the keyword does not give the
operation away: "above the cap" against "within the cap", negation, several authors.

### 2. "4% wrong when three readers agree" is very uncertain

The 14,400 rows cover only 50 wordings, and rows with the same wording are not independent.
Resampling by wording gives these 95% ranges:

| | estimate | range |
|---|---:|---:|
| program right, one reader (each wording weighted equally) | 83.7% | 74-92% |
| answered, three agree | 75% | 64-86% |
| wrong among answered | 4.3% | 0.2-11% |

Of the 155 agreed errors, 106 come from "return the top value", which is direct wording. The rest come
from three indirect wordings. All are max or min.

**Voting is still the better choice.** One reader with a confidence threshold fitted on the other
folds (target 4.3% wrong) answered 30% with 10.5% wrong.

### 3. "Confirm" often lacks the right reading

When the readers disagreed, the right program was among their candidates 69% of the time.
**Change:** always offer "none of these".

### 4. The build order has gaps

- Stage 2 trains full-program readers, but their training data comes from the stage 3 generator.
- Unseen wordings are needed for choosing checkpoints, the stage 2 gate, calibration and the locked
  test. These must be separate sets; about 300 questions are planned in total.
- With 300 questions and 60% answered, 9 wrong of 180 passes the 5% gate, while the true rate could be
  up to 8.6% (one-sided 95%). Showing it is below 5% allows 3 wrong. Repeated authors or phrasings
  make this weaker still.
- Stage 3 has no wording gate, although the full readers are built there.

## Findings about the language: settle before stage 1

| gap | what happens now | change |
|---|---|---|
| Ties | 147 training answers counted as right are ties, as is 1 of 700 in `val`. The spec abstains on `Tie`, so a 100% gate cannot pass | state the expected outcome for tied cases |
| Units and ratios | the prototype drops them: `50%` equals `50`, and `5/10 <= 7/100` is true | give values units; mismatches are a `TypeError` |
| Missing field | misspelling "quality" on one option silently removes it and another wins | list excluded options and why in the trace |
| Missing outcomes | divide by zero and "no path" have none; the prototype crashes on the first | add both |
| Negative link costs | the prototype's path search is wrong with them | reject them in the checker |
| Missing fact | the prototype treats it as "nothing feasible", not the failure the spec asks for | test the spec's rule directly |
| Stage 1 gate | labels recomputed by the executor would also test the executor | keep `ceiling.py` as an independent check |

## Smaller findings

- **Injection:** `t-inject` only requires the program to stay the same. Adding `quality 999` to an
  option's text changed the prototype's answer with the same program. Duplicate fields should be an
  error. The judge also scores option text directly, so test answers as well as programs.
- **Allocator:** the direction, evolving fslabsallocator alongside the project around AI training and
  inference, is right and stays. Two details to fix: the roadmap lists D8-D10 as next, while the guide
  drops D10 and does not mention D8 or D9; and D16's target ("no slower, no extra memory") would pass
  with no improvement.
- **Word vectors:** the publisher's metadata confirms CC0 for the vectors and MIT for the package. The
  15 MB reduced table is untested.
