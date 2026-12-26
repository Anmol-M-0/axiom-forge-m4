#!/usr/bin/env python3
"""Static integrity checks for the Burn source archive (not a Rust compiler)."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
errors: list[str] = []
checks: list[str] = []

def require(condition: bool, message: str) -> None:
    if condition:
        checks.append(message)
    else:
        errors.append(message)

cargo = (ROOT / "Cargo.toml").read_text()
require('version = "=0.22.1"' in cargo, "Burn version is exactly pinned to 0.22.1")
require('features = ["std", "optim", "flex", "store"]' in cargo, "Flex CPU, optimizer/autodiff and checkpoint-store features are enabled")
require('edition = "2024"' in cargo, "Rust edition 2024 is declared")
require('rust-version = "1.95"' in cargo, "minimum Rust version matches Burn 0.22.1 requirements")

manifest = json.loads((ROOT / "configs/model-capability-manifest.json").read_text())
require(manifest["learning_contract"]["negative_or_malformed_training_examples"] is False,
        "capability manifest preserves positive-only neural training")
require(manifest["learning_contract"]["oracle_targets_are_model_inputs"] is False,
        "capability manifest prohibits oracle target leakage")
require(manifest["reliability"]["sequence_probability_calibrated_for_answer_correctness"] is False,
        "capability manifest does not overstate sequence probability calibration")
require(manifest["capabilities"]["compositional_generalization"].startswith("pending"),
        "unmeasured neural capability remains pending")

config = json.loads((ROOT / "configs/burn-m1b.json").read_text())
require(config["seeds"] == [20261228, 20261229, 20261230], "three fixed replication seeds are declared")
require({a["trace_weight"] for a in config["arms"]} == {0.0, 0.25}, "answer-only and intermediate-supervision arms are declared")

second = json.loads((ROOT / "configs/burn-m1b-r2.json").read_text())
added = {"recipe", "replaces", "intermediate_loss", "notes"}
require({k: v for k, v in second.items() if k not in added} == {k: v for k, v in config.items() if k not in added},
        "recipe 2 differs from the frozen recipe 1 only in the intermediate loss")
require("--recipe 2" in (ROOT / "scripts/burn/run_m1b_replications.sh").read_text(), "replication script names its recipe")

ast = (ROOT / "src/ast.rs").read_text()
feature_fn = ast.split("pub fn encode_ast_features", 1)[1].split("/// Construct training-only", 1)[0]
require("evaluate(" not in feature_fn and "root_value" not in feature_fn,
        "model-visible AST feature path does not call the oracle or construct target values")
require("pub fn encode_ast_features" in ast, "feature-only input encoder exists")
require("write_intermediate_targets" in ast, "intermediate labels are computed by a separate supervision path")

train = (ROOT / "src/train.rs").read_text()
require("positive_only_training: true" in train, "run manifest identifies positive-only training")
require("training_majority_answer" in train, "training-prior shortcut baseline is recorded")
require("dataset_manifest_sha256" in train, "dataset provenance hash is recorded")

eval_source = (ROOT / "src/eval.rs").read_text()
require("top_prediction_share" in eval_source and "training_majority_baseline_accuracy" in eval_source,
        "evaluation exposes prediction collapse and training-majority baselines")
require("constrained_integer_logits" in eval_source, "output decoder applies deterministic integer grammar constraints")
require("by_template_skeleton" in eval_source and "macro_exact_by_target" in eval_source,
        "evaluation reports template- and answer-class generalization")
require("operand_group: example.operand_group.clone()" in eval_source,
        "per-example predictions preserve cluster IDs for paired evaluation")

balanced = ROOT / "research/data/number-theory-m1/ood_composition_balanced.jsonl"
require(balanced.exists(), "post-hoc balanced diagnostic is included")

script = ROOT / "scripts/burn/run_m1b_replications.sh"
require(script.exists() and script.stat().st_mode & 0o111, "replication script is executable")
audit_script = ROOT / "scripts/burn/audit_m1b_replications.py"
require(audit_script.exists() and audit_script.stat().st_mode & 0o111,
        "paired cluster-bootstrap audit script is executable")

if errors:
    print("STATIC VALIDATION: FAIL")
    for item in errors:
        print(f"  FAIL: {item}")
    sys.exit(1)
print("STATIC VALIDATION: PASS")
for item in checks:
    print(f"  PASS: {item}")
print("NOTE: this checks source/config consistency only; it is not a Rust compile or model-training run.")
