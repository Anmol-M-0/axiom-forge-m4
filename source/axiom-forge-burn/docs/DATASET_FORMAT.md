# Dataset format v0.1

All canonical files are UTF-8 JSON Lines. One object per line. Numeric labels are serialized as JSON numbers; structured labels remain objects/lists rather than flattened strings.

## Knowledge record

```json
{
  "record_id": "number.prime",
  "record_type": "concept",
  "domain_id": "numbers",
  "name": "Prime number",
  "definition": "A positive integer greater than 1 with exactly two positive factors: 1 and itself.",
  "prerequisites": ["number.factor", "number.whole"],
  "generator_version": "0.1.0"
}
```

Record types in v0.1: `concept`, `relation`, `rule`, and `boundary_fact`.

## Example record

```json
{
  "example_id": "AFN-00000001",
  "scenario_id": "prime-class:17",
  "split_group_id": "standard|value:17",
  "domain_id": "numbers",
  "split": "train",
  "task_family": "prime_classification",
  "scenario_type": "ideal",
  "concept_ids": ["number.prime", "number.composite", "number.factor", "number.whole"],
  "template_id": "numbers.prime_classification.surface_01",
  "difficulty": "standard",
  "language": "en",
  "input": "Classify 17: is it prime, composite, or neither?",
  "target": "17 is prime.",
  "answer_value": "prime",
  "answer_type": "classification",
  "explanation": "Its only positive factors are 1 and 17, so it has exactly two positive factors.",
  "oracle_case": {
    "oracle": "classify_prime_composite",
    "inputs": {"n": 17},
    "expected": "prime"
  }
}
```

Additional required metadata includes `messages`, `source_kind`, and `generator_version`; the full output record is authoritative.

## SFT format

`sft.jsonl` contains **training records only**:

```json
{
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ],
  "metadata": {
    "example_id": "AFN-00000001",
    "split": "train",
    "task_family": "prime_classification",
    "concept_ids": ["number.prime"]
  }
}
```

Validation/test/OOD SFT exports are stored separately under `splits/` to discourage accidental leakage.

## Oracle payload

`oracle_case` records the exact executable function, arguments, and expected value. The validator recomputes this field. For word problems, the oracle recomputes the full structured grouping answer. The schedule oracle recomputes the LCM interval, day offset, and 24-hour clock value.

## IDs and provenance

- `example_id`: dataset-row identifier.
- `scenario_id`: semantic scenario, shared across render variants.
- `split_group_id`: group that must remain wholly in one split.
- `template_id`: the renderer identifier.
- `concept_ids`: ontology concepts required by the example.
- `source_kind`: `programmatic_oracle`, `curated_domain_definition`, `curated_domain_rule`, or `curated_misconception`.
- `generator_version`: version of the generation logic.

The manifest records the seed, parameters, counts, and SHA-256 hashes.
