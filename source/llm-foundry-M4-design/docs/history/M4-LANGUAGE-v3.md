# M4 rule language, version 3

> **Superseded** by [version 3.1](M4-LANGUAGE-v3.1.md). Kept to show what the [fourth review](../M4-REVIEW-4.md) changed.

Status: **proposal**, 2026-12-24. This is what stage 1 of [the guide](M4-ARCHITECTURE-v3.md) builds. A
Python prototype passes all the cases in [`spec/cases.json`](cases-v3.json) and 200,000 random
programs without a crash. It has not run on the seed data.

**Principle: never guess.** Input the engine cannot use stops the program with a reason.

## 1. Programs

```text
program := pick(max|min, [value, ...], where test?, else abstain?)
         | only(test, else abstain?)              exactly one option should pass
         | yes_no(test)                           the options must include "yes" and "no"
         | bucket(value, [(label, lower_bound), ...])     bounds rising, labels among the options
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
- `const` is refused in a program from a reader. Only a caller may add numbers that nobody can see in
  the question.
- Programs are written as nested JSON lists: `["pick", "max", [["field", "quality"]], null, "abstain"]`.
  The language version is stored in each run's seal.

## 2. Values

| kind | rule |
|---|---|
| number | an exact fraction of two `i128`; `1,000` is read, `1,00` is not. Never a float |
| unit | kept with the number: `900 ms`, `50%`, `$48`, `48 USD`. `ms`, `s`, `min` and `h` convert; nothing else does |
| scale | `7/10` is 7 on a scale of 10, not 0.7 |
| limit | `<= 10` in the state stays a limit. It can be compared, not calculated with |
| text | compared by `is`, ignoring case and extra spaces |
| judged score | a whole number from 0 to 1,000,000. It can rank options or be compared with a plain number, and nothing else |

- Adding or comparing needs the same unit and scale; otherwise `TypeError`. So `50%` against `50`, and
  `5/10` against `7/100`, are errors, not answers.
- Multiplying allows a unit on one side only. Dividing equal units gives a plain number.
- Rules that mix units on purpose, such as "quality - 3*cost - latency", must say so with
  `amount(field(latency), ms)`. The plain-sentence form shows it.
- `cost <= fact(cost)` works when the state says `cost = 10` or `cost <= 10`. If it says `>= 10`, that
  is a `TypeError`. `within(cost, fact(cost))` takes the direction from the state.

## 3. Outcomes

| outcome | when |
|---|---|
| `Ok` | one option, or the answer of a `yes_no` or `bucket` |
| `Tie` | several options are equal; all are listed |
| `NoneFeasible` | no option passed. Carries the abstain option when the rule has `else abstain` |
| `Missing` | a fact, parameter, literal, node, score, needed field or answer option is absent |
| `Duplicate` | the same field, fact, link or option id twice, even with equal values |
| `TypeError` | units, scales, limits or kinds do not fit |
| `NoPath` | no link or route, outside `pick` and `only` |
| `NoBand` | the score is below the lowest band |
| `DivByZero`, `Overflow`, `NegativeCost`, `OverBudget`, `BadProgram` | as named |

- **Only two things rule out a single option:** failing the `where` test, and having no path. Anything
  else stops the program. In version 2, a misspelled field removed an option silently and another won.
- Every option that was ruled out is listed with its reason.
- `and` and `or` always evaluate every part, so a missing fact cannot hide behind a true one.
- The abstain option is marked by the caller. The text frontend marks it only when the *whole* option
  matches a fixed list, and it is never scored.
- The first error in option order, then program order, is the one reported.

## 4. Checks before running

Known steps, argument counts, tests where tests belong, `field` and `judge` only inside `pick` or
`only`, bands in order, no `const` from a reader, and a limit on size and depth (the prototype limits steps, not depth). Negative link costs are
refused, because the route search is wrong with them.

## 5. Acceptance for stage 1

1. Every case in `spec/cases.json` gives the stated outcome. A new rule needs a new case first.
2. Corrected seed: `Ok` with the label, or `Tie` that contains it. The seed is known to have 147 ties.
   Labels come from `ceiling.py`, kept separate from the executor so that it is not its own judge.
3. A million random programs run without a panic or hang.

**To settle with the seed data in hand:** which utility rules need `amount`; whether any seed option
relies on being dropped for a missing field; the exact abstain wordings; and whether ordinal questions
state their weights.
