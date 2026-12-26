from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .pipeline.generate import generate_dataset
from .pipeline.io import read_jsonl
from .pipeline.validate import validate_dataset


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="axiom-forge", description="Coverage-driven synthetic knowledge and training-data generator")
    p.add_argument("--version", action="version", version=f"Axiom Forge {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate", help="generate a deterministic dataset")
    g.add_argument("--domain", default="numbers", choices=["numbers"])
    g.add_argument("--out", required=True, help="output directory")
    g.add_argument("--max-number", type=int, default=60)
    g.add_argument("--pair-limit", type=int, default=15)
    g.add_argument("--seed", type=int, default=20261225)
    g.add_argument("--surface-variants", type=int, choices=[1, 2, 3], default=1)
    g.add_argument("--no-ood", action="store_true", help="omit held-out magnitude and composition challenges")
    v = sub.add_parser("validate", help="validate math labels, split integrity and file hashes")
    v.add_argument("dataset", help="generated dataset directory")
    c = sub.add_parser("coverage", help="print dataset coverage report")
    c.add_argument("dataset", help="generated dataset directory")
    s = sub.add_parser("sample", help="print a few examples from a split")
    s.add_argument("dataset", help="generated dataset directory")
    s.add_argument("--split", default="train")
    s.add_argument("--count", type=int, default=5)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "generate":
        manifest = generate_dataset(args.out, domain=args.domain, max_number=args.max_number,
                                    pair_limit=args.pair_limit, seed=args.seed,
                                    surface_variants=args.surface_variants, include_ood=not args.no_ood)
        print(json.dumps(manifest, indent=2, ensure_ascii=False))
        return 0
    if args.command == "validate":
        report = validate_dataset(args.dataset)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 2
    if args.command == "coverage":
        report = json.loads((Path(args.dataset) / "coverage.json").read_text(encoding="utf-8"))
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "sample":
        rows = [e for e in read_jsonl(Path(args.dataset) / "examples.jsonl") if e.get("split") == args.split]
        for e in rows[:max(0, args.count)]:
            print(json.dumps({k: e[k] for k in ("example_id", "task_family", "input", "target", "explanation")}, ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
