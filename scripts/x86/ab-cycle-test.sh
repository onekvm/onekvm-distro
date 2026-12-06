#!/bin/sh

set -eu

rounds=${1:-20}
case "$rounds" in *[!0-9]*|'') echo "usage: $0 [positive-rounds]" >&2; exit 2 ;; esac
[ "$rounds" -gt 0 ] || { echo "rounds must be positive" >&2; exit 2; }

RESULTS_ROOT=${ONEKVM_TEST_RESULTS_DIR:-/work/test-results}
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
results_dir="$RESULTS_ROOT/oe-x86-ab-cycles-$timestamp"
mkdir -p "$results_dir/rounds"
summary="$results_dir/summary.txt"

round=1
while [ "$round" -le "$rounds" ]; do
    echo "[$round/$rounds] signed A->B update and automatic rollback"
    output=$(ONEKVM_TEST_RESULTS_DIR="$results_dir/rounds" \
        /repo/scripts/x86/ab-test.sh)
    printf '%s\n' "$output"
    evidence=$(printf '%s\n' "$output" | sed -n 's/^results=//p')
    [ -n "$evidence" ] && [ -d "$evidence" ]
    printf 'round=%s result=PASS evidence=%s\n' "$round" "$evidence" >>"$summary"
    round=$((round + 1))
done

[ "$(wc -l <"$summary")" -eq "$rounds" ]
printf 'rounds=%s\nresult=PASS\n' "$rounds" >>"$summary"
echo "PASS: $rounds independent signed A/B update and rollback cycles"
echo "results=$results_dir"
