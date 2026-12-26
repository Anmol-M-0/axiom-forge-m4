from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

from .. import GENERATOR_VERSION, __version__
from ..domains.numbers import generate_numbers
from .coverage import build_coverage
from .io import sha256_file, write_jsonl


def generate_dataset(output_dir: str | Path, *, domain: str = "numbers", max_number: int = 60,
                     pair_limit: int = 15, seed: int = 20261225, surface_variants: int = 1,
                     include_ood: bool = True) -> dict:
    if domain != "numbers":
        raise ValueError("v0.1.0 currently supports only --domain numbers")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    knowledge, examples = generate_numbers(max_number=max_number, pair_limit=pair_limit,
                                           seed=seed, surface_variants=surface_variants,
                                           include_ood=include_ood)
    coverage = build_coverage(examples, knowledge)
    write_jsonl(out / "knowledge.jsonl", knowledge)
    write_jsonl(out / "examples.jsonl", examples)
    def to_sft(e: dict) -> dict:
        return {"messages": e["messages"], "metadata": {k: e[k] for k in (
            "example_id", "scenario_id", "split_group_id", "split", "task_family", "scenario_type",
            "concept_ids", "template_id", "difficulty", "language", "generator_version")}}
    split_names = sorted({e["split"] for e in examples})
    sft_by_split = {split: [to_sft(e) for e in examples if e["split"] == split] for split in split_names}
    sft = sft_by_split.get("train", [])
    write_jsonl(out / "sft.jsonl", sft)  # Safe default: training split only.
    for split in split_names:
        split_examples = [e for e in examples if e["split"] == split]
        write_jsonl(out / "splits" / f"{split}.jsonl", split_examples)
        write_jsonl(out / "splits" / f"{split}.sft.jsonl", sft_by_split[split])
    (out / "coverage.json").write_text(json.dumps(coverage, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    files = ["knowledge.jsonl", "examples.jsonl", "sft.jsonl", "coverage.json"] + [
        name for split in split_names for name in (f"splits/{split}.jsonl", f"splits/{split}.sft.jsonl")]
    manifest = {
        "project": "Axiom Forge",
        "dataset_name": "numbers-elementary-number-theory",
        "dataset_version": "0.1.0",
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "domain": domain,
        "parameters": {"max_number": max_number, "pair_limit": pair_limit,
                       "surface_variants": surface_variants, "include_ood": include_ood},
        "record_counts": {"knowledge": len(knowledge), "examples": len(examples), "sft_train": len(sft),
                          "sft_by_split": {k: len(v) for k, v in sft_by_split.items()}},
        "split_counts": coverage["example_counts_by_split"],
        "task_family_counts": coverage["example_counts_by_task_family"],
        "label_source": "versioned deterministic Python mathematical oracles and curated domain definitions",
        "external_model_used": False,
        "files": {name: {"sha256": sha256_file(out / name), "bytes": (out / name).stat().st_size} for name in files},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest
