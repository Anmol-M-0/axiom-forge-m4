# M4 rule language, version 3.1

> Superseded by [version 3.2](M4-LANGUAGE-v3.2.md). Kept as a record.

Status: **proposal**, 2026-12-24. This is what stage 1 of [the guide](M4-ARCHITECTURE-v3.1.md) builds. A
Python [prototype](../results/m4-design/review4/lang31.py) passes all 132 cases in
[`spec/cases.json`](cases-v3.1.json) and 200,000 random programs without a crash. It has not run on the
seed data. **No Rust has been started; that waits for the owner's go-ahead.** Section 6 lists what changed
from [version 3](M4-LANGUAGE-v3.md).

**Principle: never guess.** Input the engine cannot use stops the program with a reason.

## 1. Programs

```text
program := pick(max|min, [value, ...], where test?, else abstain?)
         | only(test, else abstain?)              exactly one option should pass
         | yes_no(test)                           the options must include "yes" and "no"
         | bucket(value, [(label, bound), ...])   lower bounds, rising; labels among the options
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
- `const` is refused in a program from a reader, **band bounds included**. Only a caller may add numbers
  that nobody can see in the question.
- Every program states its origin, `caller` or `reader`. **No origin means `reader`**, the restricted one.
- `field(id)` is the option's own id. The data may not contain another field called `id`.
- Programs are written as nested JSON lists: `["pick", "max", [["field", "quality"]], null, "abstain"]`.
  Numbers inside `const` are written as text, so no JSON reader can round them.
  The language version is stored in each run's seal.

## 2. Values

| kind | rule |
|---|---|
| number | an exact fraction of two `i128`; `1,000` is read, `1,00` and `007` are not. Never a float |
| unit | kept with the number: `900 ms`, `50%`, `$48`, `48 USD`. `ms`, `s`, `min` and `h` convert; nothing else does |
| scale | `7/10` is 7 on a scale of 10, not 0.7. A scale of 0 is not a number |
| limit | `<= 10` in the state stays a limit. It can be compared, not calculated with |
| text | compared by `is`, ignoring case and extra spaces |
| name | what `edge`, `path` and `reaches` take, and what `field(id)` is. A value read from data keeps its original text, so `9` or `7c` can name a node. A computed number cannot. `is` with `field(id)` on one side compares names: `1` is not `1.0` |
| judged score | a whole number from 0 to 1,000,000. It can rank options or be compared with a plain number, and nothing else |

- Adding or comparing needs the same unit and scale; otherwise `TypeError`. So `50%` against `50`, and
  `5/10` against `7/100`, are errors, not answers.
- Multiplying allows a unit on one side only. Dividing equal units gives a plain number.
- A percentage is only a unit: 10% times 200 is 2000%, not 20.
- **Overflow** means that a *result*, in lowest terms, does not fit in `i128`, or that a time value does not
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
| `Tie` | several options are equal; all are listed |
| `NoneFeasible` | no option passed. Carries the abstain option when the rule has `else abstain` |
| `Missing` | a fact, parameter, literal, node, score, needed field or answer option is absent, or there are no options to score |
| `Duplicate` | the same field, fact, link or option id twice, even with equal values. Field and fact names that differ only in case or spaces count as the same |
| `TypeError` | units, scales, limits or kinds do not fit |
| `NoPath` | no link or route, outside `pick` and `only` |
| `NoBand` | the score is below the lowest band |
| `BadInput` | the data has the wrong shape: a value or name that is not text, a judged score that is not a whole number in range |
| `DivByZero`, `Overflow`, `NegativeCost`, `OverBudget`, `BadProgram` | as named |

- **Only two things rule out a single option:** failing the `where` test, and having no path. Anything
  else stops the program. In version 2, a misspelled field removed an option silently and another won.
- **An unknown node is `Missing`, in `edge` as well as in `path` and `reaches`.** A node is known if a link
  mentions it or the state lists it (`nodes`). The frontend must list nodes that have no links, such as
  `x -> LEAF`; otherwise they cannot be told from a misspelling.
- Every option that was ruled out is listed with its reason.
- `and` and `or` always evaluate every part, so a missing fact cannot hide behind a true one.
- The abstain option is marked by the caller. The text frontend marks it only when the *whole* option
  matches a fixed list. It is never scored, and `bucket` and `yes_no` cannot pick it.
- The first error in option order, then program order, is the one reported.

## 4. Checks before running

Known steps, argument counts, tests where tests belong, `field` and `judge` only inside `pick` or
`only`, no `const` from a reader, band labels that are text and all different, and at most 64 levels of nesting.
Before the rule runs, link costs must be plain numbers, not negative: the route search is wrong with
negative ones. Bounds may come from the question, so their order is checked when the rule runs.

A run may take 10,000 steps: one for each program step carried out, each node taken from the route queue
and each link looked at.

## 5. Acceptance for stage 1

1. Every case in `spec/cases.json` gives the stated outcome. A new rule needs a new case first.
2. Corrected seed: `Ok` with the label, or `Tie` that contains it. The seed is known to have 147 ties.
   Labels come from `ceiling.py`, kept separate from the executor so that it is not its own judge.
3. A million random programs run without a panic or hang. This finds crashes only, not wrong answers.
4. **The cases must notice a broken executor.** Each of the 67 deliberate breaks in
   [`mutants.py`](../results/m4-design/review4/mutants.py) makes at least one case fail. A new rule adds a break
   as well as a case. For the Rust, use a mutation testing tool or port the list.
5. On random programs, Rust and the Python prototype give the same outcome and the same option.

**To settle with the seed data in hand:** which utility rules need `amount`; whether any seed option
relies on being dropped for a missing field; the exact abstain wordings; and whether ordinal questions
state their weights. New in 3.1: whether any seed value has a leading zero, any two names differ only in
case, and which nodes have no links.

**Known limit:** `12/24` is always 12 on a scale of 24, even if the author meant a date. The language has no
dates, so a schema from the caller should mark such fields as text.

## 6. What changed from version 3

| version 3 | version 3.1 | why |
|---|---|---|
| `edge` with an unknown node ruled the option out | `Missing` | a misspelled option lost silently and another won |
| nodes known only from links | the state can list them too | a leaf must not look like a misspelling |
| `9` or `7c` was always a number | a value can also serve as a name | such nodes could not be used |
| band bounds were not checked for origin | `const`, `literal` or `param` | a reader could invent a bound |
| no origin meant caller | means reader | safe default |
| overflow undefined for working values | defined on results | Python and Rust would have disagreed |
| nesting unlimited in the prototype | 64 levels | it crashed |
| odd labels and link costs crashed | `BadProgram`, `TypeError` | no crash on any input |
| `007` was 7, `7/0` a number | text | never guess |
| `Cost` next to `cost` accepted | `Duplicate` | blocks look-alike fields |
| no options gave `NoneFeasible` | `Missing` | nothing was judged infeasible |
| 52 cases | 132, tested with 67 breaks | the 52 missed 14 of 17 breaks |
