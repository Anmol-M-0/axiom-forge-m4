# M4: sixth review

2026-12-25, of version 3.2. The findings led to version 3.3 of [the guide](M4-ARCHITECTURE.md) and
[the language](M4-LANGUAGE.md). Checks: [`results/m4-design/review6/`](results/m4-design/review6/README.md).

## In short

- The direction holds: compute exactly, let small networks only suggest, and confirm. Stage 1 is still the right first build.
- **The seed check could pass when it should fail.** It is the next step, so this came first. Fixed.
- **One typing mistake could still change the winner with `Ok` and no warning.** Reduced, not removed.
- **Spec and prototype disagreed in three places**, so two correct executors could have differed. Fixed.
- **The stage 3 gates could hardly be passed as sized.** Resized, with the counting stated.
- **Still open: the seed.** The language has never run on it.

**What was checked.** All 144 checksums and 132 links. The 365 cases, 200,000 random programs and 683 breaks of review 5, and the
scripts of reviews 2 to 4: same output as recorded. The allocator's M2 and M3 averages were compared with the raw timings.
**Not checked:** anything that needs `data/decisions/`, and the training results behind the reader figures.

## Findings

### 1. The seed check could not be trusted

`seed32.py` printed `ACCEPTANCE CHECK 2 PASSES` for a file with one good row and 1,000 lines of garbage, and for 3,814 made-up
rows whose labels had all been moved to another option. It skipped what it could not read, and accepted any number of wrong labels as
long as the second method agreed with the language.

**Change:** `seed33.py` compares rows and ties per family with the recorded totals, and the wrong labels with the four known ones.
`seed_check.py` puts in one fault at a time; each makes it fail.

### 2. A typing mistake could still change the winner in silence

Version 3.2 only caught names that are not in the list of nodes.

| mistake | 3.2 | 3.3 |
|---|---|---|
| a link typed to a node that is not listed | stops | stops |
| a link typed to another listed node (20,000 made-up questions) | another winner without a warning: 9.6% | with a warning 4.9%, **without 4.8%** |
| `E U` for `EU` in an option | ruled out in silence | stops if the values are listed; otherwise still silent |

The rest cannot be seen: every option still has a route, only a different one. It is now a stated limit. The README of
version 3.2 called this fixed, which was too strong.

### 3. Spec and prototype disagreed

| fault | in 3.3 |
|---|---|
| the spec wanted both "yes" and "no" offered; the prototype checked only the answer | both, checked before the rule runs |
| the spec wanted all band labels offered; the prototype checked only the chosen one | only the chosen one |
| after an error, the ruled-out options depended on option order. Acceptance check 5 compares them, and none of the 225 error cases stated them | nothing but the reason; every error case states all four results |
| the spec allowed any `i128`; the prototype refused -2^127 | refused, and stated |

**Correction to this review.** It first proposed that all band labels must be offered. That would have refused valid seed rows: the
seed asks about five bands and offers three. The spec sentence was wrong, not the prototype. The made-up rows had hidden this by
always offering all five; they no longer do.

### 4. The stage 3 gates could hardly be passed

- **People (95% right).** With 20 people and 6 answers each, one mistake is allowed. People who are really 98% right pass 31% of the time,
  even if every answer is independent. Counted strictly by person, 20 people without a mistake show only 86%.
- **Suggestions (90%).** At the 91% measured today it takes about 5,400 wordings for an 80% chance to pass; at 95%, about 180.

**Change:** a pilot, then about 80 people with 8 questions each (85% chance at 98% right, assuming answers of one person correlate by 0.1).
One question per wording for suggestions. The thresholds were not lowered; that is the owner's choice.

### 5. Smaller points

| finding | in 3.3 |
|---|---|
| the contrasting rule for trees, "most children", cannot be written: the language does not count | "the option that is the goal"; cases show that it and the graph and ranking contrasts run |
| a question gives `cap=48`, the rule ignores it, and nothing says so | listed under the rule: "not used: cap = 48" |
| D6c was judged on page faults and memory only | also on time per step |

fslabsallocator's direction is stated correctly and stays: it evolves alongside the project, built around AI training and inference.

## Faults in the tests

| | version 3.2 | version 3.3 |
|---|---:|---:|
| cases | 365 | 420 |
| error cases that state all four results | 0 of 225 | all |
| breaks chosen by hand, noticed by the cases | 46 of 46 | 54 of 54 |
| automatic breaks, noticed by the cases | 631 of 637 | 693 of 699 |

The six not noticed are the same six as in [the fifth review](M4-REVIEW-5.md#the-six-breaks-that-nothing-notices), now on lines 84, 95, 133,
259 and 290 (twice) of `lang33.py`. They change no result.

## Not verified

- **The seed.** `verdict` was tested with the recorded totals and made-up rows, not with real ones.
- Whether 3.3 can be built the same way in Rust. No Rust was written.
- The contrasting rules and "not used" with real people.
- The correlation of 0.1 between one person's answers is a guess until the pilot.

## Next

1. Run `seed33.py` on `train.tsv`, and settle what it reports.
2. Run the pilot with a mock-up; this needs no code from M4.
3. With the owner's go-ahead, and not before: the Rust for stage 1.
