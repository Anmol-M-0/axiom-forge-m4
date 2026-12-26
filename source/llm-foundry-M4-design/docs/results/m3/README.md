# M3 results: a model that scores options directly

Four models, the same data, batches, steps (2000) and learning rate, 3 seeds (42, 43, 44), about
200,000 parameters each, on one CPU thread per run. `test` and `ood` were scored once per final
run. Full tables: [`tables.md`](tables.md). Mean ± sample sd.

| | `set` | `independent` | `decoder-lm` (M2 approach) | `decoder` |
|---|---:|---:|---:|---:|
| test macro accuracy | 57.5 ± 1.7% | **59.4 ± 2.5%** | 35.8 ± 2.4% | 27.4 ± 1.1% |
| OOD macro accuracy | 45.9 ± 0.6% | **46.4 ± 1.5%** | 24.8 ± 1.4% | 19.9 ± 0.8% |
| same answer with options reversed (test) | 100% | 100% | 26.9% | 8.4% |
| answered / error among answered (test, target <= 10%) | 33.6 / 7.5% | 34.2 / 7.7% | 10.2 / 9.3% | 0 / - |
| answered / error among answered (OOD) | 27.2 / 18.7% | 26.8 / 19.0% | 6.2 / 17.7% | 0 / - |

## What holds up

1. **Scoring options directly beats spelling out an option letter here**, by 22-24 points on test
   and 21-22 on OOD, in every seed, and its answer cannot depend on option order.
2. **Comparing options with each other brought no benefit.** `independent` scored higher on test in
   all three seeds (0.8-2.5 points) and in two of three on OOD. Three seeds are too few to call
   `set` worse. The simpler model is the better default.
3. **The risk gate holds on familiar data only.** Average error among answered cases is under the
   10% target on test and about 19% on OOD. Set coverage falls from about 89% to about 62% against
   a 90% target. The guarantee assumes new cases resemble the calibration data.

## What the score does not show

- **The skill is in three or four families.** Constrained choice (91%), graph navigation (92-94%)
  and ranking (78%) are clearly learned, and numeric choice (34-35%, chance 15.5%) partly, but
  numeric falls to chance on OOD.
- **Tree is at chance and domain routing near it** (`set` 19%, `independent` 30 ± 11%, chance 17%),
  though simple rules solve them: a one-line rule gets 100% on tree and word overlap 68% on
  routing.
- **Ordinal is at its most common answer** (43.2%), and binary (65-69%) is barely above its own
  (63.2%). `decoder-lm` does better there (73%).
- **Simple rules beat both models on some of their best families** ([`rule-baselines.txt`](rule-baselines.txt)):
  constrained choice 94.4% test and 69.8% OOD (models 91% and 59-60%), graph 98.8 / 98.2%. High
  scores are not evidence of planning.
- `mcq_grounded` and `abstention` have too few distinct items to measure a skill and are not in
  the average. On mcq the models score at or below chance, where word overlap gets 100%.

## How fair is the comparison with M2?

- The first M2-style arm, `decoder`, left out M2's next-token loss and was understated.
  `decoder-lm` adds it. That was decided on validation data (`WORKLOG.md` section 26).
- `decoder-lm` was still improving at 2000 steps, and its learning rate was searched less than
  M3's. More training might narrow the gap; how much is not measured.
- It ran from a later binary than the other nine runs, with the same allocator. The new code is
  off unless `lm_weight` is set.
- M2's own figures (63.9%) are on a different, easier dataset and cannot be compared with these.
- Milliseconds per decision and training seconds were taken with several jobs sharing the CPU.
  Use them as rough figures only.

## Allocator benchmark

Same project code, one process at a time on an otherwise idle machine, 5 interleaved rounds. `old`
is fslabsallocator before the owner's two updates, `new` is with both. "huge pages" is
`thp:always`, the setting decision runs use. Raw data: [`allocator/`](allocator/).

| M3 training, 25 steps | ms per step | range | peak RSS |
|---|---:|---:|---:|
| old, huge pages | 1153 ± 151 | 994-1312 | 1311 MiB |
| new, huge pages | 1174 ± 63 | 1090-1227 | 1311 MiB |
| new, no huge pages | 1282 ± 139 | 1075-1434 | 1257 MiB |
| system allocator | 1130 ± 122 | 940-1276 | 1236 MiB |

| M2 training, 600 steps | tokens per second | range | peak RSS |
|---|---:|---:|---:|
| old | 20,435 ± 1,396 | 19,245-22,333 | 93 MiB |
| new | 21,835 ± 2,567 | 19,609-25,211 | **78 MiB** |
| system allocator | 17,813 ± 1,432 | 15,617-19,566 | 53 MiB |

Profile of one run each (counts are steady; the times were taken with 3-4 runs side by side):

| | page faults | kernel seconds |
|---|---:|---:|
| M3 old / new, huge pages | 0.35 / 0.35 million | 4.5 / 4.4 |
| M3 new, no huge pages | 4.02 million | 8.3 |
| M3 system | 0.46 million | 1.3 |
| M2 old / new | 1.86 / 1.85 million | 3.4 / 3.5 |
| M2 system | 2.80 million | 7.4 |

- **Every allocator gives identical training losses.**
- **M3: no measurable speed advantage over the system allocator**, and 6% more memory. The
  differences are smaller than the spread between rounds.
- **M2: still faster than the system allocator**, by 23% on average and in all five rounds, with
  1.5x its memory. That was 1.76x before.
- **The updates cut M2 peak memory by 16%** (93 to 78 MiB, the same in every round). They made no
  measurable difference to speed or to M3's memory.
- **Huge pages help M3 less than first thought.** An early single test on a busy machine suggested
  about a third less time per step. Here it is about 8% on average, and faster in four of five
  rounds. They cut page faults by over 90%.
- **Next target for the allocator:** without huge pages M3 faults almost nine times as often as with
  the system allocator, most likely because its tensors are too large for the block cache (over
  half its cap) and are mapped afresh each time. An admission rule fitted to this pattern is
  roadmap item D6c.
