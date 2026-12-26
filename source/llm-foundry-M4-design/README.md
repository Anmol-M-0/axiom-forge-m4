# LLM Foundry: M4 design package

Design documents and test evidence for M4, separate from the project code. This is a proposal with prototype results.
Stage 1 has been started in Rust as `foundry-exec`, beside this folder; **its seed check has not been run**.

## Read in this order

1. [`docs/M4-ARCHITECTURE.md`](docs/M4-ARCHITECTURE.md): the design, version 3.4. Start here.
2. [`docs/M4-LANGUAGE.md`](docs/M4-LANGUAGE.md): the rule language that stage 1 builds, with test cases in
   [`docs/spec/cases.json`](docs/spec/cases.json).
3. [`docs/M4-REVIEW-7.md`](docs/M4-REVIEW-7.md): seventh review (the owner's), the reasons for version 3.4;
   [`docs/M4-REVIEW-6.md`](docs/M4-REVIEW-6.md): sixth review, the reasons for version 3.3;
   [`docs/M4-REVIEW-5.md`](docs/M4-REVIEW-5.md): fifth review, the reasons for version 3.2;
   [`docs/M4-REVIEW-4.md`](docs/M4-REVIEW-4.md): fourth review, the reasons for version 3.1;
   [`docs/M4-REVIEW-3.md`](docs/M4-REVIEW-3.md): third review, the reasons for version 3.
4. [`docs/results/m4-design/README.md`](docs/results/m4-design/README.md): every test behind it, with limits.
5. [`docs/WORKLOG-M4.md`](docs/WORKLOG-M4.md): the steps taken, including mistakes and dropped ideas.
6. [`docs/ROADMAP.md`](docs/ROADMAP.md): the whole project's roadmap. fslabsallocator keeps evolving
   alongside the project, built around AI training and inference; M4's part is D6c, D15, D16 and D17.
7. [`docs/M4-REVIEW-2.md`](docs/M4-REVIEW-2.md): second review.
8. [`docs/M4-PHRASE-LEARNING.md`](docs/M4-PHRASE-LEARNING.md): an optional part that learns each phrase once.
9. [`docs/M4-IDEAS.md`](docs/M4-IDEAS.md): every idea across all versions, kept or dropped, and why.
10. [`docs/history/`](docs/history/): versions 1 to 3.3 of the design, superseded.

[`docs/results/m3/README.md`](docs/results/m3/README.md) has the M3 results that M4 is compared with.

## The design in short

- **Compute:** exact Rust code runs a small rule language. It ships first and needs no model.
- **Read:** small networks suggest a rule for a written question, without seeing the numbers' values.
- **Confirm:** the rule is shown in plain words with its result, next to a contrasting rule, and the user settles it. Answering without
  asking has to be earned on unseen wording.
- **Judge:** questions of meaning, such as routing, are scored by word similarity.

## How the design was reached

| step | what was tested | outcome |
|---|---|---|
| 1 | Can the old answers be computed exactly? | Yes, for 7 families. Also found a shortcut in the tree data |
| 2 | Better number inputs and repeated reasoning inside the network | Numeric improved; looping did not help. Dropped |
| 3 | Network reads the rule, code computes | 100% on trained wording, poor on new wording. Adopted, version 1 |
| 4 | Review: can one language express everything? | Yes, after fixing version 1's errors. 4 seed labels are wrong |
| 5 | Review: ready-made word vectors | Correct readings of new wording: 52% to 83%. Adopted |
| 6 | Review: hiding random words in training | Helped with one seed, not the next. Dropped |
| 7 | Review: three readers must agree | Answers 75%, 4% wrong. Adopted in version 2, replaced by confirming in version 3 |
| 8 | Review: routing by word meaning, untrained | 84%. Adopted as the baseline to beat |
| 9 | Second review: simple baselines | A keyword rule matches the word-vector reader; harder test needed |
| 10 | Second review: remember confirmed phrases | Promising in simulation. Proposed, not accepted |
| 11 | Third review: does parameter order matter to remembered phrases? | Yes: 288 confirmations per 1,000 decisions, not 50. Key corrected |
| 12 | Third review: how do three readers agree on an error? | All read "return the top value" as minimum. Confirming is now the default |
| 13 | Third review: can the new language rules be carried out? | Yes, 52 cases and 200,000 random programs. Not yet run on the seed |
| 14 | Fourth review: do the cases notice a broken executor? | 52 cases missed 14 of 17 breaks; now 132 catch all 67 |
| 15 | Fourth review: is the right rule shown to the user? | 89% of the time; 91% with a contrasting rule. Adopted, but a small gain |
| 16 | Fifth review: can a typing mistake still change the winner? | Yes, through links and misspelled keys. Fixed in version 3.2 |
| 17 | Fifth review: do the cases notice automatic breaks? | 132 cases missed 104 of 543; now 365 cases notice all but 6 of 683, and those 6 change no result |
| 18 | Fifth review: does the language work on the seed? | **Not run: the data is not in this package.** The script is ready |
| 19 | Sixth review: can the seed check be trusted? | Not in 3.2: it passed with 1,000 unreadable rows. Now it needs the exact totals |
| 20 | Sixth review: can a typing mistake still change the winner? | Yes, to another valid node (9.6%) or in a text. Half the links now warn, and texts can be listed; the rest cannot be seen |
| 21 | Sixth review: can the stage 3 gates be passed? | Not with 20 people, nor by a reader at 91%. Now a pilot, then about 80 people |
| 22 | Seventh review: do 256 bits hold every step? | No, a chain of products can outgrow any size. Now every step must fit |
| 23 | Do two engines agree? | Python and Rust give the same bytes on a million random requests. Both have one author |

Indirect phrasing still fails, and new field names and longer rules are untested.

## Still open for the owner

Which real decisions come first, who writes about 300 starting questions, the error target, whether to use
the ~15 MB word table, and whether real request logs exist. Stage 1 needs none of these, but the
seed run needs `data/decisions/train.tsv`. See section 10 of the guide.

## About the test scripts

The scripts in `docs/results/m4-design/` are a **record, not a ready-to-run kit**. They have fixed
paths from the machine they ran on, and need the project's `data/decisions/`, JAX, spaCy and the
public word-vector package (400 MB). None of those are included. The exceptions are `review2/` to `review7/`, which run from this package alone (`review5/seed32.py`, `review6/seed33.py` and `review7/seed34.py` need the seed; `review7/compare.sh` needs the built engine). Run logs and per-question results
are.

`SHA256SUMS` lists every file. Check it with:

```bash
sha256sum -c SHA256SUMS
```
