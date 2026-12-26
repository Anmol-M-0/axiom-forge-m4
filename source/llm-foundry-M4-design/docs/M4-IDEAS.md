# M4: every idea and what became of it

2026-12-25. One list across versions 1 to 3.4 and the seven reviews. "Tested" means a prototype or a
reanalysis in this package; "reasoned" means no test was made.

## 1. Reading and answering

| idea | fate | basis |
|---|---|---|
| Typed number inputs inside the network | dropped | tested, one seed: numeric 28% to 62%, tree and ordinal unsolved |
| Repeated reasoning loops in the network | dropped | tested, one seed: about 3x the time, no gain |
| Network reads the rule, exact code computes | **kept, the core** | tested: 100% on trained wording at any number size |
| Network never sees values | **kept** | tested: seeing them cut large-number accuracy to 69.5% |
| Hiding random words in training | dropped | tested: did not hold with a second seed; hurt with vectors |
| Pretrained word vectors | **kept, needs owner approval** | tested: +33 points over scratch, but no better than a keyword rule |
| Compact (`md`) vector file | dropped | tested: opposites share one vector |
| Large pretrained model | fallback at stage 3 | reasoned |
| Beam search with summed probabilities | dropped | reasoned: never tested, voting was |
| Confidence threshold from trained wording | dropped | tested: does not carry over |
| Answer when three readers agree | version 2 rule; now only behind the stage 3 gate | tested: agreed errors, range 0.2-11% |
| Compare the readers' answers, not their programs | dropped | tested: 75% to 76% answered |
| Ask only when readers disagree ("quick" mode) | dropped | tested: never catches "return the top value" read as minimum |
| **Confirm written questions by default** | **kept, new in version 3** | reasoned from the agreed errors; people's accuracy is untested |
| Show each suggestion's result, and "none of these" | **kept** | tested: the right rule is missing from 31% of disagreements |
| **Always show a contrasting rule** | **kept, new in version 3.1** | tested: 75% of questions had one suggestion only; right rule offered 89.1% to 91.3%, a small gain |
| A contrasting rule for every kind of question | **kept, new in version 3.2** | reasoned: only highest/lowest and cap/floor were defined; the rest are untested |
| Tree contrast "most children" | dropped in 3.3 | checked: the language cannot count, so the rule could not be run |
| Tree contrast "the option that is the goal" | **kept, new in version 3.3** | reasoned; it runs, but no person has seen it |
| List the values that the rule does not use | **kept, new in version 3.3** | reasoned: a cheap sign of a misreading |
| Show results beside the rules | to be tested both ways | reasoned: seeing the expected answer may steer the choice |
| Keyword rule that offers both max and min when unsure | **kept as the baseline to beat** | tested: 100% with 1.4 suggestions, on the test it was written for |
| Test the confirm question with a mock-up before any reader | **kept, new in version 3.1** | reasoned: confirming is the only check on a misreading |
| Small made-up case when all suggestions give one result | **kept** | reasoned |
| Keyword rule as a baseline, and as the product if it wins | **kept** | tested: 83.4% against 82.8% |

## 2. Remembering phrases

| idea | fate | basis |
|---|---|---|
| Rulebook of confirmed phrases | optional, stage 6 | simulated; how often phrases repeat is unknown |
| Key: phrase with numbers and names blanked | corrected | tested: 300 phrases, not 50, because parameter order counts |
| Also blank parameter names | dropped | tested: wrong number in 67% of the reuses that need one |
| Take named parameters out of the phrase | **kept** | tested on this data: back to 50 phrases |
| Similar phrases may suggest, never run | **kept** | reasoned |

## 3. Language choices in version 3

All reasoned from the faults found, then run in the prototype. Each has a cost.

| choice | alternative | why, and the cost |
|---|---|---|
| A missing field stops the program | drop the option and list it in the trace (second review) | a misspelling must not change the winner. Cost: one bad record blocks the decision |
| A type error in one option stops the program | skip that option | same reason, same cost |
| Only a failed test or no path rules out an option | more reasons | easy to explain |
| Any repeated field is an error, even with equal values | accept equal ones | simpler, and blocks appended text. Cost: harmless repeats are refused |
| A limit in the state keeps its sign; the wrong direction is an error | let the state's sign win | the rule must not change because of data. `within` is the explicit way to use the state's sign |
| `amount(value, unit)` names the unit | a plain "remove the unit" step | removing it would make 2 s smaller than 900 ms |
| `$` and `USD` are different units | treat as equal | `$` is ambiguous. Cost: some fair comparisons are refused |
| `7/10` is a scale, not 0.7 | a plain fraction | 5/10 against 7/100 should be an error |
| `and` / `or` evaluate everything | stop early | a missing fact would be hidden by the order of the parts |
| `only(test)` for tree questions | `pick(max, [1], where ...)` | no made-up constant |
| `const` only from the caller | allow it to readers | a reader must not invent numbers |
| Judged score is a separate whole-number type | mix it with exact numbers | keeps arithmetic exact, and scores can be recorded |
| Programs as nested JSON lists | a custom text syntax | easy for callers. Not yet checked against the project's dependency policy |
| Unread text blocks an answer only if it has a number or a field the rule uses | block on any unread text | ordinary prose would block everything |

**Added in version 3.1**, all run in the prototype:

| choice | alternative | why, and the cost |
|---|---|---|
| An unknown node stops the program | rule the option out as "no path" | a misspelled option lost and another won. Cost: the state must list nodes without links |
| Values keep their text and can serve as names | mark names in the data; ban numeric names | nothing to mark. Cost: a wrong field used as a name gives `Missing`, not `TypeError` |
| Band bounds are `const`, `literal` or `param` | refuse `bucket` from readers | bounds written in the question stay usable |
| No origin means reader | refuse the program | safe, and shorter to write |
| Overflow counts only for results | allow it in working values | the same answer in every implementation. Cost: 256-bit products in Rust |
| `007` and `7/0` are text | read them as numbers | usually ids or mistakes. Cost: `05` cannot be calculated with |
| Names differing only in case are duplicates | treat them as different | stops look-alike fields. Cost: data with both `p` and `P` is refused |
| Test the cases by breaking the executor | more random programs | random programs find crashes, not wrong answers |
| Recognise dates such as `12/24` | dropped | cannot be told from a scale; the schema must say |

**Added in version 3.2**, all run in the prototype:

| choice | alternative | why, and the cost |
|---|---|---|
| A listed set of nodes is final | keep adding nodes from links | a mistyped link changed the winner. Cost: an incomplete list stops the program |
| Without a list, answer with a warning | refuse | many inputs have no list. Cost: the mistake is only hinted at |
| Unknown input keys are errors | ignore them | a misspelled `abstain` let that option win. Cost: callers cannot add notes to the input |
| No path inside a test is "unknown" | false; or rule the option out at once | `or(true, no route)` is true, and `not(no route)` proves nothing. Cost: harder to explain |
| Steps counted from the graph | count what the search does | every implementation agrees. Cost: a small overcount for near goals |
| 100,000 steps | 10,000 | ordinary large questions ran out. Still well under a second in the prototype |
| Units other than time and % need a space | read `7kg` as a number | `7c` is usually a code. Cost: `48USD` is text and cannot be calculated with |
| The caller marks names | guess dates and versions | never guess. Cost: unmarked, `1.10` equals `1.1` |
| Case ignored for A-Z only | full Unicode rules | these differ between languages and versions. Cost: `É` and `é` differ |
| Automatic breaks as well as chosen ones | only chosen ones | 67 chosen breaks were all caught while 104 of 543 automatic ones were not |

**Added in version 3.3**, all run in the prototype:

| choice | alternative | why, and the cost |
|---|---|---|
| Warn when an option has no route | stop the program | dead ends are normal in real graphs. Cost: some warnings mean nothing |
| `values` may list the allowed texts | warn at every failed `is` | that would warn on nearly every decision. Cost: without a list the misspelling is silent |
| A listed set of values is final | check only what the rule uses | same as nodes. Cost: one bad value blocks the decision |
| Only the chosen band label must be offered | all of them | first proposed in the sixth review, then dropped: the seed offers three of five |
| Nothing but the reason after an error | return what was found so far | it depended on option order. Cost: less to look at when debugging |
| Range is symmetric, -2^127 refused | the full `i128` | `neg` and `abs` always fit. Cost: one number |

**Added in version 3.4**, all run in the prototype and in Rust:

| choice | alternative | why, and the cost |
|---|---|---|
| Every step must fit, not only the last | numbers of any length | one fixed size, no allocation, no slow requests. Cost: a decision whose steps are huge stops, even if its result is small |
| Limits on every count, `TooLarge` past them | leave it to the caller | an engine that can be made to hang is not safe to put behind a network. Cost: larger data must be cut down first |
| Strict JSON: no key twice, no unknown key | what the usual libraries accept | they differ, so two engines could read different requests. Cost: a reader of our own in Rust |
| Results are the same bytes everywhere | the same meaning | comparing a million results is one `cmp` |
| No dependencies in the Rust engine | `serde_json`, a big-number crate | little to audit. Cost: about 500 lines of JSON reading and 256-bit arithmetic to maintain |

## 4. Data, gates and the judge

| idea | fate | basis |
|---|---|---|
| Relabel the 4 wrong ordinal cases with exact arithmetic | **kept** | tested |
| Accept `Tie` when it contains the seed label | **kept** | 147 known ties |
| Check labels with `ceiling.py`, not the executor | **kept** | reasoned: the executor must not judge itself |
| Fail the build when a one-line rule solves a family | **kept** | the tree shortcut |
| Generator before the readers | **kept** | reasoned: version 2 needed it a stage early |
| Four separate wording sets | **kept** | reasoned: one set would leak |
| Sample sizes for the people gate and the suggestion gate | **kept, new in version 3.2** | calculated: 59 right answers with no mistake show 95% |
| People gate with 20 people | dropped in 3.3 | simulated: 25% chance to pass when really 98% right |
| Pilot, then about 80 people | **kept, new in version 3.3** | simulated: 85%, assuming a correlation of 0.1 within a person |
| Lower the 95% or 90% threshold instead | not chosen; the owner may | it would allow more wrong answers |
| 300 questions to start, about 500 for the gate that allows answering without asking | proposed | calculated in `gate_size.py` |
| Score readers on ordinal questions | on hold | the weights may not be in the question |
| Judge by best-match word meaning | **kept as the baseline** | tested before this review: 84% |
| Error limit and "too close" margin for the judge | **kept, new** | reasoned |
| Limit which field names reach the reader | **kept, new** | reasoned: they come from data |

## 5. Allocator

fslabsallocator evolves alongside the project, built around AI training and inference. That is the
owner's direction, and it stays in every version.

| idea | fate |
|---|---|
| D6c: cache the large tensor sizes seen in training | next; since 3.3 also judged on time per step |
| D15: one arena per request | proposed |
| D16: huge-page region for word vectors | proposed; keep only if lookups are measurably faster |
| D17: rulebook apart from request memory | only with the rulebook |
| D8, D9: device core and mock backend | after D6c |
| D10: key/value pool | for text generation; not justified by M4 |

## 6. Not verified

- The 51,902 labels, the 84% routing score and the 5,488 tree cases: the data was not in the package.
- Whether ordinal questions state their weights.
- The version 3.4 language on the seed (script ready, data missing).
- Whether people confirm rules correctly, and how often real phrases repeat.
- The 15 MB reduced word table.
- Whether phrase learning is new: prior work has not been searched.
