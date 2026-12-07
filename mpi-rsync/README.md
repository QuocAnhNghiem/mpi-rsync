# Topic 7 · mpi-rsync in C

One-way file/directory synchronization between MPI ranks, inspired by [rsync](https://rsync.samba.org/).

Rank 0 scans the source and broadcasts a sorted manifest. Each receiver compares it with its own destination and decides, per file, **SKIP**, **FULL** or **DELTA**. For a delta, the receiver sends block signatures (rolling checksum + SHA-256). The sender slides a rolling checksum across the source, confirms candidates with SHA-256, and streams block references and literal bytes. The receiver rebuilds the file into a temporary file, checks its SHA-256, and only then publishes it with `rename()`.

## Layout

| Path | Content |
|---|---|
| `include/protocol.h` | Tags, wire structs, constants (shared contract) |
| `src/main.c` | CLI, MPI init/finalize, rank dispatch |
| `src/sync_engine.c` | Sender / receiver protocol (4 phases) |
| `src/delta.c` | Signatures, streaming delta encoder, reconstruction |
| `src/checksum.c` | Rolling checksum, self-contained SHA-256 |
| `src/fs_utils.c` | Manifest scan, temp files, atomic commit, `--delete` |
| `src/mpi_transport.c` | Chunked send/recv/bcast with byte counters |
| `tests/test_unit.c` | Unit tests: SHA-256, rolling checksum, 7 delta round trips, weak collision, manifest (no MPI needed) |
| `tests/run_integration.sh` | 11 end-to-end scenarios |
| `tests/bench.sh` | Full-only vs delta benchmark (median of N runs) |
| `tests/mock_mpi/` | Test-only fork-and-pipe MPI stand-in for machines without MPI. Never linked into `bin/mpi_rsync`. |

## Build and test

Requires GCC, Make, Bash, Python 3 and an MPI implementation (`mpicc`, `mpirun`). Tested with **Open MPI 5.0.11** on Linux.

    make               # builds bin/mpi_rsync with mpicc
    make test-mpi      # unit tests + 11 scenarios through mpirun
    ./tests/bench.sh ./bin/mpi_rsync mpi 5

Without MPI installed, `make test-local` runs the same scenarios against the mock harness.

> No root access? Open MPI can be installed in user space:
> `micromamba create -n dsys -c conda-forge openmpi make c-compiler` and then put that env's `bin/` in `PATH`.

## Usage

    mpirun -np 2 ./bin/mpi_rsync [options] <src_path> <dst_path>

| Option | Meaning |
|---|---|
| `-b, --block-size N` | Delta block size, 256–65536 (default 4096) |
| `--delete` | Remove destination entries absent from the source; also allows replacing a directory with a file (and vice versa) |
| `--checksum` | Compare SHA-256 instead of size + mtime |
| `--full-only` | Disable delta (baseline for benchmarks) |
| `--dry-run` | Report decisions, change nothing |
| `-v, --verbose` | Print each decision |

`%r` in `<dst_path>` is replaced by the receiver rank, so several receivers on one host get separate directories:

    mpirun -np 3 ./bin/mpi_rsync ./source /tmp/replica_%r     # -> /tmp/replica_1, /tmp/replica_2

On a real cluster, list the hosts in `hostfile` (source host first) and use `mpirun --hostfile hostfile -np 2 ...`. The binary must exist at the same path on every host. `docker-compose.yml` describes a two-container cluster (sender + receiver over SSH). It needs network access to pull `debian:bookworm-slim` and was not run on the development machine.

## Output

The sender prints one row per receiver:

    Rank  Full  Delta  Skip  Deleted  Logical bytes  MPI transferred bytes  Bandwidth saved (%)  Elapsed (ms)  Verify errors

*MPI transferred bytes* = payload sent + received by that receiver (each message counted once). *Bandwidth saved* is relative to the logical file bytes. It shows `-` when metadata exceeds the file data, for example for tiny files.

## Measured results (Open MPI 5.0.11, 2 ranks, one laptop, B = 4096, median of 5)

| File | Edit | Full-only (B) | Delta (B) | Saved | Full ms | Delta ms |
|---|---|---|---|---|---|---|
| 1 MiB | 1% | 1,049,184 | 30,292 | 97.11% | 14.4 | 22.1 |
| 8 MiB | 5% | 8,389,216 | 532,324 | 93.65% | 72.7 | 147.0 |
| 32 MiB | 1% | 33,555,040 | 761,868 | 97.73% | 281.6 | 569.2 |

On one host the shared-memory transport is so fast that delta's extra hashing makes it slower. The byte savings matter on a real network, but this was not measured on two machines.

## Known limitations

- Receivers are served one after another (time grows with N).
- Structs travel as raw bytes, so all nodes need the same byte order and layout.
- Any error aborts the whole MPI job. Re-running is safe because committed files are skipped.
- mtime has 1 s resolution. Owners, ACLs, hard links and symlinks are not preserved (symlinks are skipped with a warning).
