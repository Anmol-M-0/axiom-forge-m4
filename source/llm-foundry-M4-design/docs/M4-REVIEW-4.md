# Fourth review of the M4 package

2026-12-24. Reviews [version 3 of the guide](history/M4-ARCHITECTURE-v3.md) and
[its language](history/M4-LANGUAGE-v3.md). [Version 3.1](M4-ARCHITECTURE.md) carries the changes.

## Verdict

The design is sound, and stage 1 is still the right first step. The language had gaps that would have been
built into the Rust, and confirming did not catch the error it was added for. Both are corrected on paper and
in the Python prototype. **The Rust has not been started, at the owner's request.**

**What was checked.** All 116 checksums and the links between documents. `ana2.py` and every script in
`review2/` and `review3/`, rerun with identical output. **Not checked:** anything that needs
`data/decisions/`, such as the 51,902 labels and the 84% routing score. No model was retrained.

Scripts and output: [`results/m4-design/review4/`](results/m4-design/review4/README.md).

## Findings about the language

| # | finding in version 3 | fix in 3.1 |
|---|---|---|
| 1 | **A misspelled name could still change the winner.** `edge` treated an unknown node as "no path". With the best option `b` written `bb`, it was ruled out and `a` won with `Ok`. A misspelled current node gave `NoneFeasible` | an unknown node is `Missing`; the state lists nodes without links |
| 2 | **Names that look like numbers broke links.** A node called `9` or `7c` was read as a number: `TypeError` | a value keeps its text and can serve as a name |
| 3 | **A reader could invent numbers.** `const` was refused, but band bounds were not: a made-up bound of 37 gave `Ok`. A program without an origin counted as the caller's | bounds are `const`, `literal` or `param`; no origin means reader |
| 4 | **Overflow was not defined for working values.** Comparing two numbers with 20 decimals works in Python, but the usual `i128` cross-multiplication overflows | overflow is defined on results; working values need 256 bits |
| 5 | **Crashes:** a band label that is not text, a link cost of `5 ms`, very deep nesting. Only the last was documented | all three have an outcome, and the random test now tries them |
| 6 | **The 52 cases were too thin.** Of 17 deliberate breaks they missed 14, such as `not` doing nothing, `<` acting as `<=`, or an hour of 60 seconds. No case that ran used `not`, `neg` or `>=` | 132 cases, which catch all 67 breaks in a wider list |

Smaller: `007` was equal to `7`; `7/0` was a number; `Cost` beside `cost` was accepted; a data field called
`id` was ignored; `bucket` could pick the abstain option; judged scores had no range check. All are fixed.
`12/24` as a date remains a known limit.

## Findings about confirming

### 7. One agreed suggestion was shown alone

When all three readers agree, there is one suggestion: 75% of questions, and it is wrong in 4.3% of them. For
"return the top value" it is "minimum".

**Change:** always show a contrasting rule. The gain in coverage is small:

| shown to the user | right rule offered | range by wording | rules shown |
|---|---:|---:|---:|
| three readers | 89.1% | 79-98% | 1.3 |
| three readers and the opposite of each | 91.3% | 82-98% | 2.1 |
| keyword rule, both max and min when there is no keyword | 100% | not informative | 1.4 |

So "none of these" still matters, and so does a better reader.

### 8. The stage 3 gate is not safely met

It asks for 90%. The readers alone miss it on the easy test. With the opposite rule they pass by one point,
with a range that starts at 82%. The harder wording test will be stricter.

### 9. The keyword rule is a stronger baseline than reported

At 100% with 1.4 suggestions it beats the readers. It was written after seeing this test, and the test has
only five operations, so this flatters it.

**Change:** compare with the same number of suggestions.

### 10. People's accuracy was tested too late

Confirming ships at stage 3, but whether people confirm correctly was tested at stage 5.

**Change:** it is now the first gate of stage 3. A mock-up is enough, so it can start at any time.

## Documents

- The roadmap's next steps listed D8-D10 first, while its table and the guide put D6c first. Aligned.
- D6c asked for memory "within +10%" without saying where: M3 is at +6%, M2 at about +48%. Now per workload.
- The allocator direction is right and stays: fslabsallocator evolves alongside the project, built around AI
  training and inference.

## Still open

- Running the language on the seed data. This should come before the Rust.
- The mock-up test with several people.
- A harder wording test by several authors.
- Everything under "Not verified" in [`M4-IDEAS.md`](M4-IDEAS.md).
