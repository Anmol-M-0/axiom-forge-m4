# Third review of the M4 package

2026-12-24. Reviews [version 2 of the guide](history/M4-ARCHITECTURE-v2.md), the
[second review](M4-REVIEW-2.md) and the [phrase-learning proposal](M4-PHRASE-LEARNING.md).
[Version 3](M4-ARCHITECTURE.md) carries the changes.

## Verdict

A reader that never sees values, with exact code doing the computing, is the right design, and
stage 1 (language, checker, executor) is the right first step. The language had to be tightened
first, and phrase learning should not be adopted on its published figures.

**What was checked.** All checksums of the package as received. `ana2.py` and the three `review2/`
scripts, rerun with identical output. **Not checked:** anything that needs `data/decisions/`, such as
the 51,902 labels and the 84% routing score. No model was retrained.

The second review's findings hold. The ones below are additional.
Scripts and output: [`results/m4-design/review3/`](results/m4-design/review3/README.md).

## Findings

### 1. Phrase learning asks far more than claimed

The simulation counted 50 phrases. The test questions also list their parameters (`cap=…; floor=…;
target=…`) in shuffled order, and the proposed key blanks only numbers and names before an exact
match. Each order is then a different phrase: 300, not 50.

| decisions | confirm every phrase: questions, published / order counted | answered without asking | ask when answers differ: questions | wrong |
|---:|---:|---:|---:|---:|
| 250 | 49.6 / 168 | 80% / 33% | 13.3 / 39.8 | 2.6% / 3.9% |
| 1,000 | 50.0 / 288 | 95% / 71% | 14.0 / 68.1 | 2.3% / 3.4% |
| 4,800 | 50.0 / 300 | 99% / 94% | 14.0 / 71.0 | 2.2% / 3.2% |

Blanking the parameter names as well is worse: a stored rule that finds its number by position picks
the wrong one in 67% of the reuses that need a number (38% of all reuses).

**Change:** the frontend takes the parameter list out of the phrase, and programs refer to parameters
by name. The published figures then apply again to this test set, with their other assumptions.

### 2. The ordinal rule does not seem to be in the question

Its weights (0.55, 3, 0.25, 1.1) are written into `dsl.py` and `ceiling.py`. The one ordinal case in
the logs shows score bands and raw values only. The log cuts questions at 120 characters and this one
is exactly 120, so more text is possible. If the weights are absent, the family is *computable* but
cannot be *read*, and no reader should be scored on it.

**Change:** check the full text in stage 1. Constants that are not in the question are allowed only in
programs written by the caller.

### 3. The language contradicted itself

- `literal` was "a number in the question", yet the binary rule compares `impact` with text.
- Arithmetic was "never floats", yet `judge` returns a learned score that could be mixed in.

### 4. The prototype accepts bad input silently

| input | result |
|---|---|
| state says `cost >= 10` | treated the same as `cost <= 10` |
| `quality 1,000` | the field disappears |
| `$48`, `48 USD` | plain text, not a number |
| a fact given twice | the first one wins (for option fields, the last one) |
| score below the lowest band | crash |
| band label, or "yes", missing from the options | empty answer, no reason |
| an option that mentions "abstain" | treated as the abstain option |

### 5. Three readers can agree on the exact opposite

All three readers took "return the top value" as **minimum** in all 106 test cases. That one direct
phrase makes 106 of the 155 agreed errors. Asking only when readers disagree would never catch it.

**Change:** confirming is the default, and the rule is always shown in plain words.

### 6. Word vectors do help, but the bar is wrong

Paired by wording, they add 33 points over training from scratch (95% range 21-46), and 18 (8-29) over
training with hidden words. The second review's keyword rule still matches them, so the harder wording
test comes before the choice of reader.

### 7. Field names are a way in for injected instructions

The reader sees field names, and those come from data. `t-inject` tested only text in state and options.

### 8. The judge has no error limit

At 84% it is wrong 16% of the time, against a 5% target. Stage 4 only asked a trained version to beat
the untrained one.

### 9. The wording gate needs more questions

To show at most 5% wrong with 95% confidence:

| answered | most wrong allowed | chance to pass if the true rate is 2% |
|---:|---:|---:|
| 180 | 3 | 51% |
| 300 | 8 | 85% |
| 400 | 12 | 94% |

This assumes independent questions; several by one author count for less.

### 10. Documents

- The guide was marked "start here" but did not mention the second review.
- The roadmap lists D10 (key/value pool) as next, while the guide says M4 does not need it.
- "Most children is right in all 5,488 tree cases" has no script or output in the package. The M3 rule
  baselines (100% on `test` and `ood`) support the same point.
- The allocator direction is stated correctly: fslabsallocator evolves alongside the project, built
  around AI training and inference. Version 3 keeps it.
