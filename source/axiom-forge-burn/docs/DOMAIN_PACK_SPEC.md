# Domain pack specification

A domain pack is a versioned contract between subject knowledge, generation, and evaluation.

Required sections:

1. **Scope and exclusions** — what the pack claims to cover, and what it does not.
2. **Concept ontology** — stable IDs, names, definitions, prerequisites, aliases and typed relations.
3. **Knowledge units** — definitions, rules, theorems, examples, counterexamples, exceptions and source provenance.
4. **Generation factors** — semantic dimensions varied by the generator (not just names and wording).
5. **Scenario families** — ideal/programmatic cases, empirical/application cases, ambiguous cases, negative cases, boundary cases and compositions.
6. **Target oracle** — exact executable rule or a source-backed/human-reviewed label process. Target confidence/source type must be explicit.
7. **Renderers** — controlled language/symbol/format variations independent of target calculation.
8. **Coverage requirements** — required concepts × relations × task forms × boundaries × scenario types.
9. **Split plan** — group-level leakage controls and at least one intentional distribution shift.
10. **Validation plan** — oracle recomputation, schema checks, reference integrity, deduplication, and independent challenge set.
11. **Provenance/license** — data owner, upstream revision, license, transformation steps and allowed uses.

## Target-quality levels

- `exact_oracle`: computed by a deterministic algorithm with property tests.
- `reviewed_rule`: derived from a versioned rule/theorem with reviewed interpretation.
- `source_grounded`: supported by identified source material, including citation and source revision.
- `human_annotated`: label reviewed by qualified annotators with disagreement policy.
- `model_generated_unverified`: never silently upgraded to a gold target; requires review or filtering.

A pack cannot export a gold training label without identifying which level produced it.
