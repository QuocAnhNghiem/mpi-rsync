# Topic 7 — File Synchronization Software over MPI (`mpi-rsync`)

**USTH ICT · Distributed Systems Midterm Project · Lecturer: Trần Giang Sơn**  
One-way file and directory synchronizer in C99 over MPI, inspired by [`rsync`](https://rsync.samba.org/).

### Team Members (6)
- **Nghiêm Trọng Quốc Anh** (`23BA14004`) — Leader
- **Nguyễn Trung Hiếu** (`22BA13138`)
- **Dương Đình Phong** (`23BA14228`)
- **Đặng Gia Phúc** (`23BA14231`)
- **Nguyễn Minh Quang** (`23BA14243`)
- **Nguyễn Tiến Đạt** (`22BA13066`)

---

## Project Layout

| Folder / File | Purpose |
|---|---|
| `output/` | **Final deliverables:** [`report.pdf`](output/report.pdf) (11 pages) and [`slides.pdf`](output/slides.pdf) (14 pages) |
| `docs/` | **Reading & defense guides:** [`project_guide.md`](docs/project_guide.md) (kiến thức nền & báo cáo đọc hiểu chi tiết) and [`qa_guide.md`](docs/qa_guide.md) (17 câu hỏi bảo vệ VI/EN) |
| `source/` | **Modular C source code, tests & Docker:** |
| `source/app/` | CLI, MPI lifecycle, protocol contract, 4-phase sync (`main.c`, `protocol.h`, `sync.c/.h`) |
| `source/algo/` | Rolling checksum, self-contained SHA-256, streaming delta (`hash.c/.h`, `delta.c/.h`) |
| `source/net/` | Chunked MPI send/recv/bcast + byte counters (`mpi_io.c/.h`) |
| `source/fs/` | Manifest scan, safe `mkstemp()` staging, atomic `rename()`, `--delete` (`files.c/.h`) |
| `source/tests/` | Unit tests (`unit.c`), 11 integration tests (`integration.sh`), benchmark (`bench.sh`), `mock_mpi/` |
| `source/docker/` | Two-container Open MPI + SSH demo (`Dockerfile`, `docker-compose.yml`, `hostfile`) |
| `latex/` | LaTeX sources (`latex/report/`, `latex/slides/`) that compile directly into `output/` |

> **New to this project?** Start by reading [`docs/project_guide.md`](docs/project_guide.md) — it explains all Distributed Systems concepts, MPI basics, rsync delta algorithm, and code structure before you dive into C.

---

## Quick Start

```bash
cd source

# Build with Open MPI (mpicc, -std=c99 -Wall -Wextra -Werror)
make

# Run unit tests + 11 end-to-end Open MPI scenarios
make test-mpi

# (No MPI installed?) Run unit + 11 scenarios using the local fork-and-pipe mock
make test-local

# Sync a file or directory across 2 MPI ranks
mpirun --oversubscribe -np 2 ./bin/mpi_rsync -v /path/to/src /path/to/dst

# Fan-out to multiple receivers on one host (%r expands to receiver rank)
mpirun --oversubscribe -np 3 ./bin/mpi_rsync -v /path/to/src /tmp/dst_%r

# Benchmark full-only vs delta transfer (median of 5 runs)
make bench
```

### Rebuild Report & Slides PDF
```bash
make -C latex/report   # outputs -> output/report.pdf
make -C latex/slides   # outputs -> output/slides.pdf
```

### Two-Node Cluster / Docker
```bash
# Two real hosts with shared executable path and SSH
cd source
mpirun -np 2 --hostfile docker/hostfile ./bin/mpi_rsync /data/src /data/dst

# Two-container Docker demo (requires internet access to pull debian:bookworm-slim)
docker compose -f source/docker/docker-compose.yml up --build --abort-on-container-exit
```
*(Note: Docker Compose was configuration-checked, not executed in this offline-DNS environment; all 11 integration tests and benchmarks were verified with real Open MPI 5.0.11 on one host.)*

---

## Measured Results (Open MPI 5.0.11, 2 ranks on 1 host, B = 4096 B, median of 5)

| File Size | Middle Edit | Full-only (B) | Delta (B) | Bytes Saved | Full (ms) | Delta (ms) |
|---|---:|---:|---:|---:|---:|---:|
| 1 MiB | 1% | 1,049,184 | 30,292 | **97.11%** | 14.4 | 22.1 |
| 4 MiB | 1% | 4,194,912 | 102,932 | **97.55%** | 37.8 | 72.4 |
| 8 MiB | 1% | 8,389,216 | 197,068 | **97.65%** | 72.6 | 141.0 |
| 8 MiB | 5% | 8,389,216 | 532,324 | **93.65%** | 72.7 | 147.0 |
| 32 MiB | 1% | 33,555,040 | 761,868 | **97.73%** | 281.6 | 569.2 |
| 32 MiB | 5% | 33,555,040 | 2,102,892 | **93.73%** | 281.3 | 607.2 |

On a single host, shared memory moves data at GB/s, so delta's extra hashing makes it ~2× slower in wall time while proving 93–98% payload reduction. Over a real 100 Mbit/s network, sending 0.76 MB (~0.06 s) vs 33.6 MB (~2.7 s) makes delta substantially faster (estimate; not measured on two physical hosts).
