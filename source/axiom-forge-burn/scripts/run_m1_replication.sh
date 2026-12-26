#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
DATA="research/data/number-theory-m1"
python scripts/validate_number_theory_research.py "$DATA"
for SEED in 20261225 20261226 20261227; do
  python scripts/train_number_theory_m1.py \
    --dataset "$DATA" \
    --out "research/artifacts/m1-replicates/seed-$SEED" \
    --seed "$SEED" --epochs 4 --patience 2 --batch-size 256 \
    --d-model 48 --layers 2 --threads 2 --eval-limit 256 \
    --bag-epochs 20 --bag-patience 5 --bag-batch-size 128
done
python scripts/analyze_number_theory_m1.py \
  research/artifacts/m1-replicates/seed-20261225 \
  research/artifacts/m1-replicates/seed-20261226 \
  research/artifacts/m1-replicates/seed-20261227 \
  --split ood_composition \
  --out research/artifacts/m1-replication-analysis.json
python scripts/audit_number_theory_m1.py --dataset "$DATA" \
  research/artifacts/m1-replicates/seed-20261225 \
  research/artifacts/m1-replicates/seed-20261226 \
  research/artifacts/m1-replicates/seed-20261227 \
  --out research/artifacts/m1-shortcut-audit.json
