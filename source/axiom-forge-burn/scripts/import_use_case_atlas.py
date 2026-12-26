#!/usr/bin/env python3
"""Import the bundled prior AI Use-Case Atlas as future-domain coverage seeds.

The imported rows are references only; this script does not turn them into
training questions or invent ground-truth answers.
"""
from __future__ import annotations
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reference" / "ai_use_case_atlas" / "use_cases.csv"
OUT = ROOT / "catalog" / "use_case_seeds.jsonl"


def main() -> int:
    rows = []
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append({"record_type": "use_case_seed", "source": "AI_Use_Case_Atlas_Seed_2026-12-23",
                         "training_eligible": False, **row})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"rows": len(rows), "output": str(OUT.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
