# **M4 Design v3.3 — User Review**

Strong architectural direction

Not implementation-ready yet

**My assessment:** This is a substantial improvement over an architecture that asks a small neural network to understand a question, perform calculations, and make a decision entirely through its weights.

The most important decision is correct: **separate understanding from computation.** Let learned models interpret intent and suggest executable rules; let deterministic code perform the actual computation.

I would approve the direction and the Stage 1 research, but I would not yet approve the complete M4 implementation.

I reviewed the architecture, language specification, six earlier reviews, historical versions, test scripts, experimental results, roadmap, worklog and phrase-learning proposal.

## **1. What is particularly good**

### **A. Separating intelligence from computation**

The four-part architecture is compelling:

**Compute**

Exact Rust rule engine. No model required.

**Read**

Neural readers interpret questions and propose rules.

**Confirm**

The user verifies the intended rule.

**Judge**

Learned semantic scoring for decisions involving meaning.

This gives you several important properties:

- Deterministic execution.
- Reproducible decisions.
- Traceable reasoning.
- An engine that works without trained models.
- The possibility of replacing readers without rewriting the computation engine.

Most importantly, model accuracy no longer directly determines arithmetic accuracy.

### **B. The rule language is considerably more mature**

`M4-LANGUAGE.md` is arguably the strongest technical part of the package.

I particularly like:

- Exact rational arithmetic instead of floating-point calculations.
- Explicit units and scales.
- Named parameters instead of positional parameter dependence.
- Strict handling of missing fields.
- Explicit `Tie`, `Missing`, `TypeError`, `NoPath` and other outcomes.
- No loops or recursion.
- Step limits and nesting limits.
- Restrictions on what a reader-generated program can execute.

The decision to refuse ambiguous inputs rather than silently produce an answer is particularly important.

### **C. The reviews actually improve the design**

The sixth review is useful because it does not simply congratulate previous work.

Examples include:

- Finding that the previous seed acceptance script could pass on garbage.
- Finding that a mistyped graph link could silently change the winner.
- Discovering that the language prototype and specification disagreed.
- Discovering that the original statistical gates were too weak.
- Correcting the proposal around tree contrasts and unused parameters.

That iterative approach is exactly what this project needs.

### **D. Confirmation is a better default than model agreement**

The discovery that three readers could consistently interpret "return the top value" as minimum is particularly important.

It demonstrates why independent-looking neural predictions are not necessarily independent evidence.

The new design correctly makes confirmation the default, rather than treating ensemble agreement as proof.

## **2. Important problems to address**

These are the findings I would prioritize.

### **P0 — The actual seed has not been tested**

Release blocker

This is the largest outstanding validation gap.

The documentation repeatedly states that:

- Version 3.3 has not run against the real seed.
- `data/decisions/` is absent.
- The 51,902 / 51,906 result comes from earlier prototype work.
- `seed33.py` has been tested against fabricated data, not the actual dataset.

The new acceptance checker is an improvement, but it cannot establish that the current language correctly represents the real data until that data is supplied.

**Recommendation:**

Before implementing Rust, run the acceptance script against the actual `train.tsv` and `val` datasets.

I would not sign off on Stage 1 without this.

### **P0 — The exact arithmetic specification has an inconsistency**

`M4-LANGUAGE.md`, section 2, says:

> Working values never overflow: products and comparisons need 256-bit integers.

However, the language also allows nested arithmetic expressions.

Consider:

\\[ \frac{(2^{100}\times 2^{100})\times 2^{100}}{2^{200}} =2^{100} \\]

All input numbers fit within the stated input range, and the final answer fits within the permitted output range.

However, the intermediate numerator reaches \\(2^{300}\\), exceeding 256 bits.

Consequently, a fixed 256-bit intermediate representation cannot guarantee the stated semantics for every valid expression.

**Recommendation:**

Choose one of these approaches:

1. Arbitrary-precision rational arithmetic with explicit resource limits.
2. Cancellation-aware arithmetic with a formally established intermediate bound.
3. Explicitly restricted expression complexity and a revised overflow contract.

I prefer the first, provided resource limits are clearly defined.

This needs resolution before writing the Rust executor.

### **P0 — Resource limits are incomplete**

The language has:

- Maximum nesting depth.
- Maximum execution steps.
- Nonnegative graph costs.
- Restrictions on numeric input length.

However, the specification does not adequately bound the entire input.

For example, what happens with:

- Millions of options?
- Millions of graph nodes?
- Extremely large strings?
- Hundreds of thousands of fields?
- An enormous JSON document?
- A very large `values` dictionary?

A 100,000-step evaluation limit does not protect the parser, input validation, allocations or frontend.

**Recommendation:**

Define explicit limits for:

| Resource         | Required limit           |
| ---------------- | ------------------------ |
| Input document   | Maximum bytes            |
| Options          | Maximum count            |
| Fields and facts | Maximum count            |
| Graph            | Maximum nodes and links  |
| Text             | Maximum bytes per value  |
| Program          | Maximum serialized size  |
| Execution        | CPU and memory budgets   |
| Request          | Cancellation and timeout |

These should be enforced before expensive processing begins.

### **P1 — The language needs a formal interchange contract**

The specification describes programs as nested JSON lists and inputs as structured collections.

However, several input structures are still described informally, particularly `facts`, `fields`, and the precise serialization contract.

For two independent implementations to agree, the specification needs more than matching Python prototype behavior.

I would add:

- JSON Schema for program inputs.
- JSON Schema for program ASTs.
- Canonical serialization rules.
- Exact output and trace schemas.
- A complete error-code registry.
- Explicit version compatibility rules.

This becomes especially important when Rust and Python must produce identical outcomes.

### **P1 — The human validation statistics need improvement**

The 80-person pilot/gate approach is a good improvement over the original proposal.

However, the current calculation primarily considers correlation between answers from the same participant.

There is another dependency: multiple participants may answer the same questions.

That creates two sources of clustering:

1. Participant-level correlation.
2. Question-level correlation.

The proposed design-effect adjustment does not adequately establish how both affect the confidence interval.

**Recommendation:**

Use a crossed participant/question evaluation design and analyze it with a two-way clustered or mixed-effects statistical method.

Also define precisely how the ground-truth intended rule is established.

This matters because the entire confirmation mechanism depends on the proposition that users can reliably identify the correct rule.

### **P1 — The semantic judge is not sufficiently validated**

The current judge uses best-match word similarity between option words and state words.

This is a reasonable baseline, but it has important limitations:

- Negation.
- Context.
- Relationships between entities.
- Responsibility versus association.
- Semantic roles.
- Conflicting descriptions.

The reported validation set has only 25 workflows.

Even with zero errors on 25 independent examples, the one-sided 95% upper confidence bound on the error rate is approximately 11.3%.

That is not enough to establish the proposed 5% error target.

**Recommendation:**

Keep the judge in permanent confirmation mode until it passes a substantially larger, independently authored evaluation across unseen domains.

Do not treat the current 84–100% results as evidence that it is ready for autonomous decisions.

### **P1 — The neural reader needs a reproducible training specification**

The architecture provides:

- 300-dimensional pretrained vectors.
- 2–4 layers.
- Width 64–128.
- Three seeds.
- Structured program output.

That is a good starting point, but it is not yet a reproducible model design.

I would add:

- Exact encoder architecture.
- Decoder or structured prediction mechanism.
- Tokenization and pointer representation.
- Training objective and loss.
- Program validity handling.
- Confidence estimation.
- Calibration protocol.
- Training and inference resource budgets.

The 15 MB quantized word-vector table also needs an explicit acceptance experiment. The document correctly identifies that quantization may collapse important opposites.

One further issue: the measured suggestion accuracy is approximately 91%, while the proposed gate is 90% with statistical confidence. The review estimates that a reader genuinely operating at 91% may require around 5,420 independent wordings to pass with 80% probability.

That is a major data-collection constraint, not a minor implementation detail.

## **3. Other design concerns**

| Area              | Finding                                                                     | Recommendation                                               |
| ----------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------ |
| Graph correctness | 4.8% of the tested link mutations still change the winner without a warning | Require trusted graph identifiers or confirmation            |
| Text values       | Unlisted misspellings can silently eliminate options                        | Require enumerated schemas for relevant categorical fields   |
| Contrasting rules | Most contrast definitions have not been tested with people                  | Validate every supported rule family                         |
| None of these     | The recovery workflow is insufficiently specified                           | Allow correction, rephrasing or explicit abstention          |
| Phrase learning   | A wrong confirmation can persist indefinitely                               | Require versioning, audit history and revocation             |
| Schema identity   | Rulebook keys need stronger schema identity                                 | Fingerprint field semantics, types, units and allowed values |
| Allocator         | D6c/D15/D16/D17 expand the scope of M4                                      | Keep allocator milestones independently gated                |

One UX issue deserves special attention.

The confirmation interface must not merely show:

- Rule A and its result.
- Rule B and its result.
- None of these.

It must also explain what happens when the user selects none.

For a non-technical user, there needs to be a clear correction path without requiring them to understand the internal rule language.

## **4. My recommended implementation sequence**

I would preserve the seven stages but strengthen their exit criteria.

1. **Stage 1 — Exact execution**

   Freeze the language specification, resolve rational arithmetic, obtain the real seed, build the Rust executor and establish cross-implementation conformance.

   Highest priority
2. **Stage 2 — Dataset and rule generation**

   Establish independent authorship, held-out rule families, new schemas and strong shortcut baselines.
3. **Stage 3 — Reader and confirmation**

   Implement the frontend and readers. Test the confirmation interface before allowing automatic answers.
4. **Stage 4 — Semantic judge**

   Introduce semantic routing separately, with its own evaluation and error threshold.
5. **Stage 5 — Adversarial safety**

   Test injected content, malicious field names, malformed data, invalid options and refusal behavior.
6. **Stage 6 — Phrase learning**

   Introduce the rulebook only when real request logs demonstrate sufficient phrase reuse.
7. **Stage 7 — Locked evaluation**

   Compare against M3, the keyword baseline and single-reader baseline on genuinely unseen data.

I would also keep the allocator work progressing independently. D15 and D16 should not become dependencies for delivering the exact computation engine.

## **5. Validation I performed**

I independently ran several checks against the uploaded package.

**Package integrity**

Passed

All 164 SHA256 manifest entries verified.

**Language test cases**

Passed

`lang33.py`: all 420 cases passed, with no uncovered outcomes.

**Seed checker fault injection**

Passed

All the included deliberate bad-input tests behaved as expected.

**Link typo experiment**

Known limitation reproduced

The 20,000-case experiment reproduced the reported 4.8% of mutations that changed the winner without a warning.

**Statistical gate calculations**

Reproduced

The gate calculations match the included results.

**Full random and mutation tests**

Not independently rerun

Their recorded outputs are present, but I did not complete an independent rerun of the full expensive suites.

**Real seed acceptance**

Not tested

The actual seed dataset is absent from the package.

## **6. Final verdict**

My assessment is that M4 has a strong foundation and a sensible architecture, but there are three different maturity levels within the proposal:

| Component             | Assessment                                                |
| --------------------- | --------------------------------------------------------- |
| Exact rule execution  | Close to implementation, pending blockers                 |
| Neural rule reader    | Research prototype, needs more validation                 |
| Semantic judge        | Experimental baseline, not ready for autonomous decisions |
| Phrase learning       | Sensible optional extension                               |
| Allocator integration | Separate, independently measurable workstream             |

