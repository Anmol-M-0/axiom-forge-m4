from __future__ import annotations
import json
from collections import Counter, defaultdict
from pathlib import Path

from ..ontology import CONCEPTS
from ..oracles import verify_case
from .coverage import REQUIRED_FAMILIES, build_coverage
from .io import read_jsonl, sha256_file


def validate_dataset(dataset_dir: str | Path) -> dict:
    root = Path(dataset_dir)
    examples = read_jsonl(root / "examples.jsonl")
    knowledge = read_jsonl(root / "knowledge.jsonl")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    errors: list[str] = []
    ids: set[str] = set()
    group_splits: dict[str, str] = {}
    scenario_splits: dict[str, str] = {}
    split_counts = Counter()
    family_counts = Counter()
    concept_ids = {cid for cid, *_ in CONCEPTS}
    knowledge_concepts = {r["record_id"] for r in knowledge if r.get("record_type") == "concept"}
    if knowledge_concepts != concept_ids:
        errors.append("knowledge concept records do not match the registered ontology concepts")
    knowledge_ids = [r.get("record_id") for r in knowledge]
    if len(knowledge_ids) != len(set(knowledge_ids)):
        errors.append("duplicate knowledge record_id")
    prerequisite_graph = {r["record_id"]: list(r.get("prerequisites", []))
                          for r in knowledge if r.get("record_type") == "concept"}
    for record in knowledge:
        rid = record.get("record_id", "<missing>")
        if record.get("record_type") == "concept":
            for dep in record.get("prerequisites", []):
                if dep not in prerequisite_graph:
                    errors.append(f"{rid}: unknown prerequisite concept {dep}")
        elif record.get("record_type") == "relation":
            for endpoint in (record.get("subject"), record.get("object")):
                if endpoint not in concept_ids:
                    errors.append(f"{rid}: relation endpoint is not a known concept: {endpoint}")
        elif record.get("record_type") == "boundary_fact":
            for cid in record.get("concept_ids", []):
                if cid not in concept_ids:
                    errors.append(f"{rid}: boundary fact references unknown concept {cid}")
    visiting, visited = set(), set()
    def visit_prerequisite(node: str) -> None:
        if node in visiting:
            errors.append(f"ontology prerequisite cycle includes {node}")
            return
        if node in visited:
            return
        visiting.add(node)
        for dependency in prerequisite_graph.get(node, []):
            if dependency in prerequisite_graph:
                visit_prerequisite(dependency)
        visiting.remove(node)
        visited.add(node)
    for concept_id in prerequisite_graph:
        visit_prerequisite(concept_id)
    for e in examples:
        eid = e.get("example_id", "<missing>")
        if eid in ids:
            errors.append(f"duplicate example_id: {eid}")
        ids.add(eid)
        required = ("scenario_id", "split_group_id", "split", "task_family", "input", "target", "messages", "concept_ids")
        for field in required:
            if field not in e or e[field] in (None, ""):
                errors.append(f"{eid}: missing required field {field}")
        split = e.get("split")
        if split:
            split_counts[split] += 1
        family_counts[e.get("task_family", "<missing>")] += 1
        group = e.get("split_group_id")
        if group:
            previous = group_splits.setdefault(group, split)
            if previous != split:
                errors.append(f"split-group leakage: {group}: {previous} vs {split}")
        scenario = e.get("scenario_id")
        if scenario:
            previous = scenario_splits.setdefault(scenario, split)
            if previous != split:
                errors.append(f"scenario leakage: {scenario}: {previous} vs {split}")
        for cid in e.get("concept_ids", []):
            if cid not in concept_ids:
                errors.append(f"{eid}: unknown concept id {cid}")
        messages = e.get("messages", [])
        if len(messages) != 3 or [m.get("role") for m in messages] != ["system", "user", "assistant"]:
            errors.append(f"{eid}: malformed SFT message sequence")
        elif messages[1].get("content") != e.get("input"):
            errors.append(f"{eid}: user message does not match input")
        if e.get("oracle_case") is not None:
            try:
                if not verify_case(e["oracle_case"]):
                    errors.append(f"{eid}: oracle recomputation disagrees with stored expected value")
            except Exception as exc:
                errors.append(f"{eid}: oracle verification failed: {exc}")

    required_base = REQUIRED_FAMILIES - {"composed_grouping", "composed_schedule"}
    missing_base = sorted(required_base - set(family_counts))
    if missing_base:
        errors.append(f"missing required base task families: {', '.join(missing_base)}")
    if manifest.get("parameters", {}).get("include_ood", True):
        missing_ood = sorted({"composed_grouping", "composed_schedule"} - set(family_counts))
        if missing_ood:
            errors.append(f"missing required OOD task families: {', '.join(missing_ood)}")
        if not split_counts["ood_magnitude"]:
            errors.append("OOD magnitude split is empty")
        if not split_counts["ood_composition"]:
            errors.append("OOD composition split is empty")
    if not split_counts["train"] or not split_counts["validation"] or not split_counts["test"]:
        errors.append("train, validation and test splits must all be non-empty")

    # Boundary invariants that are particularly easy for a synthetic generator to get wrong.
    for n, expected in ((0, "neither"), (1, "neither"), (2, "prime")):
        if not any(e.get("task_family") == "prime_classification" and e.get("answer_value") == expected
                   and e.get("answer_value") is not None and e.get("oracle_case", {}).get("inputs", {}).get("n") == n
                   for e in examples):
            errors.append(f"prime/composite boundary invariant failed for n={n}")
    if not any(e.get("task_family") == "divisibility" and e.get("oracle_case", {}).get("inputs") == {"n": 0, "d": 2}
               and e.get("answer_value", {}).get("divides") is True for e in examples):
        errors.append("zero-divisibility boundary invariant failed")
    if not any(r.get("record_id") == "rule.unique_factorization" for r in knowledge):
        errors.append("unique prime factorization rule missing from knowledge base")

    coverage = build_coverage(examples, knowledge)
    for name, meta in manifest.get("files", {}).items():
        fpath = root / name
        if not fpath.exists():
            errors.append(f"manifest file missing: {name}")
        elif sha256_file(fpath) != meta.get("sha256"):
            errors.append(f"sha256 mismatch: {name}")
    if len(examples) != manifest.get("record_counts", {}).get("examples"):
        errors.append("manifest example count mismatch")
    sft_rows = read_jsonl(root / "sft.jsonl")
    if any(row.get("metadata", {}).get("split") != "train" for row in sft_rows):
        errors.append("sft.jsonl must contain training examples only")
    if len(sft_rows) != split_counts.get("train", 0):
        errors.append("sft.jsonl must contain every and only training example")
    if len(sft_rows) != manifest.get("record_counts", {}).get("sft_train"):
        errors.append("manifest SFT training count mismatch")
    if len(knowledge) != manifest.get("record_counts", {}).get("knowledge"):
        errors.append("manifest knowledge count mismatch")

    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "example_count": len(examples),
        "knowledge_record_count": len(knowledge),
        "split_counts": dict(sorted(split_counts.items())),
        "task_family_counts": dict(sorted(family_counts.items())),
        "concept_count": len(concept_ids),
        "concepts_referenced": len({c for e in examples for c in e.get("concept_ids", [])}),
        "split_groups": len(group_splits),
        "coverage": coverage,
    }
