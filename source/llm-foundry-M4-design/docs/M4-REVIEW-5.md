# M4: fifth review

2026-12-24, of version 3.1. The findings led to version 3.2 of [the guide](M4-ARCHITECTURE.md) and
[the language](M4-LANGUAGE.md). Checks: [`results/m4-design/review5/`](results/m4-design/review5/README.md).

## In short

- The direction holds: compute exactly, let small networks only suggest, and confirm.
- **Version 3.1 could still give a wrong answer with `Ok`** after a single typing mistake. Fixed.
- **Its tests looked stronger than they were.** Fixed, with automatic breaks and a better generator.
- **Two gates in the plan had no sample size**, so a few right answers would have passed them. Fixed.
- **Still open: the seed.** The language has never run on it. The script is ready; the data was not in the package.

## Faults in the language

| # | fault | effect | in 3.2 |
|---|---|---|---|
| 1 | a link typed `bb -> t` instead of `b -> t` | option `a` won, `Ok`, even with all nodes listed | a listed set is final: `Missing`. No list: warning |
| 2 | `abstian: true`, or `abstain: "false"` | the abstain option won; a normal option vanished | unknown keys and wrong types are `BadInput` |
| 3 | seven kinds of malformed input | crash | `BadInput` |
| 4 | steps counted by the search | 9 or 7 for the same graph with other names | counted from the graph |
| 5 | 10,000 steps | 16 options on 200 nodes ran out | 100,000 |
| 6 | `or(true, no route)` | option ruled out | true |
| 7 | `7c` against `7d` | `TypeError` | text |
| 8 | `1.10` and `1.1` | equal | the caller can mark names; unmarked it is a known limit |
| 9 | a reader "cannot invent numbers" | it built 37 without `const` | claim corrected; the rule shown must include every step |

## Faults in the tests

| | version 3.1 | version 3.2 |
|---|---:|---:|
| cases | 132 | 365 |
| breaks chosen by hand, noticed by the cases | 67 of 67 | 46 of 46 (duplicates of automatic ones left out) |
| automatic breaks, noticed by the cases | 439 of 543 | 631 of 637; the other 6 change no result |
| random programs that reach a decision | 38% got as far as the rule | 88% decided |
| decisions using `edge` / `path` in 200,000 | 10 / 4 | 4,876 / 10,919 |

The two automatic lists differ because the two prototypes differ. Of the 104 not noticed in 3.1, many were
harmless; 9 were confirmed to change results, among them `edge` acting like `path` and currency being ignored.

**Random programs alone are not enough.** With 250 programs per break they notice 472 of the 637, and only 25
of the 46 slips chosen by hand. The cases do most of the work.

### The six breaks that nothing notices

| line in `lang32.py` | break | why it cannot matter |
|---|---|---|
| 95 | the reason names the value, not the field | wording of a reason only |
| 274, twice | the sign for "highest" is 2, or for "lowest" -2 | the order stays the same |
| 130 | the default for a missing `abstain` is true | only its type is checked there |
| 84 | bounds may hold `field` at first | the next line allows only `const`, `literal` and `param` |
| 240 | an internal 0 becomes 1 | only "found or not" is used |

## Gaps in the plan

| gap | in 3.2 |
|---|---|
| "95% of questions settled correctly" had no sample size | at 95% confidence: 59 answers without a mistake, counted by person |
| "right rule offered 90% of the time" likewise; the measured 91% has a range of 82-98% | at 95% confidence, counted by wording. **Not met yet** |
| contrasting rules existed for one family only | one proposed for each; untested |
| showing results may steer people | the mock-up is tested with and without |

## Not verified

- **The seed:** the 51,902 right answers, 147 ties and 4 wrong labels come from earlier reviews. Version 3.2 has
  only met made-up rows, whose labels come from `ceiling.py`.
- Whether 3.2 can be built the same way in Rust.
- The M4 reader figures: `ana2.py` was rerun on the stored results; nothing was trained again.
- The scripts in `review2/` and `review3/` were not rerun.

## Next

1. Run `seed32.py` on `train.tsv`, and settle what it reports.
2. Try the confirm question on people with a mock-up; this needs no code from M4.
3. With the owner's go-ahead, and not before: the Rust for stage 1.
