# Proposal: an engine that learns phrases

> **Read with [the third review](M4-REVIEW-3.md), finding 1.** The figures below ignore the order of the
> parameter list. As the key in section 3 is written, 1,000 decisions need 288 confirmations, not 50.
> [Version 3 of the guide](M4-ARCHITECTURE.md) (3.6) corrects the key and allows strict mode only.

Status: **proposal, not accepted**, 2026-12-24. It builds on [the M4 guide](M4-ARCHITECTURE.md) and
came out of [the second review](M4-REVIEW-2.md). No engine code exists. The figures are simulations
on the existing probe data.

## 1. The idea

The guide trains a reader, hopes it copes with new wording, and measures how often it fails. Here the
reader is a **guesser** and the user is the **teacher**:

1. A new phrase arrives: "return the top value".
2. The readers guess programs.
3. The engine runs each guess on the user's own data and asks: "Did you mean A (picks 940) or B
   (picks 12)?", with "neither" as a choice.
4. The user settles it. The phrase and its program go into a **rulebook**.
5. From then on the phrase runs as exact code, for any numbers, with no model and no retraining.

This works because the reader never sees values. "Highest under a cap of 48" and "highest under a cap
of 9,000" are the same phrase, so one confirmation covers both.

## 2. Evidence

The 4,800 new-wording test questions were rebuilt from their seed; all 14,400 scored readings matched.

| approach | answered without asking | wrong among answered | questions to the user |
|---|---:|---:|---:|
| three readers vote (guide) | 75% | 4.2% | 1,177 |
| compare answers, not programs | 76% | 4.3% | 1,134 |
| **ask when answers differ, remember the phrase** | 99.7% | 2.2% | about 14 |
| **confirm every new phrase once** | 99.0% | 0% by assumption | 50 |

Comparing answers alone barely helps and is **dropped** as a separate idea. Here "wrong" means a wrong
*answer*; the guide's 4.3% counts wrong programs.

**The gain depends on repetition.** The test has only 50 phrases. With fewer decisions, each phrase
repeats less:

| decisions | ask when answers differ: questions / answered / wrong | confirm every phrase: questions / answered |
|---:|---:|---:|
| 50 | 7.7 / 84.6% / 3.6% | 31.5 / 37.0% |
| 100 | 11.1 / 88.9% / 3.1% | 43.3 / 56.7% |
| 250 | 13.3 / 94.7% / 2.6% | 49.6 / 80.2% |
| 1,000 | 14.0 / 98.6% / 2.3% | 50.0 / 95.0% |
| 4,800 | 14.0 / 99.7% / 2.2% | 50.0 / 99.0% |

**These are best cases.** The simulation assumes that the user always settles a phrase correctly, even
when no guess was right, and that phrases repeat exactly. When the engine asked, the right answer was
among its guesses 72% of the time. How often real users repeat a phrase is unknown.

## 3. Design

| part | rule |
|---|---|
| **Key** | the phrase with numbers and names blanked, plus the field names and types it was confirmed on, and the language version |
| **Entry** | program, plain sentence, who confirmed it and when, examples shown, times used |
| **Match** | exact after blanking. A similar phrase may *suggest* a program but never runs unconfirmed |
| **Ask** | show outcomes on the user's data; if all guesses give the same answer there, use a small made-up case that separates them; always offer "neither" |
| **Neither** | the user picks from a list of plain-sentence programs or writes one; otherwise abstain |
| **Undo** | entries can be edited or removed; past decisions keep the program they used in their trace |
| **Scope** | one rulebook per user or team. Only a person's confirmation adds an entry, never text in state or options |

Two modes: **strict** confirms every new phrase; **quick** asks only when guesses differ, and accepts
that agreed misreadings slip through.

What changes in the guide: the decision layer checks the rulebook before the readers; the reader's
job becomes suggesting well, so its accuracy decides how much help the user needs. The executor,
checker, judge and trust boundary stay.

## 4. Allocator

This fits the project's goal of evolving fslabsallocator alongside LLM Foundry, built around AI use.
It adds a new pattern: a long-lived rulebook that grows slowly, next to short-lived request memory
(D15). Proposed as D17: keep the two apart so that they do not fragment each other. Done when
resident memory stays flat over 1M requests while the rulebook grows, and is lower than with the
system allocator. Nothing is claimed until measured.

## 5. Risks

- **A wrong confirmation repeats forever.** Hence the plain sentence, visible outcomes and undo.
- **Same phrase, different meaning.** "Best" can mean different things for vendors and for incidents;
  this is why the key includes the fields.
- **Little repetition, little gain.** Every new wording then costs a question.
- **Novelty is not established.** Learning from examples, clarifying questions and rule caches all
  exist. The combination may be distinctive; prior work has not been searched.

## 6. Prototype and gates

It needs stage 1 of the guide first. Thresholds are proposals.

| # | build | gate |
|---|---|---|
| 1 | Rulebook with exact match on the stage 1 executor | a confirmed phrase gives the same program for any numbers; changed fields ask again |
| 2 | Ask by showing outcomes | several people settle at least 95% of phrases correctly |
| 3 | Measure repetition on real or realistic request logs | at least 80% of decisions reuse a confirmed phrase; if not, keep the guide's plan |
| 4 | Suggestions for similar phrases | fewer steps for the user, with no unconfirmed program ever run |

Gate 2 matters most: every figure in section 2 rests on it.

## 7. Decisions for the owner

1. Adopt this as the core of version 3, or keep it as an add-on after stage 5?
2. Strict or quick as the default? (Strict is recommended: here it cost 50 questions.)
3. Who may confirm phrases for a team?
