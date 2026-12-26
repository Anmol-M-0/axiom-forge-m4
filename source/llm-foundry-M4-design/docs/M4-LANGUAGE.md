# M4 rule language, version 3.4

Status: **proposal, now also in Rust**, 2026-12-25. This is stage 1 of [the guide](M4-ARCHITECTURE.md). A Python
[prototype](results/m4-design/review7/lang34.py) and the Rust engine (`foundry-exec`) both pass all 494 cases in
[`spec/cases.json`](spec/cases.json) and 82 whole requests in [`spec/requests.json`](spec/requests.json), and give the same
bytes on a million random requests. **It has not run on the seed data**; the script for that is ready (section 7).
Section 8 lists what changed from [version 3.3](history/M4-LANGUAGE-v3.3.md).

**Principle: never guess.** Input the engine cannot use stops the program with a reason.

## 1. Programs

```text
program := pick(max|min, [value, ...], where test?, else abstain?)
         | only(test, else abstain?)              exactly one option should pass
         | yes_no(test)                           both "yes" and "no" must be offered
         | bucket(value, [(label, bound), ...])   lower bounds, rising; the chosen label must be offered
bound   := const(number) | literal(position) | param(name)
value   := field(name) | field(id)                of the option being scored
         | fact(name)                             of the state
         | param(name)                            a named value in the question: "cap=48"
         | literal(position)                      a number or quoted text in the question
         | const(number)                          not in the question; see below
         | add sub mul div abs neg clamp
         | amount(value, unit)                    the plain number, in the unit named
         | edge(from, to) | path(from, to)        link cost, cheapest route
         | judge()                                a learned score for this option
test    := < <= > >= | is | within(value, limit) | reaches(from, to) | and or not
```

- In `pick`, later values break ties in the same direction; use `neg` for the other one.
- `only` replaces version 2's `pick(max, [1], where ...)`.
- `const` is refused in a program from a reader, **band bounds included**. Only a caller may write numbers
  that nobody can see in the question. A reader can still *build* some, such as `cap / cap` for 1, so the
  plain-sentence form must show every step. A `const` is a plain value, never a limit such as `<= 10`.
- Every program states its origin, `caller` or `reader`. **No origin means `reader`**, the restricted one.
- `field(id)` is the option's own id. The data may not contain another field called `id`.
- Programs are written as nested JSON lists: `["pick", "max", [["field", "quality"]], null, "abstain"]`.
  Numbers inside `const` are written as text, so no JSON reader can round them.
  The language version is part of every request (section 5) and is stored in each run's seal.

### Input

```text
input  := { facts, params: [[name, value] or [name, value, "name"], ...],  literals: [text, ...],
            nodes: [name, ...],  links: [[from, to, cost], ...],  options: [option, ...],
            values: [[name, [text, ...]], ...],
            origin: "caller" | "reader",  budget: 1..100000 }
option := { id, fields: like facts, judge: 0..1000000, abstain: true | false }
```

Every value is text. Every key may be left out except an option's `id`. **An unknown key, a wrong shape or
`null` is `BadInput`**, so a misspelled key cannot be overlooked. At most one option may be the abstain option.

`values` lists the only texts that a fact, parameter or field may hold, such as `["region", ["EU", "US"]]`. **The list is
final**, like `nodes`: a value outside it is `Missing`, even if the rule does not use it, and so is a list for a name that
nothing has. **The other side of `is` is held to the list too**: a `literal`, or a field, fact or parameter that has no list of
its own, must be on the list of the name it is compared with. So `fact(where) = "E U"` stops the program instead of matching
nothing. Two names that both have lists are each held only to their own. An option's own id, `field(id)`, is not held to a
list. The abstain option is never scored, so its fields are not checked. Texts are compared as `is` compares them, by
their text and not their size. Without a list, a misspelled text only makes the test fail.

## 2. Values

| kind | rule |
|---|---|
| number | an exact fraction, top and bottom at most 2^127-1 in size, so the lowest `i128` is refused and `neg` always fits; `1,000` is read; `1,00`, `1234,567`, `0,123` and `007` are not. At most 200 characters and 76 digits, not counting zeros at the end of a decimal part (a 0 in front of the point does count). Never a float |
| unit | kept with the number: `900 ms`, `50%`, `$48`, `48 USD`. `ms`, `s`, `min` and `h` convert; nothing else does. Any other unit needs a space: `7 kg` is a number, `7c` and `48USD` are text |
| scale | `7/10` is 7 on a scale of 10, not 0.7. A scale of 0 is not a number. Scales are the same when they are equal in lowest terms: `/3.50` is `/7/2` |
| limit | `<= 10` in the state stays a limit. It can be compared, not calculated with |
| text | compared by `is`, ignoring extra spaces and the case of A-Z. Only space, tab and line ends count as space |
| name | what `edge`, `path` and `reaches` take, and what `field(id)` is. A value read from data keeps its original text, so `9` or `7c` can name a node. A computed number cannot. A value marked `"name"` in the input is only a name, never a number. `is` with a name on one side compares names: `1` is not `1.0` |
| judged score | a whole number from 0 to 1,000,000. It can rank options or be compared with a plain number, and nothing else |

- Adding or comparing needs the same unit and scale; otherwise `TypeError`. So `50%` against `50`, and
  `5/10` against `7/100`, are errors, not answers.
- Multiplying allows a unit on one side only. Dividing equal units gives a plain number.
- **Mark versions, dates and codes as names**: `["version", "1.10", "name"]`. Unmarked, `1.10` equals `1.1`.
- A percentage is only a unit: 10% times 200 is 2000%, not 20.
- **Overflow: every step must fit.** The result of each program step, in lowest terms, must have a top and bottom of at most
  2^127-1, and so must a time once turned into ms; otherwise the program stops with `Overflow`. The *final* answer being small
  does not help: `((2^100 * 2^100) * 2^100) / 2^200` stops at its first multiplication.
- **So 256 bits are always enough**, and no implementation needs numbers of any length. Between two results that fit, a
  product is below 2^254, a sum of two products below 2^255, a comparison below 2^254. A number read from text has at most 76
  digits, below 2^253. The factor to ms is at most 3,600,000.
- A number with more digits, or that does not fit, is "too large to store". That is an `Overflow` only if the rule uses it as a
  number; its text still works as a name.
- Rules that mix units on purpose, such as "quality - 3*cost - latency", must say so with
  `amount(field(latency), ms)`. The plain-sentence form shows it.
- `cost <= fact(cost)` works when the state says `cost = 10` or `cost <= 10`. If it says `>= 10`, that
  is a `TypeError`. `within(cost, fact(cost))` takes the direction from the state.
- A limit stands on the right-hand side, and its sign must match the rule's exactly: `<` against `<= 10` is
  a `TypeError` too. A judged score stands on the left.

## 3. Outcomes

| outcome | when |
|---|---|
| `Ok` | one option, or the answer of a `yes_no` or `bucket` |
| `Tie` | several options are equal; all are listed, in the order of the options |
| `NoneFeasible` | no option passed. Carries the abstain option when the rule has `else abstain` |
| `Missing` | a fact, parameter, literal, node, score, needed field or answer option is absent, a value is not among the listed ones, or there are no options to score |
| `Duplicate` | the same field, fact, parameter, node, link or option id twice, even with equal values, or two abstain options. Spellings that differ only in case or spaces count as the same |
| `TypeError` | units, scales, limits or kinds do not fit |
| `NoPath` | no link or route, where that leaves the answer open, outside `pick` and `only` |
| `NoBand` | the score is below the lowest band |
| `TooLarge` | the request is past a size limit (section 5) |
| `BadInput` | the request or the input has the wrong shape or an unknown key |
| `DivByZero`, `Overflow`, `NegativeCost`, `OverBudget`, `BadProgram` | as named |

- **Only two things rule out a single option:** failing the `where` test, and having no path. Anything
  else stops the program. An option that fails the test does not need its values, so a missing field there
  is not an error; a missing field in the test is.
- **An unknown node is `Missing`**, in `edge`, `path` and `reaches`. If the input has `nodes`, that list is
  final: a link that names anything else is `Missing` too. Two spellings of a node are `Duplicate`.
- **Without `nodes`, a mistyped link cannot be seen.** The result then carries the warning `nodes not listed`.
  The frontend must list the nodes whenever the text gives each its own line.
- Every option that was ruled out is listed with its reason.
- **An option without a route carries a warning**, `no route: b`, in the order of the options and after `nodes not listed`.
  It may be a real dead end or a link typed to another listed node. A `reaches` that is false gives no warning.
- `yes_no` needs both answers among the options, and says so before the rule runs. `bucket` needs only the label it
  chooses: the seed asks with five bands and offers three.
- **Any outcome other than `Ok`, `Tie` or `NoneFeasible` carries nothing but its reason:** no pick, no ruled-out options,
  no warnings. What was found before the error would depend on the order of the options.
- `and` and `or` always evaluate every part, so a missing fact cannot hide behind a true one.
- **Inside a test, no path means "unknown".** One true part settles `or`, one false part settles `and`;
  otherwise the whole is unknown, also under `not`, and the option is ruled out as `NoPath`. To treat a
  missing route as "false", write `reaches`. Any other error comes before `NoPath`.
- The abstain option is marked by the caller. The text frontend marks it only when the *whole* option
  matches a fixed list. It is never scored, and `bucket` and `yes_no` cannot pick it.
- **Order of errors:** the request (its size, then its JSON and nesting, its keys, its language version), origin, the other size limits, program, then the input (its shape, facts, params, literals, nodes, links,
  options, values, both answers of a `yes_no`), then the rule in option order and program order. The first one is reported.

## 4. Checks before running

Known steps, argument counts, tests where tests belong, `field` and `judge` only inside `pick` or
`only`, no `const` from a reader, band labels that are text and all different, and at most 64 levels of nesting.
Before the rule runs, link costs must be plain numbers, not negative: the route search is wrong with
negative ones. Bounds may come from the question, so their order is checked when the rule runs.

A run may take 100,000 steps: one for each program step carried out, and once for each goal of `path` or
`reaches`, one for every node with a route to it and one for every link into those nodes. This count
comes from the graph, not from the search, so every implementation agrees. 

**Routes and overflow.** If there is no route, `path` gives `NoPath`. Otherwise it gives `Overflow` if, for *any* link into
a node that has a route to the goal, the cost of the link plus the cheapest cost from that node does not fit, even when a
cheaper route exists. That does not depend on the search either. `reaches` adds nothing up.

## 5. Requests, results and limits

A request is one JSON document, and so is a result. [`request.schema.json`](spec/request.schema.json) and
[`result.schema.json`](spec/result.schema.json) give the shapes; the schemas cannot express every rule here.

```text
request := {"language": "3.4", "program": program, "input": input}          exactly these three keys
result  := {"language": "3.4", "outcome": ..., "picked": [id, ...], "excluded": {id: "test" | "NoPath", ...}, "warnings": [...]}
```

- **Strict JSON:** UTF-8 without a byte order mark; no key twice in one object, also when one is written with escapes; no
  half of a surrogate pair; no `NaN` or `Infinity`; at most 100 levels of lists and objects. Anything else is `BadInput`.
- Whole numbers are written without point or exponent, in at most 18 digits. `1.0` is not a whole number.
- Another language version is `BadProgram`. An engine does not guess what an older program meant.
- **A result is the same bytes everywhere:** keys in the order above, no spaces, options in the order given, and only `"`,
  `\` and characters below U+0020 escaped (`\b \f \n \r \t`, else `\u001f`). A reason in words may go beside it, not in it.

**Size limits.** One past any of them is `TooLarge`, before the program or the input is looked at. A part of the wrong
shape is not counted; the later checks refuse it.

| what | most |
|---|---:|
| the request | 4 MiB (4,194,304 bytes) |
| any one text, keys included | 4,096 bytes of UTF-8 |
| lists in the program, the outermost included | 10,000 |
| facts; params; literals; names in `values`; fields of one option | 1,000 each |
| options; nodes | 10,000 each |
| links; fields of all options together; texts in `values` together | 100,000 each |
| program steps in a run | 100,000. `budget` can lower this, not raise it |

The limits bound memory and work, not the clock. Stopping a request after a time, or because the caller left, is the
host's task, and is not an outcome of the language.

## 6. The engine in Rust

`foundry-exec` in the bundle: one library and one command, no dependencies, no `unsafe`. Its tests hold copies of the two
case files. It is a separate package until the LLM Foundry repository is at hand; there it becomes the `foundry-exec` crate of
the guide.

## 7. Acceptance for stage 1

| | check | Python | Rust |
|---|---|---|---|
| 1 | every case and request in `spec/` gives the stated result. A new rule needs a new case first | done | done |
| 2 | **the corrected seed** (below) | **not run: no data** | **not run** |
| 3 | a million random requests without a crash or hang, most of them reaching a decision | done; 88% decide on 200,000 undamaged programs | done |
| 4 | a broken executor is noticed | 65 breaks by hand, 820 automatic; 8 not noticed, none can change a result | 545 automatic breaks; 6 not noticed, none can change a result |
| 5 | Rust and Python give the same bytes on random requests, one in ten damaged as text | done, one million | done |

The scripts and their output are in [`review7/`](results/m4-design/review7/README.md).

**Not done: the seed.** `data/decisions/` was not in the package. The corrected seed must give `Ok` or `NoneFeasible` with the
label, or a `Tie` that contains it. It is known to have 147 ties and 4 wrong labels. `seed34.py` also compares each answer with
`ceiling.py`, kept separate so that the executor is not its own judge. It passes only if the rows and ties per family and the
four wrong labels are exactly those expected, and every line could be read. From the package root:

```bash
python3 docs/results/m4-design/review7/seed34.py /path/to/data/decisions/train.tsv --expect train
```

It also answers the open questions: which rules need `amount`, whether options lack fields, the abstain
wordings, whether ordinal questions state their weights, leading zeros, and nodes without links or a line.

**Known limits**

- `12/24` is 12 on a scale of 24 and `1.10` equals `1.1` unless the caller marks them as names. The
  language has no dates.
- **A mistyped link can still change the winner.** Without a list of nodes there is only the warning. With one, a link
  typed to *another listed node* gave another winner in 9.6% of 20,000 made-up questions: half carry a warning, and
  4.8% carry none, because every option still has a route. Nothing in the input shows that such a link is wrong.
- A misspelled text rules an option out without a warning unless its values are listed. A wrong but listed value, a
  wrong number and a missing link to a node that has another cannot be seen at all.
- The cases, prototype, breaks and Rust have one author. A rule that was misunderstood is wrong in all four.

## 8. What changed from version 3.3

| version 3.3 | version 3.4 | why |
|---|---|---|
| "working values never overflow", with 256-bit integers | every step must fit, not only the last | a chain of products needs any number of bits ([Review 7](M4-REVIEW-7.md)). The review leaned towards numbers of any length; this is the cheaper choice, and it gives up answers whose *steps* are huge |
| 200 characters for a number | also 76 digits | 200 digits do not fit in 256 bits |
| "any route sum towards the goal" | which sums is stated | two searches could look at different sums |
| no limits on size | a table of limits, `TooLarge` | a large request could use up memory or time |
| `budget` could be any size | at most 100,000 | the input could switch the guard off |
| the request and result were not written down | strict JSON, a version, results that are the same bytes | two implementations must agree on what they are sent, too |
| only a `literal` was held to a list of values | also a fact, param or field without its own list | a misspelled fact matched nothing, in silence |
| Python only | Python and Rust | stage 1 started |
| 420 cases, 753 breaks | 494 cases and 82 requests, 885 breaks | the new rules |

Earlier: [version 3.3](history/M4-LANGUAGE-v3.3.md), [version 3.2](history/M4-LANGUAGE-v3.2.md), [version 3.1](history/M4-LANGUAGE-v3.1.md), [version 3](history/M4-LANGUAGE-v3.md).
