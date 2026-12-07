#!/usr/bin/env bash
set -euo pipefail
BIN=${1:-./bin/mpi_rsync_local}
MODE=${2:-local}
case "$MODE" in local|mpi) ;; *) echo "Unknown mode $MODE" >&2; exit 2 ;; esac

run_sync() {
    local np=$1
    shift
    if [[ $MODE == mpi ]]; then
        # shellcheck disable=SC2086
        mpirun ${MPIRUN_FLAGS:---oversubscribe} -np "$np" "$BIN" "$@"
    else
        MOCK_MPI_NP="$np" "$BIN" "$@"
    fi
}

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
src=$work/source
dst=$work/destination
log=$work/log

sync_log() {
    if ! run_sync "$@" >"$log" 2>&1; then
        cat "$log" >&2
        return 1
    fi
}

# Read one receiver's summary. Reject absent or conflicting measurements.
metric() {
    python3 - "$log" "$1" <<'PY'
import sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
col_idx = {
    "rank": 0,
    "full": 1,
    "delta": 2,
    "skip": 3,
    "deleted": 4,
    "logical": 5,
    "bytes": 6,
    "saved": 7,
    "elapsed": 8,
    "errors": 9,
}
key = sys.argv[2]
rows = []
for line in text.splitlines():
    parts = line.split()
    if len(parts) == 10 and parts[0].isdigit():
        rows.append(parts)
if not rows:
    sys.exit(f"Expected summary table row for {key} in\n{text}")
print(rows[0][col_idx[key]])
PY
}

check_count() {
    local actual
    actual=$(metric "$1")
    if [[ $actual != "$2" ]]; then
        cat "$log" >&2
        echo "Expected $1=$2, got $actual" >&2
        return 1
    fi
}

# Keep file length constant for middle edits. Every edited byte changes.
middle_edit() {
    python3 - "$1" "$2" <<'PY'
import os
import sys

with open(sys.argv[1], "r+b") as f:
    size = os.fstat(f.fileno()).st_size
    count = size * int(sys.argv[2]) // 100
    pos = (size - count) // 2
    f.seek(pos)
    data = f.read(count)
    f.seek(pos)
    f.write(bytes(x ^ 255 for x in data))
PY
}

random_file() {
    dd if=/dev/urandom of="$1" bs=1048576 count="$2" status=none
}

check_savings() {
    local bytes
    bytes=$(metric bytes)
    if (( bytes * 100 >= $1 * (100 - $2) )); then
        cat "$log" >&2
        echo "Expected more than $2% savings on $1 bytes" >&2
        return 1
    fi
}

echo '1. Single file'
printf 'Topic 7\n' >"$src"
sync_log 2 "$src" "$dst"
cmp "$src" "$dst"
rm "$src" "$dst"

echo '2. Nested directory'
mkdir -p "$src/nested/empty" "$src/tools"
: >"$src/nested/zero"
random_file "$src/nested/blob" 1
printf '#!/bin/sh\nexit 0\n' >"$src/tools/check"
chmod 751 "$src/tools/check"
sync_log 2 "$src" "$dst"
diff -r "$src" "$dst"
[[ $(stat -c %a "$dst/tools/check") == 751 ]]

echo '3. Idempotent re-sync'
sync_log 2 "$src" "$dst"
check_count skip 3
check_count full 0
check_count delta 0
diff -r "$src" "$dst"

echo '4. Middle edit'
blob=$src/nested/blob
random_file "$blob" 2
sync_log 2 "$src" "$dst"
cmp "$blob" "$dst/nested/blob"
middle_edit "$blob" 1
sync_log 2 --checksum "$src" "$dst"
check_count delta 1
check_savings $((2 * 1048576)) 90
diff -r "$src" "$dst"

echo '5. Shifted blocks'
random_file "$blob" 1
sync_log 2 "$src" "$dst"
cmp "$blob" "$dst/nested/blob"
head -c 200 /dev/urandom >"$work/shift"
cat "$blob" >>"$work/shift"
mv "$work/shift" "$blob"
sync_log 2 "$src" "$dst"
check_count delta 1
check_savings $((1048576 + 200)) 85
diff -r "$src" "$dst"

echo '6. Delete extraneous entries'
mkdir -p "$dst/stale/deep/empty"
touch "$dst/extra" "$dst/stale/deep/file"
sync_log 2 --delete "$src" "$dst"
diff -r "$src" "$dst"

echo '7. Three ranks sharing a dry-run destination'
mkdir "$work/dry" "$work/expected"
printf 'receiver data\n' >"$work/dry/keep"
cp -a "$work/dry/." "$work/expected/"
sync_log 3 --dry-run --delete "$src" "$work/dry"
diff -r "$work/expected" "$work/dry"

# Rows of the summary table are ordered by rank (1, 2, ...).
metric_rank() {
    awk -v r="$1" -v c="$2" 'NF == 10 && $1 == r { print $c; exit }' "$log"
}

echo '8. Three ranks, live write, distinct bases (%r destinations)'
mkdir -p "$work/fan_1" "$work/fan_2"
cp -a "$src/." "$work/fan_2/"
middle_edit "$work/fan_2/nested/blob" 5      # rank 2 has a partly matching basis
touch -d '2000-01-01' "$work/fan_2/nested/blob"
rm -rf "$work/fan_1"                          # rank 1 starts empty
sync_log 3 "$src" "$work/fan_%r"
diff -r "$src" "$work/fan_1"
diff -r "$src" "$work/fan_2"
[[ $(metric_rank 1 2) -ge 1 && $(metric_rank 1 3) == 0 ]]   # rank 1: full only
[[ $(metric_rank 2 3) == 1 ]]                               # rank 2: one delta

echo '9. Large prepend (literal run longer than the read buffer)'
random_file "$blob" 1
sync_log 2 "$src" "$dst"
head -c 300000 /dev/urandom >"$work/shift"
cat "$blob" >>"$work/shift"
mv "$work/shift" "$blob"
sync_log 2 "$src" "$dst"
check_count delta 1
diff -r "$src" "$dst"

echo '10. Type conflict: directory in the way of a file'
rm -rf "$dst/tools/check"
mkdir -p "$dst/tools/check/inner"
if run_sync 2 "$src" "$dst" >"$log" 2>&1; then
    echo 'Expected a refusal without --delete' >&2; exit 1
fi
grep -q 'type conflict' "$log"
sync_log 2 --delete "$src" "$dst"
diff -r "$src" "$dst"

echo '11. Symlinks are skipped with a warning'
ln -s nested/zero "$src/link"
sync_log 2 "$src" "$dst"
grep -q 'skipping non-regular file "link"' "$log"
[[ ! -e "$dst/link" && ! -L "$dst/link" ]]
rm "$src/link"
echo 'Integration tests passed'

now_ns() { python3 -c 'import time; print(time.monotonic_ns())'; }

[[ ${SKIP_BENCH:-0} == 1 ]] && exit 0
printf '\nSize | Edit | Full Bytes | Delta Bytes | Saved %% | Full ms | Delta ms\n'
for size in 1 4 8; do
    random_file "$work/base" "$size"
    for edit in 1 5; do
        cp -p "$work/base" "$work/input"
        middle_edit "$work/input" "$edit"
        for mode in full delta; do
            cp -p "$work/base" "$work/output"
            args=(--checksum)
            if [[ $mode == full ]]; then args+=(--full-only); fi
            start=$(now_ns)
            sync_log 2 "${args[@]}" "$work/input" "$work/output"
            stop=$(now_ns)
            cmp "$work/input" "$work/output"
            check_count "$mode" 1
            bytes=$(metric bytes)
            ms=$(( (stop - start) / 1000000 ))
            if [[ $mode == full ]]; then
                full=$bytes
                full_ms=$ms
            fi
        done
        awk -v s="$size" -v e="$edit" -v f="$full" -v d="$bytes" \
            -v ft="$full_ms" -v dt="$ms" 'BEGIN {
                if (f <= 0 || d <= 0) exit 1
                printf "%d MiB | %d%% | %d | %d | %.2f | %d | %d\n",
                       s, e, f, d, 100 * (f-d)/f, ft, dt
            }'
    done
done
