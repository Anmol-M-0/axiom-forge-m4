#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DATASET="${1:-$ROOT/research/data/number-theory-m1}"
OUT_ROOT="${2:-$ROOT/research/artifacts/burn-m1b-r2}"
CARGO="${CARGO:-cargo}"

if ! command -v "$CARGO" >/dev/null 2>&1; then
  echo "error: cargo not found; install Rust stable (1.95+) before running Burn training" >&2
  exit 127
fi

"$CARGO" test --manifest-path "$ROOT/Cargo.toml"
"$CARGO" run --release --manifest-path "$ROOT/Cargo.toml" -- validate "$DATASET"

for seed in 20261228 20261229 20261230; do
  for arm in B0_answer_only B1_intermediate_supervision; do
    if [[ "$arm" == "B0_answer_only" ]]; then trace_weight="0.0"; else trace_weight="0.25"; fi
    out="$OUT_ROOT/$arm/seed-$seed"
    mkdir -p "$out"
    "$CARGO" run --release --manifest-path "$ROOT/Cargo.toml" -- train \
      "$DATASET" "$out" "$seed" 30 64 "$trace_weight" --recipe 2
  done
done

printf 'M1b replication runs completed. Review each run_manifest.json and evaluation.json under %s\n' "$OUT_ROOT"
