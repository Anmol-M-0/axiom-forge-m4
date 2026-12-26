# Work log: M4 design (sections 29 to 35 of the project log)

## 29. M4 architecture guide

The owner asked for an M4 guide and allowed an overhaul. I tested the main idea first, with quick
prototypes on training data only (`docs/results/m4-design/`).

- **First idea, dropped:** typed inputs and repeated reasoning steps inside the network. Typed
  numbers helped numeric choice, but tree and ordinal stayed unsolved and looping tripled the cost.
- **Second idea, adopted:** the network reads the rule without seeing values, and exact code
  computes. It was perfect on trained wording at any number size, but poor on new wording. So the
  guide makes unseen wording the first gate, with a stop condition.
- **Data flaw found:** in tree, the branch with the most children is always right when the goal is
  not an option.
- **My mistake, fixed:** a checking script assumed one impact level in the binary rule and reported
  592 wrong labels. The labels are right.

## 30. Review of the M4 guide (version 2)

The owner asked for a reassessment, not a polish. I tested what version 1 had only claimed.

- **Language:** one general language now runs the whole seed. Version 1's graph program was wrong
  and ranking was missing. The 4 unexplained ordinal cases are wrong seed labels (float rounding).
- **Wording:** pretrained word vectors raised new-wording programs from 52% to 83%. My first vector
  test was invalid: the compact file gives opposites the same vector. Hiding random words looked
  good with one seed and did not hold with a second, so it was dropped.
- **Knowing when it is wrong:** three readers that must agree answer 75% with 4% wrong.
- **Routing:** untrained matching by word meaning gets 84%.
- **Redefined:** structured decisions ship first, and "confirm" joins "answer" and "abstain".

## 31. Second review and the phrase-learning proposal

The owner asked for a review, then for something more innovative. Existing rows only, no training.

- **Wording test too easy:** a keyword rule matches the word-vector reader (83.4% against 82.8%).
- **Uncertainty:** 4.3% wrong among answered has a range of 0.2-11%, because only 50 wordings exist.
- **Language gaps:** ties, units, missing fields, divide by zero. To settle before stage 1.
- **Idea, dropped:** comparing the readers' answers instead of their programs (75% to 76% answered).
- **Idea, proposed:** remember each phrase once a user has settled it. About 14 questions over 4,800
  decisions in simulation, assuming the user is always right and phrases repeat.
- The guide itself was left unchanged at this point.

## 32. Third review and version 3 of the guide

The owner asked for a review, then to record it and write version 3. Existing rows only, no training.

- **Phrase learning overstated:** counting parameter order gives 300 phrases, not 50. Named parameters
  fix the key.
- **Agreement is not enough:** all three readers took "return the top value" as minimum, every time. So
  written questions are confirmed by default.
- **Language rewritten** as its own document with 52 cases, and run in a Python prototype, because
  version 1's language had errors that only running it showed. The cases and prototype have one author,
  and the seed data was not available, so the seed check is still to do.
- **Not verified:** whether ordinal questions state their weights. The log is cut at 120 characters.

### Steps taken

1. Unpacked the package, checked every checksum, and read the design documents, scripts and M4 logs. The
   M3 allocator logs were listed but not all read; the two timing tables were.
2. Reran `ana2.py` and the three `review2/` scripts: output identical.
3. Fed the prototype language awkward input, which exposed the silent errors.
4. Rebuilt the phrase simulation with parameter order counted, then with parameter names blanked.
5. Looked at how each reader took the wordings behind the agreed errors.
6. Compared word vectors with the other readers, paired by wording, and worked out gate sizes.
7. Rechecked the allocator claim: M2 is faster than the system allocator in all five rounds, 23% on average.
8. Gave the owner the review; they asked to record it and start writing.
9. Wrote the language prototype and cases, then the spec, the third review and version 3.
10. Moved version 2 to `history/`, corrected the links and statuses, rebuilt the checksums and the zip.
11. The owner asked whether everything was recorded. The findings were; the full list of ideas and these
    steps were not, so [`M4-IDEAS.md`](M4-IDEAS.md) and this section were added.

**Changes while writing the cases:** a case with an unknown node name was removed because it used an
invalid constant; another case covers a missing node. The step-limit case first needed 4,000 steps and made
the file ten times larger, so cases can now set a smaller limit.

**Known gap in the prototype:** it limits steps but not nesting depth, which the spec asks for. (Closed in
section 33.)

## 33. Fourth review and version 3.1

The owner asked for a review, then to record it with its steps and write the fixes, and **not to start the
Rust**. No Rust was written and no model trained.

- **Main finding:** version 3 still let a misspelled option lose silently, through `edge`.
- **Cases too thin:** the 52 cases missed 14 of 17 deliberate breaks. There are now 132, and all 67 breaks in
  the new list are caught.
- **Confirming had a hole:** 75% of questions showed one suggestion only, the agreed one.

### Steps taken

1. Unpacked the package, checked all 116 checksums and the links between documents, and read the documents
   and most scripts. The M3 allocator logs were not read one by one; the timing and profile tables were.
2. Reran `ana2.py` and every script in `review2/` and `review3/`: output identical. The first run of
   `baselines.py` failed because I gave it the wrong path; the second matched.
3. Fed the version 3 prototype 27 awkward inputs (`gaps.py`). This showed the `edge` fault, numeric names,
   invented bounds and three kinds of crash.
4. Broke the prototype in 17 ways and reran its cases.
5. Measured how often the right rule is among the suggestions.
6. Gave the owner the review; they asked to record it, write the fixes and leave the Rust.
7. Copied version 3 of the guide, the language and its cases to `history/`.
8. Wrote `lang31.py` from `lang3.py`, 80 new cases, and `mutants.py`.
9. Two of the 67 breaks were missed at first, because two new cases would have failed for another reason
   as well. Both cases were tightened.
10. Tested the contrasting rule. It gained less than expected (89.1% to 91.3%), so the guide says so.
11. Updated the language, guide, roadmap, ideas list and READMEs, and rebuilt the checksums and the zip.

**Limits:** the prototype, cases and breaks have one author. The breaks were chosen by hand, so passing them
does not prove the cases complete. The seed data was not in the package, so the language has still not run on it.

## 34. Fifth review and version 3.2

The owner asked for a review, then for three things: write version 3.2, add automatic breaks and a better
generator, and run the language on the seed. **The first two are done. The third is not:** the seed data was
not in the package or anywhere else I could reach, so only its script exists. No Rust was written and no model trained.

- **Main finding:** version 3.1 still let one mistyped *link* change the winner, with `Ok`.
- **The breaks had been too kind:** 67 chosen breaks were all caught, but 104 of 543 automatic ones were not.
- **The random programs hardly tested links:** in 200,000, only 10 decisions used `edge` and 4 used `path`.

### Steps taken

1. Checked all 129 checksums and 94 links; no fault. Reran the fourth review's scripts and `ana2.py`: same
   output. The scripts in `review2/` and `review3/` were not rerun this time.
2. Attacked the 3.1 prototype by hand, then with automatic breaks, and counted what its random programs reach.
3. Gave the owner the review; they asked for the three things above.
4. Wrote `lang32.py`, converted the 132 cases and added 233. Cases 54 and 55 changed because their list of nodes was
   incomplete, which is now an error.
5. Wrote `random32.py`. Routes are compared with a second method: 46,873 routes, all equal.
6. Wrote `mutate.py` and `breaks.py`. The first run left 23 breaks unnoticed. Most were real gaps and got a
   case. One showed a check in `lang32.py` that could never fire; I removed it. I first took five others for harmless, but
   a number in place of a list would have crashed; they have cases now. Six remain and cannot change a result.
7. Copied 3.1 of the guide, language and cases to `history/`.
8. Looked for the seed, did not find it, wrote `seed32.py` and tried it on made-up rows, including
   rows with faults put in on purpose.
9. Updated the guide, language, roadmap, ideas and READMEs, and rebuilt the checksums and the zip.

**Mistakes:** the first break script compared an old line and stopped; its 20-second limit for breaks that hang
made it slow, now 8 seconds.

**Limits:** prototype, cases and breaks still have one author. The made-up rows copy the seed's shape as the older scripts
describe it; the real wording may differ, and then `seed32.py` needs small changes first.

## 35. Sixth review and version 3.3

The owner asked for a review, then to record it and write version 3.3. No Rust was written and no model trained.

- **Main finding:** the script for the next step, `seed32.py`, could pass on garbage.
- **Typing mistakes:** a link typed to another *listed* node still changed the winner in silence. Now half of them warn.
- **Gates:** 20 people could not have passed the people gate, nor a reader at 91% the suggestion gate.

### Steps taken

1. Checked all 144 checksums and 132 links. Reran the checks of review 5 and the scripts of reviews 2 to 4 (`lang3.py`, `lang31.py` and `gaps.py` only while writing 3.3): same output.
2. Attacked the 3.2 prototype by hand, gave `seed32.py` bad files, and worked out the gates.
3. Gave the owner the review; they asked for it to be recorded and for version 3.3.
4. Copied 3.2 of the guide, language and cases to `history/`.
5. Wrote `lang33.py` from `lang32.py`. Before any case was changed, one of the 365 differed: the one that now has a second warning.
6. Added 55 cases, with expected results written from the rules, and gave every error case all four results.
7. Wrote `seed33.py` and `seed_check.py`, `typo.py` and `gates.py`; brought `random33.py`, `mutate.py` and `breaks.py` up to date.
8. The first break run left nine unnoticed: the known six, and three real gaps that now have cases.
9. Updated the guide, language, roadmap, ideas and READMEs, and rebuilt the checksums and the zip.

**Mistakes:** the review first asked for all band labels to be offered, which the seed itself does not do; dropped before it reached the
language. `seed_check.py` first reported a fault that was its own: it replaced an empty table by the full one.

**Limits:** the seed has still not been run. A wrong but valid link, value or number cannot be seen. The gate figures rest on a guessed correlation.

## 36. Seventh review, version 3.4 and the Rust engine

The owner supplied Review 7 and asked for four things: version 3.4 of the language, stage 1 in Rust, a shared-weights arm in Axiom Forge, and a
prototype of the bounded simulation. The last two are in `axiom-forge-burn/` and `bounded-sim/`, beside this package.

- **Main finding:** "working values never overflow" could not be kept with 256 bits, or any fixed size. Now every step must fit.
- **Rust:** `foundry-exec`, no dependencies, gives the same bytes as the Python on a million random requests.
- **Still open:** the seed. `data/decisions/` was not supplied, so stage 1 is not finished.

### Steps taken

1. Checked the supplied checksums and reran version 3.3: 420 of 420.
2. Copied 3.3 of the guide, language and cases to `history/`; wrote `lang34.py` and rewrote the language document.
3. Settled the review's points on arithmetic, size limits, overflow wording and silent misspellings; wrote down the request and the result as JSON with schemas.
4. Added 74 cases and 82 whole requests, with expected results written from the rules.
5. Broke the prototype 885 times (65 by hand). Eight breaks go unnoticed; none of them can change a result.
6. Wrote the Rust engine from the document. On the first run 490 of 494 cases passed.
7. Compared both engines on random requests, about one in ten damaged as text.
8. Broke the Rust automatically with `cargo mutants` (`rust-mutants.txt`).

**Mistakes:** a case whose exact text was wrong made the first break run say that all 821 breaks were noticed, because the unbroken prototype failed
too; the script now checks that first. New requests for the depth limit at first tested something else (`const` from a reader); the one at exactly
64 levels showed it. The Rust first left out a `TypeError` beside a missing route; found by reading it against the Python, and now
a case. No request had a number like `0e-5` or `1234,567`, or counted depth through every part of a step; breaking the Rust showed it, the random comparison
had not. The first schema needed 10 GB to check
one request; it is now split by step name.

**Limits:** one author wrote the document, cases, Python and Rust, so a misunderstood rule is wrong in all of them. The people test's
larger pool of questions (Review 7) is not settled. fslabsallocator has not been measured on the engine yet; its requests have
a known maximum size, which makes it a first workload for D15.
