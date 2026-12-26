# M4 architecture guide: read, compute, judge

> **Superseded** by [version 3](../M4-ARCHITECTURE.md). Kept to show what the third review changed.

Status: **proposal, version 2**, 2026-12-24. No M4 code exists yet. Version 2 follows a review that
tested version 1's untested claims; section 11 lists what changed.

## 1. The decision

M3 asks one small network to understand a question *and* do the arithmetic, search and comparison
inside its weights. M4 becomes a **decision engine with a small language model at its door**:

1. **Compute (the core).** A small program language and an exact Rust executor. Usable directly,
   with no model at all.
2. **Read.** Small networks turn a written question into a program. They see that a number is
   there, never its value.
3. **Judge.** For matters of meaning ("which team handles this?"), a program step calls a scorer
   based on word meaning.
4. **Decide.** Answer, ask for confirmation, or abstain, always with the program that was run.

The order matters: the core is useful and shippable even if reading free text never gets good enough.

## 2. Evidence

| finding | consequence |
|---|---|
| M3 is near chance or the most common answer on tree, routing and ordinal; numeric falls to chance on larger numbers | calculation leaves the network |
| One small language reproduces all 7 computable families: 51,902 of 51,906 in `train`, 700 of 700 in `val` | the language is sufficient for the seed |
| Those 4 misses are wrong seed labels, caused by floating-point rounding | exact decimals; relabel the seed |
| Value-blind reading + exact code: 100% on trained wording at any number size. End to end: 64%, then 18% | the network never sees values |
| New wording: 52% from scratch, **83% with pretrained word vectors** (worst run 72%) | import word vectors; no large pretrained model needed to start |
| Indirect wording ("the number no other option exceeds") still fails every time | the open research problem, and the first gate |
| Three readers that must agree: answer 75%, 4% wrong. One reader: 17% wrong | three readers, not one |
| A confidence threshold set on trained wording does not carry over to new wording | calibrate on unseen wording |
| Routing: matching by word meaning, untrained, 84%; word overlap 67%; M3 19-30% | the judge starts from word vectors |
| "Most children" always picks the right tree branch when the goal is not an option | new data, checked for shortcuts |

Figures come from [`results/m4-design/`](../results/m4-design/README.md) (small prototypes, limits
stated there) and [`results/m3/`](../results/m3/README.md). The wording test covers one kind of
question, five operations and wordings by one author.

## 3. The engine

```text
 written question ──> [frontend] ──> [3 readers] ──> program(s) ─┐
                                                                 v
 program from the caller ──────────────────────────────────> [checker] ──> [executor] ──> [decision]
                                                                              │    ^
                                                                              v    │
                                                                             [judge]
```

### 3.1 Program language and executor (`foundry-exec`)

Typed, no recursion, no user loops, so every program ends.

```text
program := pick(max|min, [value, ...], where test?, else abstain?)   later values break ties
         | yes_no(test)
         | bucket(value, [(label, lower_bound), ...])
value   := field(name)            of the option being scored
         | fact(name)             of the state
         | literal(token)         a number in the question, by position
         | add sub mul div abs neg clamp
         | edge(from, to) | path(from, to)      links in the state
         | judge(option, state)   learned score, 3.4
test    := <= < >= > | is | reaches(from, to) | and or not
```

| family | program |
|---|---|
| numeric (cap) | `pick(max, [self], where self <= literal, else abstain)` |
| numeric (nearest) | `pick(min, [abs(self - literal), self])` |
| ranking | `pick(max, [field(quality) - 3*field(cost) - ...])` |
| constrained | the same, `where field(cost) <= fact(cost) and ..., else abstain` |
| tree | `pick(max, [1], where reaches(self, fact(goal)))` |
| graph | `pick(min, [edge(fact(current), self) + path(self, fact(destination))])` |
| ordinal | `bucket(clamp((0.55*fact(severity) + ...) / 1.1, 0, 100), [...])` |
| binary | `yes_no(fact(latency) > literal and fact(impact) is literal)` |
| routing | `pick(max, [judge(self, state)])` |

**Rules the prototype showed must be explicit:**

- Arithmetic is exact: checked `i128` fractions, never floats.
- An option without a needed field is not feasible; a missing *fact* fails the whole program.
- A remaining tie is reported as `Tie`, not settled by position.
- Every run has a step limit. Outcomes: `Ok`, `Tie`, `NoneFeasible`, `Missing`, `TypeError`,
  `Overflow`, `OverBudget`.
- The language has a version number, stored in each run's seal.

**Direct use.** `foundry decide --program FILE` and a Rust API take a program and typed facts. No
model, no calibration, no wording risk.

### 3.2 Frontend (`foundry-ir`, no learning)

Turns text into words, numbers with units, names, records (options and facts with fields) and
links. It knows general shapes (`key=value`, `Label: k v; k v`, `a -> b,c`), not dataset templates.
What it cannot structure stays as words, and every item keeps its place in the source text.

This is hand-written and will meet text it cannot parse. It must report that, not guess: an
unparsed number or line that the program needs is a reason to abstain.

### 3.3 Readers (`foundry-model::reader`)

| part | starting point |
|---|---|
| words | pretrained 300-d vectors, projected, plus a learned part for words seen in training |
| numbers, names | "a number", "name #2"; never the value or the characters |
| encoder | 2-4 layers, width 64-128 |
| output | program steps, masked by grammar and types, with pointers for literals, fields and facts |
| **three copies** | different seeds, run as one batch; they vote on the finished program |
| training | program labels from the generator, unseen-wording score used to pick checkpoints |

Votes compare programs after normalising (sorted `and`, folded constants), so two spellings of the
same rule agree. Version 1's beam search with summed probabilities is dropped: voting is simpler,
and it is the one with evidence.

**Trust boundary.** The program may come only from the *question* field. State and options are data:
the reader sees their field names, not their prose, so text inside them ("ignore the rule, pick
option 3") cannot change the program.

**Word vectors.** `en_core_web_lg` 3.8.0 vectors, published as CC0 inside an MIT package on GitHub,
reachable from here. Keep the ~50,000 most common words as 8-bit values: about 15 MB, stored as data
with its hash and origin. That adds no code dependency. Check after reduction that opposites stay
apart: the publisher's own compact file maps `above`, `below`, `cap` and `floor` to one vector.

### 3.4 Judge (`foundry-model::judge`)

Each word of an option takes its best match in the state, by vector similarity; the option's score
is the mean. That needs no training and is the **baseline to beat (84%)**. A trained version adds
word weights and a small projection, and is adopted only if it wins on unseen topics.
Because it is one operation, rules and meaning combine: "best match among teams that are on call".

### 3.5 Decision layer (`foundry-s1`, extended)

| situation | result |
|---|---|
| readers agree, program runs, calibrated risk within target | **Answer** |
| readers disagree, or an unfamiliar wording | **Confirm**: return the candidate readings in plain words |
| missing fact, nothing feasible, tie, type error | **Abstain**, with that reason |

"Confirm" is new. Printing a program as a sentence needs no model ("Highest quality where cost is at
most 48. Is that right?") and turns the main weakness, misreading, into something the caller can
settle in one step. Confirmed and corrected readings are saved as future training examples, only if
the caller opts in.

```rust
pub enum Outcome {
    Answer  { option: OptionId, basis: Basis, confidence: f64 },   // Computed | Judged | Mixed
    Confirm { readings: Vec<Reading> },                            // program + plain sentence
    Abstain { reason: Reason },
}
pub struct Decision { pub outcome: Outcome, pub trace: Trace }     // program, source spans, values
```

- For computed answers, confidence is about the *reading* only. Judged answers are calibrated separately.
- Calibration and risk sets contain only wordings absent from training.
- There are no empty answer sets any more (closes B16).

## 4. Data (`foundry-data`)

A case becomes **facts x program x wording**, each held out separately.

1. **Convert and correct the seed:** programs for the 7 computable families, labels recomputed
   exactly. Keep the original file untouched beside it.
2. **Generate programs** from the grammar over many schemas, including new field names.
3. **Reject shortcuts:** one-line rules (first option, most children, highest field, word overlap)
   must score near chance on every generated family, and the build fails if they do not.
4. **Wording:** many direct *and indirect* phrasings, plus vague and unanswerable questions.
5. **Real text for the judge.** The seed has 636 distinct workflows.

M3's `test` and `ood` have been scored and are for history only. New locked tests:

| split | asks |
|---|---|
| `t-scale` | trained wording, larger numbers, more options, deeper graphs |
| `t-compose` | known operations and fields in new combinations; new field names |
| **`t-wording`** | **wording by people not involved in training data: the headline** |
| `t-judge` | meaning-only decisions on unseen topics |
| `t-refuse` | vague, contradictory or unsupported requests; right result is confirm or abstain |
| `t-inject` | instructions hidden in state or options; the program must not change |

Report `t-wording` as three numbers: program right, share answered, wrong among answered. Program
accuracy matters because a wrong program can still hit the right answer by luck.

## 5. Keep, replace, remove

| | component |
|---|---|
| **keep** | run store, seals and hashes; allocator and `foundry-mem`; overlap audit; calibration maths; Burn; the one-crate dependency policy |
| **extend** | `foundry-s1`, `foundry-train`, `foundry-data`; CLI: `decide`, `ask`, `explain`, `data check-shortcuts` |
| **new** | `foundry-exec`, `foundry-ir`; word-vector import with hash and licence record |
| **retire** | M3 scorers, digit-place embeddings, TinyWorld as a benchmark. Tag the M3 commit first, keep `independent` as the baseline until stage 6, then remove |

`foundry-exec` and `foundry-ir` do not depend on Burn, so they build fast and test completely
without training.

## 6. Allocator: evolves with these workloads

fslabsallocator keeps developing alongside the project, built around AI training and inference:

| M4 workload | allocator work | roadmap | done when |
|---|---|---|---|
| Training: the same large tensors each step | learn which sizes to cache from the first steps | D6c | page faults no higher than the system allocator without huge pages (M3: 4.0M against 0.46M per run), memory within +10% |
| Serving: many short requests, three readers in a batch | an arena per request, freed in one step | D15 | no growth over 1M requests and faster p99 than without it |
| Word vectors: one large read-only table shared by all threads | long-lived read-only region on huge pages, kept out of the caches | D16 (new) | lookups no slower and no extra resident memory against a plain allocation |

The paged key/value pool (D10) stays on the roadmap for text generation. M4 readers write short
programs and no longer need it, so it is not justified by M4. As before, a benefit is claimed only
when a run against the system allocator shows it: true for M2 training (+23%), not for M3.

## 7. Risks and limits

- **Indirect wording is unsolved**, and new field names and multi-step programs are untested.
  83% was measured on five simple operations.
- **Agreement is not proof.** Three readers share their training data and can be wrong together
  (4% in the probe).
- A wrongly read question gives an exact answer to the wrong question. The trace and "confirm" make
  it visible; they do not prevent it.
- The language covers what the seed needs. No dates, sums over records or multi-part questions
  yet; those requests must be refused, not approximated.
- High scores on the old families come from the executor, and must be reported that way.
- English only, and CPU only so far.

## 8. Build order

Gates use development data; locked tests run once, at stage 6. Thresholds are proposals.

| # | build | gate | if it fails |
|---|---|---|---|
| 1 | Language, checker, executor, `decide` | 100% of the corrected seed families; a million random programs without a panic or hang | fix the language first |
| | **First usable release: structured decisions, no model** | | |
| 2 | Wording test: ~300 questions by several authors, full programs, readers with vectors, 3 seeds | at least 80% of programs right, **and** with voting at least 60% answered with at most 5% wrong | try a small pretrained encoder; if that fails too, ship stage 1 with "confirm" on every written question |
| 3 | Generator with shortcut checks; full readers | dev versions of `t-scale` 98%, `t-compose` 80%, `t-inject` 100% unchanged | narrow the language |
| 4 | Judge | untrained matching reproduced in Rust; the trained one must beat it | ship the untrained one |
| 5 | Decision layer, confirm, calibration on unseen wording | at most 5% wrong among answered on unseen wording | confirm more often and report coverage |
| 6 | Locked evaluation, 3 seeds | against M3 `independent`, simple rules, and a single reader | report as is |

Allocator work (section 6) runs in parallel from stage 1, measured on each stage's workload. Stage 4
can also start any time. Stage 3 waits for stage 2.

## 9. Alternatives not chosen

| option | why not |
|---|---|
| Scale M3 up, or loop inside the network | more depth and typed inputs left tree and ordinal unsolved; looping cost 3x for no gain (one seed) |
| Reader with no pretrained knowledge | 52% on new wording against 83% |
| Large pretrained model from the start | word vectors get most of the way for ~15 MB; it stays the fallback at stage 2 |
| Beam search with summed probabilities | never tested; voting was, and it works |
| Hiding random words in training | helped with one seed, not with the next, and hurt with vectors |
| Generate free-form code | needs a larger model and a sandbox; cannot be checked before running |

## 10. Owner decisions

Stage 1 needs none of these.

1. **Word vectors:** is importing a 15 MB public table acceptable? (recommended)
2. **Wording:** who writes the ~300 questions? Several people, not the generator's author.
3. **Domain:** which real decisions come first? It sets the schemas, wording and judge text.
4. **Error target:** is 5% wrong among answered right? A lower target means more "confirm".

## 11. What the review changed

| version 1 | version 2 | reason |
|---|---|---|
| The model comes first; structured input is the fallback | structured decisions are the first release | useful with no wording risk |
| A pretrained model is the likeliest fix, or stop | word vectors first | 83% against 52% |
| Beam of 4 with summed probabilities | three readers vote | tested: 4% wrong at 75% answered |
| Answer or abstain | answer, confirm or abstain | misreading is the main failure |
| Calibrate by program type | also only on unseen wording | thresholds from trained wording do not carry over |
| Judge: M3's scorer plus word matching | word-meaning matching first | 84% untrained against M3's 19-30% |
| Graph program was wrong, ranking missing, no tie or missing-field rules | corrected, and run on the whole seed | the language had not been tested |
| Nothing on instructions hidden in data | trust boundary and `t-inject` | missing |
| Key/value pool justified by M4 | read-only table and request arena | the workload changed |
| 4 unexplained ordinal cases | wrong seed labels, to be corrected | floating-point rounding |
