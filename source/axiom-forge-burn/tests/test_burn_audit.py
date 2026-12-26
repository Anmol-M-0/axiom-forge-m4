from __future__ import annotations
import importlib.util
import json
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "burn" / "audit_m1b_replications.py"
SPEC = importlib.util.spec_from_file_location("audit_m1b_replications", MODULE_PATH)
assert SPEC and SPEC.loader
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def _metrics(rows):
    return {"predictions": rows}


def test_paired_cluster_bootstrap_uses_same_examples_and_clusters():
    left = _metrics([
        {"example_id": "a", "operand_group": "g1", "exact_match": False},
        {"example_id": "b", "operand_group": "g1", "exact_match": False},
        {"example_id": "c", "operand_group": "g2", "exact_match": True},
    ])
    right = _metrics([
        {"example_id": "a", "operand_group": "g1", "exact_match": True},
        {"example_id": "b", "operand_group": "g1", "exact_match": False},
        {"example_id": "c", "operand_group": "g2", "exact_match": True},
    ])
    result = AUDIT.paired_cluster_bootstrap(left, right, reps=200, seed=7)
    assert result["paired_accuracy_delta_B1_minus_B0"] == 1 / 3
    assert result["cluster_count"] == 2
    assert result["example_count"] == 3


def test_paired_cluster_bootstrap_rejects_different_example_sets():
    left = _metrics([
        {"example_id": "a", "operand_group": "g1", "exact_match": True},
    ])
    right = _metrics([
        {"example_id": "b", "operand_group": "g1", "exact_match": True},
    ])
    try:
        AUDIT.paired_cluster_bootstrap(left, right, reps=50, seed=3)
    except ValueError as exc:
        assert "example IDs differ" in str(exc)
    else:
        raise AssertionError("unpaired rows must not be accepted")


def test_paired_cluster_bootstrap_rejects_cluster_mismatch():
    left = _metrics([
        {"example_id": "a", "operand_group": "g1", "exact_match": True},
    ])
    right = _metrics([
        {"example_id": "a", "operand_group": "g2", "exact_match": True},
    ])
    try:
        AUDIT.paired_cluster_bootstrap(left, right, reps=50, seed=3)
    except ValueError as exc:
        assert "operand-group mismatch" in str(exc)
    else:
        raise AssertionError("mismatched clusters must not be accepted")


def test_runs_of_different_recipes_are_not_compared(tmp_path):
    arms = ("B0_answer_only", "B1_intermediate_supervision")
    for arm in arms:
        for seed in AUDIT.SEEDS:
            run = tmp_path / arm / f"seed-{seed}"
            run.mkdir(parents=True)
            (run / "run_manifest.json").write_text(json.dumps({"recipe": 2}))
    assert AUDIT.shared_recipe(tmp_path, arms) == 2
    (run / "run_manifest.json").write_text("{}")  # as written before recipes were numbered
    try:
        AUDIT.shared_recipe(tmp_path, arms)
    except ValueError as exc:
        assert "different recipes" in str(exc)
    else:
        raise AssertionError("mixed recipes must not be accepted")
