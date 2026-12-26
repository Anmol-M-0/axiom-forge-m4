#!/usr/bin/env python3
"""Generate canonical number-theory expression tasks for Axiom Forge M1.

The main corpus uses a small formal language to isolate mathematical and
compositional learning from natural-language parsing. Held-out composition
families and magnitude regimes are never included in training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.number_theory_oracle import evaluate  # noqa: E402

VERSION = "axiom-number-theory-m1-v0.2.0"
MAX_TARGET = 65535


def render(node: Any) -> str:
    if isinstance(node, int):
        return str(node)
    return f"{node[0]}(" + ",".join(render(x) for x in node[1:]) + ")"


def stable_split(group: str) -> str:
    n = int.from_bytes(hashlib.sha256(group.encode()).digest()[:4], "big") % 100
    return "train" if n < 80 else ("validation" if n < 90 else "test")


def row_for(node: Any, split: str, group: str, regime: str, seed: int) -> dict | None:
    try:
        answer = evaluate(node)
    except (ValueError, TypeError, ZeroDivisionError):
        return None
    if answer < 0 or answer > MAX_TARGET:
        return None
    expr = render(node)
    ex_id = hashlib.sha256((VERSION + "|" + split + "|" + expr).encode()).hexdigest()[:20]
    # Depth counts operator nodes along the longest path.
    def depth(x: Any) -> int:
        return 0 if isinstance(x, int) else 1 + max((depth(v) for v in x[1:]), default=0)
    return {
        "example_id": "NT-" + ex_id,
        "domain_id": "number_theory",
        "split": split,
        "regime": regime,
        "expression": expr,
        "program_ast": node,
        "target": str(answer),
        "target_integer": answer,
        "root_operator": node[0],
        "expression_depth": depth(node),
        "operand_group": group,
        "source_kind": "programmatic_exact_oracle",
        "generator_version": VERSION,
        "seed": seed,
    }


def unique_pairs(rng: random.Random, low: int, high: int, count: int) -> list[tuple[int, int]]:
    seen: set[tuple[int, int]] = set()
    while len(seen) < count:
        a, b = rng.randint(low, high), rng.randint(low, high)
        if a == b:
            continue
        seen.add(tuple(sorted((a, b))))
    return sorted(seen)


def unique_triples(rng: random.Random, low: int, high: int, count: int) -> list[tuple[int, int, int]]:
    seen: set[tuple[int, int, int]] = set()
    while len(seen) < count:
        vals = tuple(sorted(rng.sample(range(low, high + 1), 3)))
        seen.add(vals)
    return sorted(seen)


def generate(out: Path, seed: int, pair_groups: int, triple_groups: int,
             unary_max: int, magnitude_groups: int) -> dict:
    rng = random.Random(seed)
    rows: list[dict] = []
    seen_expr: set[tuple[str, str]] = set()

    # The primitive families are shared across train/validation/test.
    for n in range(2, unary_max + 1):
        group = f"unary:{n}"
        split = stable_split(group)
        for op in ("ISPRIME", "TAU", "PHI", "SIGMA", "OMEGA", "BIGOMEGA"):
            row = row_for([op, n], split, group, "standard", seed)
            if row and (split, row["expression"]) not in seen_expr:
                rows.append(row); seen_expr.add((split, row["expression"]))

    pair_ops = [
        lambda a,b: ["GCD",a,b], lambda a,b: ["LCM",a,b],
        lambda a,b: ["COPRIME",a,b], lambda a,b: ["DIVIDES",a,b],
        lambda a,b: ["DIVIDES",b,a],
        lambda a,b: ["TAU",["GCD",a,b]],
        lambda a,b: ["TAU",["LCM",a,b]],
        lambda a,b: ["PHI",["LCM",a,b]],
        lambda a,b: ["SIGMA",["GCD",a,b]],
    ]
    low_pairs = unique_pairs(rng, 2, 60, pair_groups)
    for a, b in low_pairs:
        group = f"pair:{a}:{b}"
        split = stable_split(group)
        for make in pair_ops:
            node = make(a,b)
            row = row_for(node, split, group, "standard", seed)
            if row and (split, row["expression"]) not in seen_expr:
                rows.append(row); seen_expr.add((split, row["expression"]))

    triple_ops = [
        lambda a,b,c: ["GCD",["GCD",a,b],c],
        lambda a,b,c: ["LCM",["GCD",a,b],c],
        lambda a,b,c: ["GCD",["LCM",a,b],c],
        lambda a,b,c: ["TAU",["GCD",["GCD",a,b],c]],
    ]
    for a, b, c in unique_triples(rng, 2, 45, triple_groups):
        group = f"triple:{a}:{b}:{c}"
        split = stable_split(group)
        for make in triple_ops:
            node = make(a,b,c)
            row = row_for(node, split, group, "standard", seed)
            if row and (split, row["expression"]) not in seen_expr:
                rows.append(row); seen_expr.add((split, row["expression"]))

    # Composition holdout: these root/operator combinations are never trained.
    # Operands intentionally remain in the familiar range to isolate composition.
    heldout_pair_compositions = [
        lambda a,b: ["PHI",["GCD",a,b]],
        lambda a,b: ["OMEGA",["GCD",a,b]],
    ]
    heldout_unary_compositions = [lambda n: ["TAU",["PHI",n]]]
    comp_pairs = unique_pairs(rng, 2, 60, max(250, pair_groups // 2))
    for a, b in comp_pairs:
        group = f"ood_comp:{a}:{b}"
        for make in heldout_pair_compositions:
            node = make(a,b)
            row = row_for(node, "ood_composition", group, "heldout_operator_composition", seed)
            if row:
                rows.append(row)
    for n in range(2, 61):
        row = row_for(["TAU",["PHI",n]], "ood_composition", f"ood_comp_unary:{n}",
                      "heldout_operator_composition", seed)
        if row:
            rows.append(row)

    # Magnitude extrapolation: familiar operators/templates, new operand range.
    hi_pairs = unique_pairs(rng, 61, 100, magnitude_groups)
    for a, b in hi_pairs:
        group = f"ood_magnitude_pair:{a}:{b}"
        for make in pair_ops:
            node = make(a,b)
            row = row_for(node, "ood_magnitude", group, "heldout_magnitude", seed)
            if row:
                rows.append(row)

    # Combined challenge: unseen composition templates and unseen magnitudes.
    combined_pairs = unique_pairs(rng, 101, 150, max(200, magnitude_groups // 2))
    for a, b in combined_pairs:
        group = f"ood_combined:{a}:{b}"
        for make in heldout_pair_compositions:
            row = row_for(make(a,b), "ood_combined", group, "heldout_composition_and_magnitude", seed)
            if row:
                rows.append(row)

    # Sort deterministically independent of filesystem order.
    rows.sort(key=lambda r: (r["split"], r["expression"], r["example_id"]))
    out.mkdir(parents=True, exist_ok=True)
    split_counts = Counter(r["split"] for r in rows)
    with (out / "examples.jsonl").open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
    for split in sorted(split_counts):
        with (out / f"{split}.jsonl").open("w", encoding="utf-8") as f:
            for row in rows:
                if row["split"] == split:
                    f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
    coverage = {
        "split_counts": dict(split_counts),
        "root_operator_counts": {k: dict(Counter(r["root_operator"] for r in rows if r["split"] == k)) for k in sorted(split_counts)},
        "expression_depth_counts": dict(Counter(str(r["expression_depth"]) for r in rows)),
        "regime_counts": dict(Counter(r["regime"] for r in rows)),
    }
    (out / "coverage.json").write_text(json.dumps(coverage, indent=2, sort_keys=True), encoding="utf-8")
    hashes = {}
    for path in sorted(out.glob("*.jsonl")):
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "dataset": "axiom-forge-number-theory-m1",
        "version": VERSION,
        "seed": seed,
        "parameters": {"pair_groups": pair_groups, "triple_groups": triple_groups,
                       "unary_max": unary_max, "magnitude_groups": magnitude_groups,
                       "max_target": MAX_TARGET},
        "rows": len(rows), "split_counts": dict(split_counts),
        "operators": sorted({r["root_operator"] for r in rows}),
        "hashes": hashes,
        "critical_note": "Formal-expression experiment; not a natural-language competence benchmark.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return manifest


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="research/data/number-theory-m1")
    p.add_argument("--seed", type=int, default=20261225)
    p.add_argument("--pair-groups", type=int, default=1200)
    p.add_argument("--triple-groups", type=int, default=650)
    p.add_argument("--unary-max", type=int, default=60)
    p.add_argument("--magnitude-groups", type=int, default=400)
    args = p.parse_args()
    manifest = generate(Path(args.out), args.seed, args.pair_groups, args.triple_groups,
                        args.unary_max, args.magnitude_groups)
    print(json.dumps(manifest, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
