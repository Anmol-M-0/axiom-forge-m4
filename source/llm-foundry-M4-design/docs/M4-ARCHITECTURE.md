# M4 architecture guide: read, confirm, compute

Status: **proposal, version 3.4**, 2026-12-25. The owner gave the go-ahead for stage 1 in Rust: the engine exists as
`foundry-exec`, beside this package, and is not in the foundry repository yet. Its seed check is still open. It takes in the
[second](M4-REVIEW-2.md), [third](M4-REVIEW-3.md), [fourth](M4-REVIEW-4.md), [fifth](M4-REVIEW-5.md) and [sixth](M4-REVIEW-6.md) reviews and
the language findings of the [seventh](M4-REVIEW-7.md); section 11 lists what changed.
The rule language has its own document: [`M4-LANGUAGE.md`](M4-LANGUAGE.md).

## 1. The decision

M3 asks one small network to understand a question *and* do the arithmetic, search and comparison
inside its weights. M4 separates them:

1. **Compute (the core).** A small rule language and an exact Rust executor. Usable with no model.
2. **Read.** Small networks *suggest* a program for a written question. They see that a number is
   there, never its value.
3. **Confirm.** The suggested rule is shown in plain words with its result. The caller settles it.
4. **Judge.** For matters of meaning ("which team handles this?"), a rule step calls a learned scorer.

**The main change from version 2:** a written question is confirmed by default. Answering without
asking has to be earned on unseen wording (section 8, stage 3). The core ships either way.

## 2. Evidence

| finding | consequence |
|---|---|
| M3 is near chance or the most common answer on tree, routing and ordinal; numeric falls to chance on larger numbers | calculation leaves the network |
| One small language gives the seed's answer in 51,902 of 51,906 `train` cases (147 are ties) and 700 of 700 in `val` | the seed can be computed; this does not show that a reader can find each rule |
| Ordinal weights are written into the scripts and may not be in the question | check; if absent, ordinal needs a caller-written rule |
| Value-blind reading + exact code: 100% on trained wording at any number size | the network never sees values |
| New wording: 52% from scratch, 83% with word vectors (74-92% allowing for only 50 wordings) | vectors help |
| **A keyword rule also gets 83%** | the test is too easy; a harder one comes before the choice of reader |
| Three readers that agree: 75% answered, 4.3% wrong (range 0.2-11%) | promising, not proven |
| All three read "return the top value" as minimum, every time | agreement cannot replace confirmation |
| When readers disagree, the right rule is among their suggestions 69% of the time | always offer "none of these" |
| Over all questions it is among them 89% of the time (range 79-98%), and 75% of questions get one suggestion only | always show a contrasting rule; that alone gives 91% |
| Routing by word meaning, untrained: 84%; word overlap 67%; M3 19-30% on another split | baseline for the judge, but 16% wrong is far above target |
| The prototype language accepted bad input silently in at least seven ways, and its two successors still let a misspelling change the winner | strict rules and input, with cases that are shown to catch a broken executor |

Sources: [`results/m4-design/`](results/m4-design/README.md) and [`results/m3/`](results/m3/README.md).
All M4 figures are from small prototypes. The wording test covers one kind of question, five
operations, and wordings by one author.

## 3. The engine

```text
 written question ─> [frontend] ─> [readers] ─> suggested rules ─> [confirm] ─┐
                                                                              v
 rule from the caller ─────────────────────────────────────────────────> [checker] ─> [executor] ─> decision
                                                                                         │   ^
                                                                                         v   │
                                                                                       [judge]
```

To show results, the engine runs each suggestion through the checker and executor before asking.

### 3.1 Language and executor (`foundry-exec`)

Exact numbers with units, no loops or recursion, a step limit, and a named outcome for every failure.
Full rules: [`M4-LANGUAGE.md`](M4-LANGUAGE.md). Agreed cases: [`spec/cases.json`](spec/cases.json).

| family | rule |
|---|---|
| numeric (cap) | `pick(max, [field(value)], where field(value) <= param(cap), else abstain)` |
| numeric (nearest) | `pick(min, [abs(field(value) - param(target)), field(value)])` |
| ranking | `pick(max, [field(quality) - literal(0)*field(cost) - ...])` |
| constrained | the same, `where field(cost) <= fact(cost) and ..., else abstain` |
| tree | `only(reaches(field(id), fact(goal)))`; all nodes should be listed |
| graph | `pick(min, [edge(fact(current), field(id)) + path(field(id), fact(destination))])` |
| ordinal | `bucket(clamp((0.55*amount(fact(severity), /100) + ...) / 1.1, 0, 100), [...])` |
| binary | `yes_no(fact(latency) > literal(0) and fact(impact) is literal(1))` |
| routing | `pick(max, [judge()])` |

**Direct use:** `foundry decide --program FILE` and a Rust API take a rule and typed facts. No model,
no calibration, no wording risk.

### 3.2 Frontend (`foundry-ir`, no learning)

Turns text into words, values with units, names, records and links. It knows general shapes
(`key=value`, `Label: k v; k v`, `a -> b,c`), not dataset templates.

- **Named parameters leave the phrase.** "Stay within the cap. Parameters: cap=48; floor=9" becomes the
  phrase "stay within the cap" plus named values. Their order then cannot matter.
- **Nothing is dropped silently.** Text it could not read is listed. If that text contains a number or a
  field name the rule uses, the engine does not answer.
- Comparison signs, units and scales are kept with the value, and so is the original text.
- All nodes are listed whenever the text gives each its own line. The list is final, so a mistyped link stops
  the program. Without it, the decision carries the warning `nodes not listed`, and the user sees it.
- With a schema, fields such as versions, dates and codes are marked as names, and the texts a field may hold are listed as
  `values`. A misspelled text then stops the program instead of ruling the option out.
- An option without a route carries the warning `no route: b`. Warnings are always shown with the answer.

### 3.3 Readers (`foundry-model::reader`)

| part | starting point |
|---|---|
| words | pretrained 300-d vectors (projected), plus a learned part for words seen in training |
| numbers, names | "a number", "name #2"; never the value or the characters |
| encoder | 2-4 layers, width 64-128 |
| output | rule steps, limited by grammar and types, with pointers to literals, parameters, fields and facts |
| copies | three seeds in one batch; their different readings become the suggestions |

Two baselines are always reported beside them: the keyword rule from the second review, and one reader.
If the keyword rule is as good on the harder test, ship the keyword rule. Compare them **with the same number
of suggestions shown**: offering both "max" and "min" when no keyword appears, the keyword rule includes the
right rule in 100% of the current test with 1.4 suggestions on average, against 89% with 1.3 for the readers.
It was written after seeing that test, so this flatters it.

**Trust boundary.** The rule comes only from the *question*. State and options are data. The reader does
see field names, and those are data too, so:

- with a schema from the caller, only its field names reach the reader; this is the recommended use;
- without one, names must be short and plain (at most three words, letters only), or they are shown to
  the reader as "field #n";
- a duplicate field stops the program, so appended text cannot override a value.

A false *value* in the data can still change an answer. No reader design prevents that; the trace shows
which values were used.

**Word vectors.** `en_core_web_lg` 3.8.0 vectors: CC0, inside an MIT package. Keep the ~50,000 most
common words as 8-bit values, about 15 MB, stored as data with hash and origin. The reduced table is
untested; check that opposites such as `above` and `below`, or `top` and `bottom`, stay apart.

### 3.4 Judge (`foundry-model::judge`)

Each word of an option takes its best match in the state; the option's score is the mean, rounded to a
whole number from 0 to 1,000,000. It can rank options, but never enters exact arithmetic.
"Best match among teams on call" is a judged score with an exact `where`.

If the best two scores are closer than a margin set on held-out topics, the result is **Confirm** with
both options. The margin is chosen to keep wrong answers within the owner's target.

### 3.5 Decision layer (`foundry-s1`, extended)

| situation | result |
|---|---|
| rule from the caller, outcome `Ok` | **Answer** |
| written question, phrase not confirmed | **Confirm**: each suggestion in plain words with its result, at least one contrasting rule, and "none of these" |
| written question, stage 3 gate passed, readers agree, risk within target | **Answer** |
| judged scores too close | **Confirm** between the options |
| any other outcome (`Tie`, `Missing`, `TypeError`, ...) | **Abstain**, with that reason and what would fix it |

**What a contrasting rule is**, per kind of question. Proposed; only the first row was tested:

| rule | contrast |
|---|---|
| highest, lowest, nearest, cap, floor | the opposite direction or side |
| weighted ranking | the same with the sign of one weight changed: the term whose words the reader was least sure of |
| ranking with limits | the same without the limit, or with it on the other side |
| tree | the option that is the goal itself, instead of the one that leads to it |
| graph | the next link only, instead of the whole route |
| yes or no | `and` for `or`; for a single test, the opposite sign |
| judged | no other rule: the second-best option is shown as a result |

Each of these can be written in the language; the first proposal for trees, "most children", could not, because nothing in
it counts.

**Say what the rule ignores.** Named parameters and literals that the rule does not use are listed under it: "not used:
cap = 48". A misreading often shows there first, and it takes no model: compare the rule with the question. Untested.

**Never one rule alone.** When all readers agree there is only one suggestion, and for "return the top value"
it is the wrong one. So every suggestion is shown with its opposite (highest and lowest, cap and floor), with
the words that differ marked. On the current test this lifts the right rule being offered only from 89% to
91%, because other misreadings remain: it makes agreed errors visible, but does not replace "none of these".

Showing results can also mislead: a user may pick the answer they expected instead of the rule they meant. The
mock-up test therefore compares questions with and without results, and the better form is built.

If all suggestions give the same result on this data, the question shows a small made-up case that
separates them, so that a confirmation settles the rule and not just this answer.

```rust
pub enum Outcome {
    Answer  { option: OptionId, basis: Basis, confidence: Option<f64> }, // Computed | Judged | Mixed
    Confirm { choices: Vec<Choice> },             // rule, plain sentence, result; the UI adds "none of these"
    Abstain { reason: Reason },
}
pub struct Decision { pub outcome: Outcome, pub trace: Trace } // rule, sources, values, options ruled out, warnings
```

`confidence` is empty for a rule the caller wrote or confirmed. For a read rule it is about the
*reading* only. Calibration uses only wordings absent from training. There are no empty answer sets any
more (closes B16).

### 3.6 Rulebook (optional, stage 6)

A confirmed phrase can be stored and reused without asking again. Design and limits:
[`M4-PHRASE-LEARNING.md`](M4-PHRASE-LEARNING.md), with these corrections:

- The key is the phrase *after* named parameters are taken out, with inline numbers blanked, plus the
  schema and language version.
- Stored rules use `param(name)`, never a position in the parameter list.
- **Strict** mode only: every new phrase is confirmed once. Asking only on disagreement would have let
  "return the top value" run backwards forever.

It is worth building only if real phrases repeat, and that has not been measured.

## 4. Data (`foundry-data`)

A case becomes **facts x rule x wording**, each held out separately.

1. **Convert and correct the seed.** Relabel the 4 wrong ordinal cases and mark the 147 ties. Keep the
   original file untouched beside it.
2. **Generate rules** from the grammar over many schemas, including new field names.
3. **Reject shortcuts.** One-line rules (first option, most children, highest field, word overlap, and
   the *keyword rule*) must score near chance, or the build fails.
4. **Wording** where the keyword does not give the operation away: "above the cap" against "within the
   cap", negation, indirect phrasing, plus vague and unanswerable questions.
5. **Real text for the judge.** The seed has 636 distinct workflows.

| locked test | asks |
|---|---|
| `t-scale` | trained wording, larger numbers, more options, deeper graphs |
| `t-compose` | known operations and fields in new combinations; new field names |
| **`t-wording`** | **wording by people not involved in training data: the headline** |
| `t-judge` | meaning-only decisions on unseen topics |
| `t-refuse` | vague, contradictory or unsupported requests; right result is confirm or abstain |
| `t-inject` | instructions in state, options *and field names*, and duplicate fields; rule and answer must not change |

M3's `test` and `ood` have been scored and are for history only.

**Unseen wordings are needed four times, with no overlap in wording or author:** choosing checkpoints,
the stage 3 gate, calibration, and the locked test. Report rule right, share answered, wrong among
answered, and right rule among the suggestions, each with a range that counts wordings, not rows.

## 5. Keep, replace, remove

| | component |
|---|---|
| **keep** | run store, seals and hashes; allocator and `foundry-mem`; overlap audit; calibration maths; Burn; the one-crate dependency policy |
| **extend** | `foundry-s1`, `foundry-train`, `foundry-data`; CLI: `decide`, `ask`, `explain`, `data check-shortcuts` |
| **new** | `foundry-exec`, `foundry-ir`; word-vector import with hash and licence record |
| **retire** | M3 scorers, digit-place embeddings, TinyWorld as a benchmark. Tag the M3 commit first, keep `independent` as the baseline until stage 7, then remove |

`foundry-exec` and `foundry-ir` do not depend on Burn, so they build fast and test without training.

## 6. Allocator: evolves with these workloads

fslabsallocator keeps developing alongside the project, built around AI training and inference:

| M4 workload | allocator work | roadmap | done when |
|---|---|---|---|
| Training: the same large tensors each step | learn which sizes to cache from the first steps | D6c (next) | page faults no higher than the system allocator without huge pages (M3: 4.0M against 0.46M per run); and the time per step no worse than the system allocator beyond the spread of at least five interleaved rounds; peak memory on M3 within +10% of the system allocator (now +6%), and on M2 below today's 78 MiB (system: 53) |
| Serving: many short requests | an arena per request, freed in one step | D15 | no growth over 1M requests and faster p99 than without it |
| Word vectors: one read-only table shared by all threads | read-only region on huge pages, kept out of the caches | D16 | lookups measurably faster than a plain allocation, beyond the spread between runs, with no extra memory; if not, drop it |
| Rulebook: small, long-lived, growing slowly (only with stage 6) | keep it apart from request memory | D17 | memory flat over 1M requests, and lower than the system allocator |

D8 and D9 (device core, mock backend) and D10 (key/value pool) stay on the roadmap for GPUs and text
generation. M4 does not need them, so they follow D6c. A benefit is claimed only when a run against the
system allocator shows it: true for M2 training speed (+23%), not for M3.

## 7. Risks and limits

- **Confirming costs the user effort.** Without repeated phrases, every written question costs one step.
- **People can confirm the wrong rule.** How often is unknown, and no test has measured it yet.
- Indirect wording, new field names and longer rules are unsolved or untested.
- Strict input rules will reject some data that a person would accept. That is intended; the reason must
  say what to fix.
- The language has no dates, sums over records or multi-part questions. Those must be refused.
- High scores on the old families come from the executor, and must be reported that way.
- English only, and CPU only so far.

## 8. Build order

Gates use development data; locked tests run once, at stage 7. Thresholds are proposals.

| # | build | gate | if it fails |
|---|---|---|---|
| 1 | Language, checker, executor, `decide` | [language acceptance](M4-LANGUAGE.md#5-acceptance-for-stage-1): all cases, corrected seed, deliberate breaks caught, a million random rules | fix the language first |
| | **First usable release: structured decisions, no model** | | |
| 2 | Rule generator with shortcut checks; wording by several authors | every one-line rule near chance, including the keyword rule | rewrite the data |
| 3 | Frontend, readers, and confirm | **first, with a mock-up and no model:** after a pilot, about 80 people with 8 questions each settle at least 95% correctly, at 95% confidence with the method below, with and without results shown, including ones where the right rule is not shown | redesign the question; until it passes, ship stage 1 only |
| | | **to suggest:** right rule among the suggestions at least 90% of the time, at 95% confidence with one question per wording, and better than the keyword rule with as many suggestions | ship the keyword rule, or stage 1 only |
| | | **to answer without asking:** at least 60% answered, and wrong at most 5% at 95% confidence | keep confirming every question |
| 4 | Judge | untrained matching reproduced in Rust; wrong at most 5% among answered on unseen topics, with the share answered reported | always confirm judged decisions |
| 5 | Calibration, `t-inject` and `t-refuse` dev versions | injected text changes no rule and no answer | fix the frontend before stage 7 |
| 6 | Rulebook, only if real logs show at least 80% of decisions reuse a phrase | a stored phrase gives the same rule for any numbers and any parameter order | leave it out |
| 7 | Locked evaluation, 3 seeds | against M3 `independent`, the keyword rule and a single reader | report as is |

Allocator work (section 6) runs from stage 1, measured on each stage's workload. Stage 4 can start once
stage 1 is done.

**The two gates above need numbers of their own** ([`gates.py`](results/m4-design/review6/gates.txt)).

*People.* To show 95% right at 95% confidence takes 59 independent answers with no mistake, or 124 with two. Version 3.2
planned 20 people with 6 to 10 questions. That is too few: with 120 answers, people who are really 98% right pass 31%
of the time even if every answer is independent. Answers from one person go together, so they are counted like this:
divide the answers and the mistakes by the measured design effect, never less than 1.5, and take the one-sided 95%
Clopper-Pearson bound.

| people x 8 questions | passes if really 95% (should be at most 5%) | 97% | 98% | 99% |
|---:|---:|---:|---:|---:|
| 20 | 1% | 8% | 25% | 57% |
| 40 | 3% | 29% | 59% | 87% |
| 60 | 3% | 36% | 71% | 94% |
| **80** | 2% | 49% | **85%** | 99% |

So: a **pilot** with about 20 people first, to find bad questions and measure how alike one person's answers are. It
decides nothing. Then the gate, once, with about 80 new people. The figures assume a correlation of 0.1 within a person;
the pilot replaces that guess.

*Suggestions.* One question per wording, because questions with the same wording go together. For an 80% chance to pass
the 90% gate, a reader that is really 95% right needs about 180 wordings, 93% needs 550 and 91% needs 5,400. The 91%
measured today has a range of 82-98%, so it does **not** pass, and more questions will not fix that: the reader or the
suggestions must get clearly better first.

The mock-up test can start now: it needs no code from the other stages. It comes first because confirming is the
default, so nothing else catches a reader's mistake.

**How many questions?** About 300 are enough to start stage 3 with confirming on. Answering without asking
needs far more: with 60% answered, 300 questions give 180 answers and allow 3 wrong, and a system that is
really 2% wrong passes only half the time. 500 questions allow 8 wrong and it passes 85% of the time.

## 9. Alternatives not chosen

| option | why not |
|---|---|
| Scale M3 up, or loop inside the network | tree and ordinal stayed unsolved; looping cost 3x for no gain (one seed) |
| Answer whenever three readers agree (version 2) | all three can agree on the opposite, and the 4.3% is too uncertain |
| Ask only when readers disagree | never catches agreed errors |
| Large pretrained model from the start | word vectors get part of the way for ~15 MB; it stays the fallback at stage 3 |
| Drop options with missing fields (version 2) | one misspelling silently changes the winner |
| Hiding random words in training | helped with one seed, not with the next, and hurt with vectors |
| Generate free-form code | needs a larger model and a sandbox; cannot be checked before running |

## 10. Owner decisions

Stage 1 needs none of these.

1. **Domain:** which real decisions come first? It sets the schemas, wording and judge text.
2. **Wording:** who writes the ~300 starting questions? Several people, not the generator's author. Is
   the larger set, for answering without asking, worth collecting?
3. **Error target:** is 5% wrong among answered right?
4. **Word vectors:** is a 15 MB public table acceptable?
5. **Rulebook:** are there real request logs to measure how often phrases repeat? Who may confirm for a team?

## 11. What the reviews changed

| version 2 | version 3 | reason |
|---|---|---|
| Answer when three readers agree | confirm by default; answering must be earned | agreed errors, small test |
| Readers judged against training from scratch | against a keyword rule on harder wording | the rule matches them |
| Units dropped; limits lose their direction | both kept; mismatches are errors | silent wrong answers |
| Missing field removes the option | stops the program | a misspelling changed the winner |
| Literals by position only | named parameters | order changed the phrase and the pointer |
| `literal` numbers only; constants unclear | quoted text allowed; `const` only from the caller | the spec contradicted itself |
| Judge score mixed into exact numbers | separate type, with a margin | exactness and close calls |
| Stage 2 needed stage 3's generator | generator first | build order |
| One set of ~300 questions for every use | four separate sets, sized by the claim | leakage and weak gates |
| Judge must beat the untrained version | must also meet the error limit | 16% wrong |
| `t-inject` covers text | also field names, duplicates and the answer | gaps in the test |
| D16 passes with no improvement | must be measurably faster | the target could not fail |

From version 3 to 3.1 (fourth review):

| version 3 | version 3.1 | reason |
|---|---|---|
| one agreed suggestion shown alone | always with a contrasting rule | the agreed error was still easy to accept |
| people's accuracy tested at stage 5 | first gate of stage 3 | confirming ships at stage 3 |
| "better than the keyword rule" | with the same number of suggestions | the comparison was uneven |
| language gaps | [language 3.1, section 6](history/M4-LANGUAGE-v3.1.md#6-what-changed-from-version-3) | wrong answers, crashes, thin cases |
| D6c memory "within +10%" | stated per workload | M2 is at +48%, M3 at +6% |

From version 3.1 to 3.2 (fifth review):

| version 3.1 | version 3.2 | reason |
|---|---|---|
| nodes without links are listed | all nodes, and the list is final | a mistyped link still changed the winner |
| contrasting rule only defined for highest/lowest and cap/floor | one per kind of question, untested | five families had none |
| gates for people and for suggestions without a sample size | at 95% confidence, by person or wording | a handful of right answers would have passed |
| results always shown beside the rules | tested with and without | they may steer the choice |
| language gaps | [language 3.2, section 6](history/M4-LANGUAGE-v3.2.md#6-what-changed-from-version-31) | wrong answers, crashes, step count, thin cases |

From version 3.2 to 3.3 (sixth review):

| version 3.2 | version 3.3 | reason |
|---|---|---|
| people gate with about 20 people | a pilot, then about 80 people, with the counting stated | 20 pass 25% of the time when really 98% right |
| suggestion gate "counted by wording" | one question per wording, with the numbers needed | at 91% it would take 5,400 wordings |
| tree contrast: most children | the option that is the goal | the language cannot count |
| a value the rule ignores went unmentioned | "not used: cap = 48" | a cheap sign of a misreading |
| D6c judged on faults and memory | also on time per step | it could pass without being any faster |
| language and seed check gaps | [language, section 6](M4-LANGUAGE.md#6-what-changed-from-version-32) | wrong answers without a warning; a check that could not fail |

From version 3.3 to 3.4 (seventh review, language part only):

| version 3.3 | version 3.4 | reason |
|---|---|---|
| working values "never overflow" | every step must fit in the stated range | no fixed number of bits is enough for a chain of products |
| no limits on the size of a request | a table of limits, and the outcome `TooLarge` | one request could use up memory or time |
| request and result not written down | strict JSON with schemas and a version | two implementations must agree on them |
| no Rust | stage 1 started | the owner's go-ahead |

Review 7 also asks for a larger pool of questions in the people test. That is **not** settled here.

Earlier versions: [version 3.3](history/M4-ARCHITECTURE-v3.3.md), [version 3.2](history/M4-ARCHITECTURE-v3.2.md), [version 3.1](history/M4-ARCHITECTURE-v3.1.md), [version 3](history/M4-ARCHITECTURE-v3.md), [version 2](history/M4-ARCHITECTURE-v2.md), [version 1](history/M4-ARCHITECTURE-v1.md).
