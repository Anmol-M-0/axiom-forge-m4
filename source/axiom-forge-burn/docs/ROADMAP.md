# Roadmap

## M0 — project foundation **Status: complete**

- New standalone project and packaging.
- Canonical knowledge/example/SFT formats.
- Reproducible seed and version metadata.
- CLI generate/validate/coverage/sample commands.
- AI Use-Case Atlas imported as reference catalog.

## M1 — numbers and elementary number theory **Status: complete**

- 20 ontology concepts, 12 relations, 10 rules, 5 boundary facts.
- 20 task families with exact arithmetic or reviewed domain definitions.
- Training, validation, test, magnitude-OOD, composition-OOD splits.
- Oracle recomputation, split-group validation and checksum manifest.
- Starter corpus: 6,354 examples with two surface variants per semantic scenario.

## M2 — stronger numerical coverage and generalization

- Exhaustive finite enumeration profiles and configurable stratified sampling.
- Explicit factor-grid coverage: parity, primality, multiplicity, square status, divisibility, operand order, result size and composition depth.
- Property-based/fuzz testing against independent math libraries where feasible.
- Held-out renderer families and strict template-family split.
- Additional edge cases: signed integers, zero in GCD/LCM conventions, division remainder, fractions and rational numbers.
- Better multi-step Euclidean algorithm derivations.

## M3 — domain-pack engine

- Stable domain-pack interface, plugin registry and versioned semantic DSL.
- Adapt 1–2 low-risk domains from the Atlas (e.g. software fundamentals or simple finance arithmetic) using exact/source-backed oracles.
- Add domain-specific ontology, empirical scenario and misconception generators.
- Coverage-gap planning that recommends which combinations still lack examples.

## M4 — source-backed and empirical data

- Import adapters for licensed/public datasets with source revision and license checks.
- Transform source examples into target task families without losing original labels/provenance.
- Human-reviewed empirical question packs and adjudication tooling.
- Duplicate, near-duplicate, memorization and template leakage analysis.

## M5 — model feedback loop

- Train small reference models and compare baseline architectures.
- Slice error analysis by concept, relation, task form, magnitude, composition and surface.
- Generate targeted examples from measured model weaknesses, but keep a separate evaluation set sealed.
- Evaluate whether data diversity improves compositional and OOD performance over simple token/statistical baselines.

## M6 — training ecosystem integration

- Export Parquet/Arrow and trainer-specific formats.
- Curriculum scheduling and difficulty calibration.
- Deduplication, quality scoring, provenance-aware curation, dataset lineage and incremental builds.
- Optional LLM renderer/reviewer with independent exact or human verification.

## M1 research programme — number-theory hypothesis test **Status: pilot implemented; result pending**

- Narrow the first domain to elementary number theory.
- Define a falsifiable compositional-learning hypothesis and explicit null.
- Generate canonical AST/formal-expression records with exact labels.
- Separate standard operand-group splits, held-out operator compositions, magnitude OOD, and combined OOD.
- Validate labels using an independent oracle implementation.
- Train a random-init character Transformer and compare it with an orderless character-frequency baseline.
- Report exact match, valid output rate, MAE, root-operator slices and expression-depth slices.
- Do not claim positive evidence until three-seed replication and the pre-registered threshold are met.

See `docs/research/NUMBER_THEORY_M1_CHARTER.md`.


## M1 research review — negative pilot **Status: complete**

- Three model seeds trained and reviewed.
- Held-out composition and combined-OOD prediction collapse detected: all answers were the constant `1`.
- Target-prior and post-hoc balanced challenge audit completed.
- No compositional-learning claim accepted.
- Next: run M1b only after freezing the balanced evaluation, collapse controls, AST comparison and intermediate supervision protocol.

See `docs/research/M1_NEGATIVE_FINDINGS.md` and `docs/research/M1B_PRE_REGISTRATION.md`.
