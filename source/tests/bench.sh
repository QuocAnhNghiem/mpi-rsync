#!/usr/bin/env bash
# Benchmark: full-only vs delta transfer, repeated runs, median reported.
# Usage: tests/bench.sh [binary] [local|mpi] [repeats]
set -euo pipefail
BIN=${1:-./bin/mpi_rsync}
MODE=${2:-mpi}
REPS=${3:-5}

run_sync() {
    if [[ $MODE == mpi ]]; then
        # shellcheck disable=SC2086
        mpirun ${MPIRUN_FLAGS:---oversubscribe} -np 2 "$BIN" "$@"
    else
        MOCK_MPI_NP=2 "$BIN" "$@"
    fi
}

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

# Column 7 of the receiver row = MPI payload bytes; column 9 = elapsed ms
# measured inside the program with MPI_Wtime (excludes mpirun start-up).
row() { awk 'NF == 10 && $1 == 1 { print $7, $9; exit }' "$work/log"; }

middle_edit() {
    python3 - "$1" "$2" <<'PY'
import os, sys
with open(sys.argv[1], "r+b") as f:
    size = os.fstat(f.fileno()).st_size
    count = size * int(sys.argv[2]) // 100
    pos = (size - count) // 2
    f.seek(pos); data = f.read(count)
    f.seek(pos); f.write(bytes(x ^ 255 for x in data))
PY
}

median() { sort -n | awk '{ a[NR] = $1 } END { print (NR % 2) ? a[(NR+1)/2] : (a[NR/2] + a[NR/2+1]) / 2 }'; }

printf 'Size | Edit | Full bytes | Delta bytes | Saved %% | Full ms (median) | Delta ms (median)\n'
for size in 1 4 8 32; do
    dd if=/dev/urandom of="$work/base" bs=1048576 count="$size" status=none
    for edit in 1 5; do
        cp -p "$work/base" "$work/input"
        middle_edit "$work/input" "$edit"
        : >"$work/t_full"; : >"$work/t_delta"
        for ((i = 0; i < REPS; i++)); do
            for mode in full delta; do
                cp -p "$work/base" "$work/output"
                args=(--checksum)
                [[ $mode == full ]] && args+=(--full-only)
                run_sync "${args[@]}" "$work/input" "$work/output" >"$work/log" 2>&1
                cmp -s "$work/input" "$work/output"
                read -r bytes ms < <(row)
                echo "$ms" >>"$work/t_$mode"
                [[ $mode == full ]] && fb=$bytes || db=$bytes
            done
        done
        awk -v s="$size" -v e="$edit" -v f="$fb" -v d="$db" \
            -v ft="$(median <"$work/t_full")" -v dt="$(median <"$work/t_delta")" \
            'BEGIN { printf "%d MiB | %d%% | %d | %d | %.2f | %.1f | %.1f\n", s, e, f, d, 100*(f-d)/f, ft, dt }'
    done
done
