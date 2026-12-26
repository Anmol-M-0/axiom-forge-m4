#!/usr/bin/env python3
"""Post-run, paired cluster audit for fixed Burn M1b B0/B1 replications."""
from __future__ import annotations
import argparse
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

SEEDS = (20261228, 20261229, 20261230)
SPLITS = ("ood_composition", "ood_composition_balanced_diagnostic", "ood_magnitude", "ood_combined", "test")


def read_run(root: Path, arm: str, seed: int) -> dict:
    path = root / arm / f"seed-{seed}" / "evaluation.json"
    if not path.exists():
        raise FileNotFoundError(f"missing evaluation: {path}")
    return json.loads(path.read_text())


def shared_recipe(root: Path, arms: tuple[str, ...]) -> int:
    """The recipe all runs were trained with; runs from before recipes were numbered are recipe 1."""
    recipes = {
        json.loads((root / arm / f"seed-{seed}" / "run_manifest.json").read_text()).get("recipe", 1)
        for arm in arms for seed in SEEDS
    }
    if len(recipes) != 1:
        raise ValueError(f"runs of different recipes cannot be compared: {sorted(recipes)}")
    return recipes.pop()


def paired_cluster_bootstrap(left: dict, right: dict, reps: int, seed: int) -> dict:
    """Bootstrap paired accuracy differences by operand_group cluster."""
    left_rows = {r["example_id"]: r for r in left["predictions"]}
    right_rows = {r["example_id"]: r for r in right["predictions"]}
    if left_rows.keys() != right_rows.keys():
        raise ValueError("B0/B1 evaluation example IDs differ; paired audit is invalid")
    clusters: dict[str, list[float]] = defaultdict(list)
    for example_id, lrow in left_rows.items():
        rrow = right_rows[example_id]
        if lrow["operand_group"] != rrow["operand_group"]:
            raise ValueError(f"operand-group mismatch for {example_id}")
        delta = float(bool(rrow["exact_match"])) - float(bool(lrow["exact_match"]))
        clusters[lrow["operand_group"]].append(delta)
    names = sorted(clusters)
    if not names:
        raise ValueError("no paired evaluation clusters")
    observed = sum(sum(v) for v in clusters.values()) / sum(len(v) for v in clusters.values())
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(reps):
        sampled = [rng.choice(names) for _ in names]
        values = [delta for name in sampled for delta in clusters[name]]
        draws.append(sum(values) / len(values))
    draws.sort()
    lo = draws[int(0.025 * (reps - 1))]
    hi = draws[int(0.975 * (reps - 1))]
    return {
        "paired_accuracy_delta_B1_minus_B0": observed,
        "cluster_count": len(names),
        "example_count": len(left_rows),
        "cluster_bootstrap_replicates": reps,
        "ci95_low": lo,
        "ci95_high": hi,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=Path("research/artifacts/burn-m1b-r2"))
    parser.add_argument("--bootstrap-reps", type=int, default=2000)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    report: dict = {"experiment": "axiom-forge-burn-m1b", "arms": {}, "paired_differences": {}, "limitations": [
        "This is an audit of completed runs, not a checkpoint-selection tool.",
        "The 117-example balanced composition set is post-hoc diagnostic only.",
        "Confidence intervals are clustered by operand_group within each fixed seed; three seeds are not enough to claim broad architecture-level certainty."
    ]}
    loaded: dict[str, dict[int, dict]] = {"B0_answer_only": {}, "B1_intermediate_supervision": {}}
    report["recipe"] = shared_recipe(args.runs, tuple(loaded))
    for arm in loaded:
        arm_rows = {}
        for seed in SEEDS:
            run = read_run(args.runs, arm, seed)
            loaded[arm][seed] = run
            run_summary = {}
            for split in SPLITS:
                if split not in run:
                    continue
                metrics = run[split]
                baseline = max(
                    float(metrics["constant_one_baseline_accuracy"]),
                    float(metrics["training_majority_baseline_accuracy"]),
                )
                run_summary[split] = {
                    "count": metrics["count"],
                    "exact_match": metrics["free_running_exact_match"],
                    "valid_integer_rate": metrics["valid_integer_rate"],
                    "unique_predictions": metrics["unique_predictions"],
                    "top_prediction_share": metrics["top_prediction_share"],
                    "strongest_constant_baseline": baseline,
                    "macro_exact_by_template": metrics.get("macro_exact_by_template"),
                    "macro_exact_by_target": metrics.get("macro_exact_by_target"),
                    "intermediate_node_exact_match": metrics.get("intermediate_node_exact_match"),
                }
                if split == "ood_composition_balanced_diagnostic":
                    run_summary[split]["collapse_flag"] = (
                        metrics["unique_predictions"] <= 1 or metrics["top_prediction_share"] >= 0.50
                    )
            arm_rows[str(seed)] = run_summary
        report["arms"][arm] = arm_rows

    for seed in SEEDS:
        b0 = loaded["B0_answer_only"][seed]
        b1 = loaded["B1_intermediate_supervision"][seed]
        report["paired_differences"][str(seed)] = {}
        for split in SPLITS:
            if split not in b0 or split not in b1:
                continue
            report["paired_differences"][str(seed)][split] = paired_cluster_bootstrap(
                b0[split], b1[split], args.bootstrap_reps, seed + sum(map(ord, split))
            )

    # Predefined acceptance checks are reported, never used to alter checkpoints.
    gate_rows = {}
    for seed in SEEDS:
        metrics = loaded["B1_intermediate_supervision"][seed]
        composition = metrics["ood_composition"]
        strongest_baseline = max(
            float(composition["constant_one_baseline_accuracy"]),
            float(composition["training_majority_baseline_accuracy"]),
        )
        paired = report["paired_differences"][str(seed)]["ood_composition"]
        balanced = metrics.get("ood_composition_balanced_diagnostic")
        gate_rows[str(seed)] = {
            "composition_exact_at_least_60pct": composition["free_running_exact_match"] >= 0.60,
            "composition_at_least_10pp_above_strongest_constant_baseline": (
                composition["free_running_exact_match"] - strongest_baseline >= 0.10
            ),
            "paired_B1_minus_B0_ci95_lower_above_zero": paired["ci95_low"] > 0.0,
            "balanced_diagnostic_not_collapsed": bool(
                balanced is not None
                and balanced["unique_predictions"] > 1
                and balanced["top_prediction_share"] < 0.50
            ),
        }
    report["predefined_gate_checks_B1"] = gate_rows
    report["all_seed_gate_checks_pass"] = all(all(v.values()) for v in gate_rows.values())

    # Simple descriptive arm summaries; never use these values to tune this run.
    report["descriptive_means"] = {}
    for arm in loaded:
        report["descriptive_means"][arm] = {}
        for split in SPLITS:
            values = [float(loaded[arm][seed][split]["free_running_exact_match"])
                      for seed in SEEDS if split in loaded[arm][seed]]
            if values:
                report["descriptive_means"][arm][split] = {
                    "mean_exact_match": statistics.mean(values),
                    "min_exact_match": min(values),
                    "max_exact_match": max(values),
                }

    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
