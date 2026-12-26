#!/bin/sh
# The Rust engine against lang34.py on random requests, about one in ten damaged as text: every result must be the same bytes.
# usage: compare.sh PATH/foundry-exec HOW-MANY [FIRST-SEED]      four processes at once
cd "$(dirname "$0")" && export PYTHONDONTWRITEBYTECODE=1
exe=$1; each=$(($2 / 4)); first=${3:-0}; dir=$(mktemp -d); trap 'rm -r "$dir"' EXIT
for i in 0 1 2 3; do (
    python3 random34.py lang34.py --requests $each $((first + i * each)) > "$dir/q$i"
    python3 lang34.py --lines < "$dir/q$i" > "$dir/p$i"
    "$exe" lines < "$dir/q$i" > "$dir/r$i" || echo "the engine failed on part $i"
    cmp "$dir/p$i" "$dir/r$i" && test "$(wc -l < "$dir/r$i")" -eq "$each" && echo same >> "$dir/ok"
) & done; wait
echo "requests $((each * 4)), parts the same: $(wc -l < "$dir/ok") of 4"
sed 's/.*"outcome":"\([A-Za-z]*\)".*/\1/' "$dir"/r? | sort | uniq -c | sort -rn
test "$(wc -l < "$dir/ok")" -eq 4
