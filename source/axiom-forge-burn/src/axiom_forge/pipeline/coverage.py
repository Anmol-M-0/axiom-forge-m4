from __future__ import annotations
from collections import Counter, defaultdict

REQUIRED_FAMILIES = {
    "concept_definition", "rule_understanding", "parity", "expanded_form", "place_value",
    "prime_classification", "factor_listing", "prime_factorization", "divisibility",
    "arithmetic", "hcf", "lcm", "hcf_lcm_identity", "inverse_arithmetic",
    "counterexample", "word_hcf", "word_lcm", "coprime_relation",
    "composed_grouping", "composed_schedule",
}


def build_coverage(examples: list[dict], knowledge: list[dict]) -> dict:
    family = Counter(e["task_family"] for e in examples)
    split = Counter(e["split"] for e in examples)
    scenario = Counter(e["scenario_type"] for e in examples)
    concept = Counter(cid for e in examples for cid in e.get("concept_ids", []))
    split_family = defaultdict(Counter)
    for e in examples:
        split_family[e["split"]][e["task_family"]] += 1
    record_types = Counter(r["record_type"] for r in knowledge)
    standard_examples = [e for e in examples if e["split"] in {"train", "validation", "test"}]
    standard_families = Counter(e["task_family"] for e in standard_examples)
    return {
        "examples": len(examples),
        "knowledge_records": len(knowledge),
        "example_counts_by_split": dict(sorted(split.items())),
        "example_counts_by_task_family": dict(sorted(family.items())),
        "example_counts_by_scenario_type": dict(sorted(scenario.items())),
        "example_counts_by_concept": dict(sorted(concept.items())),
        "knowledge_counts_by_record_type": dict(sorted(record_types.items())),
        "task_families_by_split": {k: dict(sorted(v.items())) for k, v in sorted(split_family.items())},
        "required_families": sorted(REQUIRED_FAMILIES),
        "missing_families": sorted(REQUIRED_FAMILIES - set(family)),
        "standard_train_validation_test_families": dict(sorted(standard_families.items())),
    }
