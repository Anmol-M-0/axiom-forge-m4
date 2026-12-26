# Architecture

## Pipeline

```text
Domain pack
  ├─ concept ontology
  ├─ typed relations
  ├─ definitions / rules / boundary facts
  ├─ scenario generators
  └─ deterministic oracle functions
          │
          ▼
Underlying semantic scenario
  ├─ input values / context
  ├─ target operation
  ├─ edge-case classification
  └─ stable scenario + split-group IDs
          │
          ▼
Oracle and derivation
  ├─ exact target value
  ├─ short explanation
  └─ verification payload
          │
          ▼
Surface realization
  ├─ question renderers
  ├─ controlled paraphrase variants
  └─ SFT messages
          │
          ▼
Dataset build
  ├─ knowledge.jsonl
  ├─ examples.jsonl
  ├─ sft.jsonl (train only)
  ├─ split exports
  └─ coverage + SHA-256 manifest
          │
          ▼
Validation gates
  ├─ recompute labels
  ├─ required-field and referential integrity
  ├─ split-group leakage checks
  ├─ boundary invariants
  └─ concept / family coverage
```

## Components

- `ontology.py`: semantic vocabulary. Concepts and edges are first-class data, not inferred from question text.
- `oracles.py`: executable functions that determine truth for supported mathematical tasks.
- `domains/numbers.py`: enumerates and samples scenarios, maps them to concepts, and renders question variants.
- `pipeline/generate.py`: serializes canonical records, SFT messages, split exports, coverage, and manifest.
- `pipeline/validate.py`: re-runs oracle payloads and checks structure, data provenance, split groups, and hashes.
- `pipeline/coverage.py`: reports whether concept and task families are represented.

## Why separate scenario generation from language rendering?

The scenario contains the actual semantics: operands, constraints, world context, and target. Rendering only changes how the question is expressed. This lets the same underlying problem be rendered several ways while preserving one target and one split group. It also makes it possible to replace or expand surface renderers without changing the oracle.

## Why deterministic oracles first?

For numbers, the target is exactly computable. The generator should not introduce answer noise where exact computation is available. In domains without complete algorithms, the pack must declare the target source: reviewed rule, licensed source record, expert annotation, or an explicitly probabilistic target. It must not silently downgrade a guess to ground truth.

## Extension boundary

Each future domain pack should implement:

- typed ontology records;
- scenario constructors with explicit factor metadata;
- an oracle or source-backed target resolver;
- renderers separated from scenario construction;
- coverage requirements;
- validators and domain-specific boundary tests.

A shared interface and plugin registry are planned after at least two additional domain packs demonstrate the need; v0.1 keeps the first domain direct and inspectable.
