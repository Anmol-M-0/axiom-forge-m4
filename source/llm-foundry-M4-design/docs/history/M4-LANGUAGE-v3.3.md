# M4 rule language, version 3.3

Status: **proposal**, 2026-12-24. This is what stage 1 of [the guide](M4-ARCHITECTURE.md) builds. A
Python [prototype](results/m4-design/review6/lang33.py) passes all 420 cases in
[`spec/cases.json`](spec/cases.json) and 200,000 random programs without a crash. **It has not run on the
seed data**; the script for that is ready (section 5). **No Rust has been started; that waits for the
owner's go-ahead.** Section 6 lists what changed from [version 3.2](history/M4-LANGUAGE-v3.2.md).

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
  The language version is stored in each run's seal.

### Input

```text
input  := { facts, params: [[name, value] or [name, value, "name"], ...],  literals: [text, ...],
            nodes: [name, ...],  links: [[from, to, cost], ...],  options: [option, ...],
            values: [[name, [text, ...]], ...],
            origin: "caller" | "reader",  budget: whole number above 0 }
option := { id, fields: like facts, judge: 0..1000000, abstain: true | false }
```

Every value is text. Every key may be left out except an option's `id`. **An unknown key, a wrong shape or
`null` is `BadInput`**, so a misspelled key cannot be overlooked. At most one option may be the abstain option.

`values` lists the only texts that a fact, parameter or field may hold, such as `["region", ["EU", "US"]]`. **The list is
final**, like `nodes`: a value outside it is `Missing`, even if the rule does not use it. So is a `literal` that the rule
compares with that name by `is`, and a list for a name that nothing has. The abstain option
is never scored, so its fields are not checked. Texts are compared as `is` compares them, by
their text and not their size. Without a list, a misspelled text only makes the test fail.

## 2. Values

| kind | rule |
|---|---|
| number | an exact fraction, top and bottom at most 2^127-1 in size, so the lowest `i128` is refused and `neg` always fits; `1,000` is read, `1,00` and `007` are not. At most 200 characters. Never a float |
| unit | kept with the number: `900 ms`, `50%`, `$48`, `48 USD`. `ms`, `s`, `min` and `h` convert; nothing else does. Any other unit needs a space: `7 kg` is a number, `7c` and `48USD` are text |
| scale | `7/10` is 7 on a scale of 10, not 0.7. A scale of 0 is not a number |
| limit | `<= 10` in the state stays a limit. It can be compared, not calculated with |
| text | compared by `is`, ignoring extra spaces and the case of A-Z. Only space, tab and line ends count as space |
| name | what `edge`, `path` and `reaches` take, and what `field(id)` is. A value read from data keeps its original text, so `9` or `7c` can name a node. A computed number cannot. A value marked `"name"` in the input is only a name, never a number. `is` with a name on one side compares names: `1` is not `1.0` |
| judged score | a whole number from 0 to 1,000,000. It can rank options or be compared with a plain number, and nothing else |

- Adding or comparing needs the same unit and scale; otherwise `TypeError`. So `50%` against `50`, and
  `5/10` against `7/100`, are errors, not answers.
- Multiplying allows a unit on one side only. Dividing equal units gives a plain number.
- **Mark versions, dates and codes as names**: `["version", "1.10", "name"]`. Unmarked, `1.10` equals `1.1`.
- A percentage is only a unit: 10% times 200 is 2000%, not 20.
- **Overflow** means that a *result*, in lowest terms, is outside that range, or that a time value does not
  fit once turned into ms. Working values never overflow: products and comparisons need 256-bit integers.
  A number that is too large to store is an error only if the rule uses it.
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
| `BadInput` | the input has the wrong shape or an unknown key |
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
- **Order of errors:** origin, program, then the input (its shape, facts, params, literals, nodes, links,
  options, values, both answers of a `yes_no`), then the rule in option order and program order. The first one is reported.

## 4. Checks before running

Known steps, argument counts, tests where tests belong, `field` and `judge` only inside `pick` or
`only`, no `const` from a reader, band labels that are text and all different, and at most 64 levels of nesting.
Before the rule runs, link costs must be plain numbers, not negative: the route search is wrong with
negative ones. Bounds may come from the question, so their order is checked when the rule runs.

A run may take 100,000 steps: one for each program step carried out, and once for each goal of `path` or
`reaches`, one for every node with a route to it and one for every link into those nodes. This count
comes from the graph, not from the search, so every implementation agrees. If any route sum towards the
goal does not fit, `path` gives `Overflow`; `reaches` adds nothing up.

## 5. Acceptance for stage 1

1. Every case in `spec/cases.json` gives the stated outcome. A new rule needs a new case first.
2. Corrected seed: `Ok` or `NoneFeasible` with the label, or `Tie` that contains it. The seed is known to have
   147 ties and 4 wrong labels. [`seed33.py`](results/m4-design/review6/seed33.py) checks this, and
   compares each answer with `ceiling.py`, kept separate so that the executor is not its own judge. It passes only if
   the rows and ties per family and the four wrong labels are exactly those expected, and every line could be read.
3. A million random programs run without a panic or hang, **and most reach a decision**. The generator is
   [`random33.py`](results/m4-design/review6/random33.py): 87% do, with every kind of step.
4. **The cases must notice a broken executor.** [`mutate.py`](results/m4-design/review6/mutate.py) breaks the
   prototype in 753 ways; the cases notice 747 and the other 6 cannot change a result. For the Rust, use a
   mutation testing tool, and explain every break that is not noticed.
5. On random programs, Rust and the Python prototype give the same four results: outcome, picked, ruled out
   with reasons, and warnings.

**Not done: the seed.** `data/decisions/` was not in the package. With it, from the package root:

```bash
python3 docs/results/m4-design/review6/seed33.py /path/to/data/decisions/train.tsv --expect train
```

It also answers the open questions: which rules need `amount`, whether options lack fields, the abstain
wordings, whether ordinal questions state their weights, leading zeros, and nodes without links or a line.

**Known limits**

- `12/24` is 12 on a scale of 24 and `1.10` equals `1.1` unless the caller marks them as names. The
  language has no dates.
- **A mistyped link can still change the winner.** Without a list of nodes there is only the warning. With one, a link
  typed to *another listed node* gave another winner in 9.6% of 20,000 made-up questions: half now carry a warning, and
  4.8% carry none, because every option still has a route. Nothing in the input shows that such a link is wrong.
- A misspelled text rules an option out without a warning unless its values are listed. A wrong but listed value, a
  wrong number and a missing link to a node that has another cannot be seen at all.
- The cases, prototype and breaks have one author. A rule that was misunderstood is wrong in all three.

## 6. What changed from version 3.2

| version 3.2 | version 3.3 | why |
|---|---|---|
| a link typed to another listed node ruled an option out in silence | warning `no route: b` | another winner with `Ok` in 9.6% of such mistakes |
| a misspelled text ruled an option out in silence | `values` can list the allowed texts; the list is final | `E U` for `EU` changed the winner |
| "labels among the options", but only the chosen one was checked | only the chosen one is needed | the seed offers three of five labels |
| "must include yes and no", but only the chosen one was checked | both are needed, checked first | spec and prototype differed |
| after an error, options ruled out so far were returned | nothing but the reason | the list depended on the order of the options |
| "does not fit in `i128`" | the range is stated; -2^127 is refused | the prototype refused it, the text did not |
| order of a `Tie` not stated | the order of the options | two executors must agree |
| `seed32.py` could pass on garbage | exact totals required | it passed with one good row and 1,000 unreadable ones |
| 365 cases, 683 breaks | 420 cases, 753 breaks | the new rules; all error cases now state all four results |

Earlier: [version 3.2](history/M4-LANGUAGE-v3.2.md), [version 3.1](history/M4-LANGUAGE-v3.1.md), [version 3](history/M4-LANGUAGE-v3.md).
