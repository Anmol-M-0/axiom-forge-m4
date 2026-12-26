# M4 architecture guide: read, compute, judge

> **Superseded** by [version 2](M4-ARCHITECTURE-v2.md). Kept to show what the review changed.

Status: **proposal**, 2026-12-24. Nothing here is built yet.

## 1. The decision

M3 asks one small network to understand the question *and* do the arithmetic, search and
comparison inside its weights. M4 splits the work:

1. **Read.** A small network turns the question into a short typed program. It never sees the
   values of numbers, only that a number is there.
2. **Compute.** Rust runs the program exactly, over every option.
3. **Judge.** Where the answer is a matter of meaning ("which team handles this?"), a program step
   calls a learned scorer, the successor of M3's `independent` model.
4. **Decide.** One layer turns the result into probabilities, an answer or an abstention, and a
   trace of why.

**The main risk is language, not calculation.** In the probes this design was perfect on wording
it had been trained on and poor on new wording. Section 8 puts that test first and says when to stop.

## 2. Evidence

| finding | consequence |
|---|---|
| M3 is at or near chance, or the most common answer, on tree, routing and ordinal; numeric falls to chance on larger numbers | calculation and search leave the network |
| Short exact programs reproduce 51,902 of 51,906 training answers in 7 families | the programs are expressible, and the seed can be labelled with them automatically |
| Reading without values, then computing: 100% on trained wording, also with numbers 200x larger. End to end: 64%, then 18% | value-blind reader + executor |
| A reader that *can* see values falls to 70% on larger numbers | hiding values is a rule, not an option |
| New wording: 42% (reader) and 34% (end to end); 1 to 7 training wordings show no reliable trend | needs real language knowledge or far more variety; first gate |
| Typed inputs alone fixed numeric only (28 to 62%). Six loops cost 3x and fixed nothing | no looped or simply larger end-to-end model |
| "Most children" always picks the right tree branch when the goal is not an option | old tree scores prove nothing; new data and tests |
| Most families have 1 to 6 question templates | M3's data cannot teach instruction following |
| Letting options see each other brought nothing in M3 | the judge scores options separately |
| The 10% error target became about 19% on unfamiliar data | abstention needs its own signal for "I have not seen this" |

Probe figures come from [`results/m4-design/`](../results/m4-design/README.md) (small prototypes, one to
three runs), M3 figures from [`results/m3/`](../results/m3/README.md).

## 3. The pipeline

```text
 request: state, question, options
        |
 [1 frontend]   plain Rust. Text -> typed document: words, numbers, names, records, links
        |
 [2 reader]     network, value-blind. Typed document -> up to 4 programs with probabilities
        |
 [3 executor]   plain Rust. Each program -> a value per option, or a typed failure
        |            \
        |             [4 judge]  network, called by programs that need meaning
        |            /
 [5 decision]   merge programs, calibrate, abstain or answer, write the trace
```

### 3.1 Frontend (`foundry-ir`, no learning)

```rust
pub struct TypedDoc {
    pub tokens: Vec<Token>,     // every token keeps its byte span in the source
    pub records: Vec<Record>,   // rows: options and state lines -> named fields
    pub links: Vec<Link>,       // directed, optionally weighted: "n41 -> n73", "g1(cost=12)"
}
pub enum Token { Word(TokenId), Num(NumId), Name(NameId), Mark(u8) }
pub struct Num { pub value: Decimal, pub unit: Option<Unit>, pub span: Span }
```

- `Decimal` is an `i128` with a scale, written in-house to keep the one-dependency policy. All
  arithmetic is checked, and overflow is an error.
- `Name` is anything used as an identifier (`n33`, `Service 4`). The reader sees "name #2 of this
  request", never the characters.
- It knows general shapes only (`key=value`, `a -> b,c`, `x: k v; k v`, prose), **not dataset
  templates**. Text it cannot structure stays as words. Nothing is dropped.

### 3.2 Program language (`foundry-exec`)

Small, typed, no recursion and no user loops, so every program ends.

```text
program := pick(max|min, value, where?, else?)      best option
         | yes_no(test)                             maps to the yes / no options
         | bucket(value, bounds)                    rubric levels
value   := field(name) | ref(token) | const | self
         | add | sub | mul | div | abs | clamp
         | path_cost(from, to) | hops(from, to)     over links
         | judge(aspect)                            learned score, 3.4
test    := value (< <= > >= =) value | reaches(from, to) | and | or | not
```

`ref` points at a token of the request, so the reader copies a location and never writes a number.

| family | program |
|---|---|
| numeric (cap) | `pick(max, self, where self <= ref(cap), else abstain)` |
| tree | `pick(max, 1, where reaches(self, ref(goal)))` |
| graph | `pick(min, add(path_cost(ref(current), self), path_cost(self, ref(goal))))` |
| constrained | `pick(max, sub(mul(ref, field(quality)), ...), where and(field(cost) <= ref, ...), else abstain)` |
| ordinal | `bucket(clamp(div(add(...), ref), 0, 100), ref...)` |
| binary | `yes_no(and(field(latency) > ref, field(impact) = ref))` |
| routing | `pick(max, judge(topic))` |

(For graph, `path_cost(current, self)` stands for the direct edge; the final grammar needs an `edge`
form.) The executor returns `Ok(values)`, `Tie`, `NoneFeasible`, `TypeError`, `Overflow` or
`OverBudget`. Anything but `Ok` abstains unless the program says otherwise.

### 3.3 Reader (`foundry-model::reader`)

| part | starting point |
|---|---|
| input | word pieces + "number", "unit" and "name #k" tokens; question, state, and option *shape* (field names, first 2 options) |
| encoder | 4 layers, width 128, bidirectional, RoPE |
| decoder | 2 layers over ~40 grammar symbols plus a pointer head over input tokens |
| output rule | grammar and type mask at each step, so every program is well formed |
| search | beam of 4 |
| size | about 1-1.5M parameters (estimate) |
| loss | cross-entropy per program step; later, reward for reaching the right answer where no program label exists |

Numbers and names are replaced by type tokens **before** the network, in one function with a test:
changing any number must leave the reader's input identical. Program length does not depend on
option count, and options are not re-read for each decision step.

### 3.4 Judge (`foundry-model::judge`)

M3's `independent` scorer with one change: word-level matching between option and state (each
option word takes its best match in the state) is added to the score. Simple word overlap gets 68%
on routing where M3 got 19-30%. It is one operator in the language, so rules and meaning can be
combined: "best topic match among teams that are on call".

### 3.5 Decision layer (`foundry-s1`, extended)

- **Probability of an option** = the summed probability of the programs that choose it. Two
  readings that agree on the answer reinforce each other.
- **Three reasons to abstain:** low probability, a failed execution, or an unfamiliar request.
  Unfamiliarity starts as the share of unknown words and distance to the nearest calibration cases.
- **Calibration groups** follow the program type and whether the judge was used, not a dataset label.
- **No empty answer sets:** an empty set means abstain (closes B16).

```rust
pub struct Decision {
    pub selected: Option<OptionId>,     // None = abstained
    pub probabilities: Vec<f64>,
    pub answer_set: Vec<OptionId>,      // never empty when `selected` is Some
    pub basis: Basis,                   // Computed | Judged | Mixed
    pub abstained_because: Option<Reason>,
    pub trace: Trace,                   // program, source spans, value per option
}
```

The trace is a real gain over M3: a caller can check *why*, e.g.
`max(quality) where cost <= 48 ["cost <= 48", state 63..73]`.

## 4. Data overhaul (`foundry-data`)

M4 depends more on this than on the network. A case becomes **facts x program x wording**, and each
part is held out separately.

1. **Convert the seed.** Parse its 7 computable families into programs and keep a case only when
   running the program gives the seed's answer.
2. **Generate programs, not templates.** Sample from the grammar over varied schemas (invoices,
   incidents, schedules, networks).
3. **Reject shortcuts.** Before a family is accepted, a set of one-line rules (most children, first
   option, highest single field, word overlap) must each score near chance. The tree flaw would
   have been caught here.
4. **Vary wording widely**, including indirect and incomplete questions, and questions whose right
   response is to abstain.
5. **Real text for the judge.** 636 distinct workflow descriptions cannot teach topics. This needs
   a dataset from the owner.

**Locked tests.** M3's `test` and `ood` have been scored and are now for history only. New ones:

| split | asks |
|---|---|
| `t-same` | trained wording, new facts |
| `t-scale` | larger numbers, more options, deeper graphs |
| `t-compose` | known operations in new combinations |
| `t-wording` | **wording written by people or sources not used in training** |
| `t-judge` | meaning-only decisions on real text |
| `t-unknown` | requests the program language cannot express; the right response is to abstain |

`t-wording` is the headline number. A high `t-same` score alone means the model learned the generator.

## 5. Keep, replace, remove

| | component |
|---|---|
| **keep** | run store, seals and hashes (`foundry-core`); allocator and `foundry-mem`; overlap audit; calibration and risk maths; Burn; the one-dependency policy |
| **extend** | `foundry-s1` (3.5), `foundry-train` (reader and judge tasks), `foundry-data` (section 4), CLI: `ask`, `explain`, `data check-shortcuts` |
| **new** | `foundry-ir` (typed document, decimals), `foundry-exec` (language, type checker, executor) |
| **replace** | the M3 end-to-end scorer as the main path; it lives on as the judge and as the baseline |
| **retire** | `set` and `decoder` scorers, digit-place embeddings, TinyWorld as a benchmark. Move to `legacy` until M4 passes, then delete; tag the M3 commit first so old runs stay readable |

`foundry-ir` and `foundry-exec` do not depend on Burn: they build fast and can be tested completely
without training.

## 6. Allocator: evolves with these workloads

fslabsallocator keeps developing alongside the project, built around AI use. M4 gives it three
patterns to be built for and measured on:

| M4 workload | allocator work | roadmap | done when |
|---|---|---|---|
| Training step: the same large tensors every step | cache admission by size class, learned from the first steps | D6c | page faults per step no higher than the system allocator without huge pages (M3: 4.0M against 0.46M per run), at no more than its memory + 10% |
| Reader beam search: 4 candidates sharing a prefix | paged key/value block pool, shared and copy-on-write | D10 | beam of 4 uses under 1.5x the cache memory of one candidate |
| Serving: many short requests | a scoped arena per request, freed in one step | new, D15 | no growth over 1M requests, and faster p99 than without it |

As before, a benefit is claimed only when a run against the system allocator shows one. So far that
is true for M2 training (+23%) and not for M3.

## 7. Limits

- A request outside the language cannot be computed. It goes to the judge or abstains.
- The executor is exact, but a wrongly read question gives an exact answer to the wrong question.
  The trace, agreement between programs and abstention reduce that; they do not remove it.
- Beating M3 on the old families is mostly the executor's doing, and should be reported that way.
  The learned achievement is `t-wording` and `t-judge`.
- Everything has been CPU-only so far. A 1M+ reader is feasible to try; a larger pretrained one may
  need a GPU.

## 8. Build order

Each stage has a gate. Gates use development data; locked tests run once, at stage 6. The
thresholds are proposals to agree before starting.

| # | build | gate | if it fails |
|---|---|---|---|
| 0 | `foundry-ir`, `foundry-exec`, seed conversion | hand-written programs reproduce at least 99.9% of the 7 families in Rust; random programs never panic or hang | fix the language before any training |
| 1 | **Wording test**: ~300 questions by several authors; compare a reader from scratch, one with ~100x more wording variety, and a small pretrained encoder | at least 80% correct programs on unseen authors, 3 seeds | if only the pretrained one passes, adopt it. If none does, **stop**: ship compute behind a structured API instead of free text |
| 2 | Generator with shortcut checks; the full reader | `t-same` and `t-scale` dev sets at least 98%, `t-compose` at least 80% | narrow the language |
| 3 | Judge with word matching | beats word overlap (68%) on routing | use word overlap, or a pretrained encoder |
| 4 | Decision layer, trace | error among answered at most 10% on unseen wording, while answering at least half | abstain more; report the coverage |
| 5 | Allocator items above | section 6 | keep the current allocator settings |
| 6 | Locked evaluation, 3 seeds | M3 `independent`, word overlap and "always abstain" as baselines on the same splits | report as is |

Stages 0 and 5 do not depend on the wording test. Stages 2 to 4 do, so do not start them before it.

## 9. Alternatives not chosen

| option | why not |
|---|---|
| Scale M3 up | typed inputs and more depth left tree and ordinal unsolved; digits still fail outside the trained range |
| Looped reasoning inside the network | 3x the cost and no gain in the probe. One seed, so weak evidence, but the executor makes it unnecessary |
| Generate free-form code | needs a far larger model and a sandbox; cannot be type-checked by a mask |
| Hand-written parser only | perfect on templates, nothing on new wording. Kept as the labeller for the seed |

## 10. Owner decisions

1. **Pretrained encoder:** may stage 1 use one? It is the likeliest way through the wording gate,
   but adds an outside model and its licence, and Hugging Face is blocked in this environment.
2. **Wording:** who writes the ~300 test questions? They must not come from whoever writes the generator.
3. **Real text for the judge:** which domain, and which data may be used?
4. **Scope:** is a product that computes only over structured requests useful if the wording gate fails?
