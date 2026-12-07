# Tài liệu Đọc hiểu & Kiến thức nền — Project `mpi-rsync` (Topic 7)

> **Dành cho thành viên nhóm & người mới đọc project:** Hãy đọc hết tài liệu này trước khi mở mã nguồn C. Bạn sẽ hiểu rõ bài toán, các kiến thức Distributed Systems & C cần biết, bản đồ từng thư mục/file, luồng chạy 4 pha của giao thức và kết quả thực nghiệm.

**Môn học:** Distributed Systems (Midterm Project — Topic 7: *File Synchronization Software over MPI*)  
**Trường:** Đại học Khoa học và Công nghệ Hà Nội (USTH) — Khoa ICT  
**Giảng viên:** Trần Giang Sơn  
**Tham khảo thiết kế:** [rsync (Samba)](https://rsync.samba.org/)

### Danh sách 6 thành viên nhóm
| # | Họ và tên | MSSV | Vai trò & Module phụ trách |
|---|---|---|---|
| 1 | **Nghiêm Trọng Quốc Anh** (Nhóm trưởng) | `23BA14004` | Bài toán, lý do chọn MPI, `source/app/main.c`, `protocol.h` |
| 2 | **Nguyễn Trung Hiếu** | `22BA13138` | Kiến trúc hệ thống, giao thức MPI 4 pha, `source/net/mpi_io.c` |
| 3 | **Dương Đình Phong** | `23BA14228` | Cơ chế SKIP/FULL/DELTA, rolling checksum & SHA-256, `source/algo/hash.c` |
| 4 | **Đặng Gia Phúc** | `23BA14231` | Cửa sổ trượt (sliding window), tái tạo file, `source/algo/delta.c` |
| 5 | **Nguyễn Minh Quang** | `23BA14243` | Quét thư mục, file tạm `mkstemp()`, atomic commit, `source/fs/files.c` |
| 6 | **Nguyễn Tiến Đạt** | `22BA13066` | 11 bài test tự động, benchmark, Docker, `source/tests/` |

*(Lưu ý: Khi thuyết trình thầy gọi **ngẫu nhiên 1 thành viên** trả lời câu hỏi, nên cả 6 bạn đều cần nắm luồng tổng thể trong tài liệu này và luyện thêm [qa_guide.md](./qa_guide.md).)*

---

## 1. Tổng quan bài toán: Project này giải quyết vấn đề gì?

Giả sử **Máy A (Sender)** có một thư mục chứa nhiều file lớn (ví dụ file 32 MiB), và **Máy B (Receiver)** đã có một bản cũ của thư mục đó. Hôm nay bạn chỉ sửa 1% nội dung file hoặc chèn thêm vài trăm byte vào đầu file.

- **Cách ngây thơ (Full Copy):** Gửi lại toàn bộ 32 MiB qua mạng. Rất lãng phí băng thông.
- **Cách của `mpi-rsync` (Delta Transfer):** Máy B băm file cũ của mình thành từng khối (block 4 KiB) rồi gửi "dấu vân tay" (chữ ký) ngắn gọn lên cho Máy A. Máy A đối chiếu với file mới, rồi **chỉ gửi những byte mới** kèm số thứ tự các block cũ có thể tái sử dụng.

**Mục tiêu cụ thể của dự án:**
1. Đồng bộ **1 file đơn** hoặc **cả cây thư mục lồng nhau** từ 1 node gửi (Rank 0) sang 1 hoặc nhiều node nhận (Rank 1..N-1).
2. Giao tiếp hoàn toàn bằng **MPI (Message Passing Interface)** viết bằng **ngôn ngữ C (C99)**.
3. Tiết kiệm băng thông bằng thuật toán **delta kiểu rsync** (chịu được cả trường hợp chèn byte vào đầu file làm lệch vị trí mọi byte phía sau).
4. Đảm bảo **an toàn dữ liệu**: kiểm tra SHA-256 toàn file và ghi đè nguyên tử (`atomic rename`), không bao giờ để lại file hỏng ở đích.

---

## 2. Kiến thức nền bắt buộc cần biết trước khi đọc code

Nếu bạn chưa quen với MPI, thuật toán rsync hay lập trình hệ thống trên Linux/C, hãy đọc kỹ 5 mục ngắn dưới đây.

### 2.1. MPI (Message Passing Interface) là gì?
Trong môn Hệ thống phân tán, có 3 cách phổ biến để các máy nói chuyện với nhau:
- **TCP Socket:** Truyền dòng byte thô; lập trình viên phải tự thiết kế khung gói tin, mở/đóng nhiều kết nối.
- **RPC:** Gọi hàm từ xa; gọn cho yêu cầu nhỏ, nhưng truyền stream file lớn phụ thuộc framework.
- **MPI:** Chuẩn truyền thông điệp cho cụm máy (cluster). Khi chạy lệnh `mpirun -np 2 ./bin/mpi_rsync src dst`, MPI tự khởi tạo 2 tiến trình (có thể trên 2 máy khác nhau):
  - Mỗi tiến trình có một số thứ tự gọi là **Rank** (`0, 1, ..., N-1`). Trong project này, **Rank 0 luôn là Sender**, các **Rank >= 1 là Receiver**.
  - **Communicator (`MPI_COMM_WORLD`):** Nhóm tất cả các tiến trình tham gia.
  - **Collective (`MPI_Bcast`, `MPI_Barrier`):** Lệnh tập thể — *tất cả* các rank phải cùng gọi theo đúng thứ tự. Ta dùng `MPI_Bcast` để Rank 0 gửi cấu hình & danh sách file cho mọi Receiver trong 1 lượt, và `MPI_Barrier` để đợi mọi máy đồng bộ xong trước khi gom thống kê.
  - **Point-to-point (`MPI_Send`, `MPI_Recv`):** Gửi/nhận trực tiếp giữa 2 rank, gắn kèm **Tag** (số nguyên, ví dụ `TAG_DECISION = 30`, `TAG_SIGNATURES = 40`) để phân biệt loại thông điệp.
  - **Lưu ý tránh Deadlock:** Tag *không* tự ngăn deadlock. Hai bên phải đi cùng nhánh logic (ví dụ Receiver gửi quyết định `DELTA` thì Sender mới gọi `MPI_Recv` chờ chữ ký; nếu Receiver gửi `FULL` mà Sender lại chờ chữ ký là hai bên treo vĩnh viễn).

### 2.2. Thuật toán Rsync Delta Transfer (2 tầng Hash + Cửa sổ trượt)
Đây là "trái tim" của project. Để phát hiện các đoạn dữ liệu giống nhau **ngay cả khi bị dịch vị trí**, ta dùng 2 loại checksum kết hợp:

1. **Weak Checksum — Rolling Checksum (biến thể Adler-32, 32-bit):**
   Cho một cửa sổ $L$ byte $X_0, X_1, \ldots, X_{L-1}$ với $M = 2^{16} = 65536$:
   - $a = (\sum_{j=0}^{L-1} X_j) \bmod M$
   - $b = (\sum_{j=0}^{L-1} (L - j) \cdot X_j) \bmod M$
   - Giá trị đóng gói: $s = a + M \cdot b$
   - **Điều kỳ diệu ($O(1)$ slide):** Khi trượt cửa sổ sang phải 1 byte (byte $x_{\text{out}}$ rời đi, byte $x_{\text{in}}$ đi vào), ta **không cần cộng lại cả 4,096 byte**, mà chỉ cần 2 phép tính:
     - $a' = (a - x_{\text{out}} + x_{\text{in}}) \bmod 65536$
     - $b' = (b - L \cdot x_{\text{out}} + a') \bmod 65536$
   - Nhược điểm: 32-bit có thể bị đụng độ (collision — 2 block khác nhau ra cùng giá trị weak sum).

2. **Strong Checksum — SHA-256 (256-bit = 32 byte):**
   - Cực kỳ an toàn (gần như không bao giờ đụng độ ngẫu nhiên), nhưng tốn CPU hơn nên **chỉ chạy khi weak checksum trùng khớp**.
   - Project tự cài đặt SHA-256 chuẩn FIPS 180-4 trong `source/algo/hash.c`, không cần cài thư viện ngoài như OpenSSL.

3. **Ví dụ trực quan (block size giả định = 4 byte):**
   - File cũ ở Receiver (gọi là **basis**): `A B C D | E F G H` → Block 0 = `ABCD`, Block 1 = `EFGH`.
   - File mới ở Sender (gọi là **source**): `x y A B C D E F G H` (chèn thêm `xy` vào đầu).
   - Sender trượt cửa sổ 4 byte:
     - Vị trí 0 (`xyAB`): không khớp → giữ byte `x` làm literal, trượt 1 byte.
     - Vị trí 1 (`yABC`): không khớp → giữ byte `y` làm literal, trượt 1 byte.
     - Vị trí 2 (`ABCD`): khớp weak sum → kiểm tra SHA-256 → **Khớp Block 0!** Phát `LITERAL("xy")`, rồi phát `MATCH(0)`, nhảy thẳng 4 byte sang vị trí 6.
     - Vị trí 6 (`EFGH`): khớp **Block 1!** Phát `MATCH(1)`, sau đó phát `END`.
   - Receiver đọc luồng lệnh `LITERAL("xy") -> MATCH(0) -> MATCH(1) -> END`, lấy `ABCD` và `EFGH` từ file cũ trên ổ cứng của mình để ghép lại thành `xyABCDEFGH` hoàn chỉnh!

### 2.3. Khái niệm `block_size` vs `CHUNK_SIZE`
Rất nhiều người mới hay nhầm hai hằng số này:
- **`block_size` (mặc định 4 KiB = 4,096 B, chỉnh qua `-b` từ 256 B đến 64 KiB):** Đơn vị chia khối của thuật toán delta. Block nhỏ bắt được vùng giống nhau ngắn hơn nhưng tạo nhiều chữ ký hơn; block lớn ít chữ ký hơn nhưng 1 sửa nhỏ làm hỏng cả block lớn.
- **`CHUNK_SIZE` (64 KiB = 65,536 B):** Kích thước bộ đệm khi đọc ổ cứng và truyền qua MPI. Không liên quan đến độ mịn thuật toán delta.

### 2.4. An toàn hệ thống file trên POSIX (Linux)
Nếu Receiver ghi đè trực tiếp lên file đích đang có, mà giữa chừng rớt mạng hoặc mất điện, file đích sẽ bị hỏng một nửa (corrupted). Vì vậy project áp dụng quy trình **Atomic Commit**:
1. Tạo file tạm độc quyền ngay **trong cùng thư mục đích** bằng `mkstemp(".mpi_rsync_tmp_<rank>_XXXXXX")` (đảm bảo cùng filesystem và chống symlink attack).
2. Ghi toàn bộ nội dung mới vào file tạm, đồng thời tính SHA-256 trên đường đi, sau đó gọi `fflush()` + `fsync()` đẩy dữ liệu xuống đĩa.
3. So sánh SHA-256 vừa tính với SHA-256 gốc trong manifest. Nếu **sai**, xóa file tạm đi — file đích cũ hoàn toàn không bị đụng tới!
4. Nếu **đúng**, gán lại quyền (`chmod` chỉ giữ `0777`, bỏ bit đặc quyền setuid/setgid) và thời gian sửa đổi (`utimensat`), cuối cùng gọi `rename(tmp, dst)`. Trên POSIX, `rename()` trên cùng filesystem là thao tác **nguyên tử (atomic)**: bất kỳ tiến trình nào mở file đích sẽ chỉ thấy bản cũ hoàn chỉnh hoặc bản mới hoàn chỉnh.

### 2.5. Lập trình C cần chú ý trong project này
- Dùng chuẩn **C99** với cờ cực chặt `-Wall -Wextra -Werror` (không để lọt bất kỳ warning nào).
- Dùng kiểu số nguyên độ rộng cố định (`uint8_t`, `uint32_t`, `uint64_t`, `int64_t`) trong `protocol.h` cho các struct gửi qua mạng.
- **Streaming với RAM cố định:** Phía gửi (`delta_encode_file`) đọc file nguồn qua một cửa sổ đệm kích thước cố định `2 * CHUNK_SIZE + block_size + 1` (~136 KiB), nên đồng bộ file lớn không bị tràn RAM.

---

## 3. Bản đồ thư mục & Các module của Project

Toàn bộ dự án được tổ chức gọn thành **4 thư mục chính**:

```text
Distributed system/
├── README.md                  # Tóm tắt nhanh & lệnh chạy
├── output/                    # SẢN PHẨM NỘP CUỐI CÙNG (PDF)
│   ├── report.pdf             # Báo cáo chi tiết (11 trang)
│   └── slides.pdf             # Slide thuyết trình (14 trang)
├── docs/                      # TÀI LIỆU ĐỌC HIỂU & ÔN BẢO VỆ
│   ├── project_guide.md       # File bạn đang đọc
│   └── qa_guide.md            # 17 câu hỏi & đáp án bảo vệ (VI + EN)
├── latex/                     # Mã nguồn LaTeX sinh ra output/
│   ├── report/                # report.tex + Makefile
│   └── slides/                # slides.tex + Makefile
└── source/                    # TOÀN BỘ MÃ NGUỒN C CHIA MODULE
    ├── Makefile               # Build binary, chạy unit test, MPI test, benchmark
    ├── app/                   # Module 1: Khởi chạy & điều phối giao thức
    │   ├── main.c             #   Đọc tham số CLI, MPI_Init/Finalize, mở rộng %r
    │   ├── protocol.h         #   Hợp đồng chung: Tags, Actions, Struct gói tin
    │   ├── sync.h / sync.c    #   Luồng 4 pha của Sender (Rank 0) & Receiver (Rank >= 1)
    ├── algo/                  # Module 2: Thuật toán cốt lõi
    │   ├── hash.h / hash.c    #   Rolling checksum O(1) + SHA-256 tự cài
    │   └── delta.h / delta.c  #   Tạo chữ ký, Hash table tra cứu, mã hóa & tái tạo file
    ├── net/                   # Module 3: Giao tiếp mạng MPI
    │   └── mpi_io.h / mpi_io.c#   Gửi/nhận đúng số byte theo chunk + bộ đếm traffic
    ├── fs/                    # Module 4: Thao tác File & Thư mục
    │   └── files.h / files.c  #   Quét manifest, mkstemp(), atomic commit, xóa cây thư mục
    ├── tests/                 # Bộ kiểm thử tự động & đo hiệu năng
    │   ├── unit.c             #   Unit test cho hash, delta, manifest (không cần MPI)
    │   ├── integration.sh     #   11 kịch bản kiểm thử đầu-cuối (end-to-end)
    │   ├── bench.sh           #   Đo Full Copy vs Delta Sync (trung vị N lần)
    │   └── mock_mpi/          #   Giả lập MPI bằng fork+pipe (chỉ dùng để test local)
    └── docker/                # Cấu hình chạy thử cụm 2 container SSH + Open MPI
        ├── Dockerfile
        ├── docker-compose.yml
        └── hostfile
```

### Thứ tự đọc code khuyên dùng cho người mới
1. Mở [`source/app/protocol.h`](../source/app/protocol.h) (90 dòng) → nắm ngay toàn bộ Tag, Struct, Action.
2. Mở [`source/app/main.c`](../source/app/main.c) → xem chương trình đọc cờ CLI và gọi `sync_run_sender` / `sync_run_receiver`.
3. Mở [`source/app/sync.c`](../source/app/sync.c) → theo dõi vòng đời 4 pha của 1 file.
4. Mở [`source/algo/hash.c`](../source/algo/hash.c) và [`source/algo/delta.c`](../source/algo/delta.c) → hiểu chi tiết cửa sổ trượt và tái tạo file.
5. Mở [`source/net/mpi_io.c`](../source/net/mpi_io.c) và [`source/fs/files.c`](../source/fs/files.c) → xem cách bọc MPI và thao tác POSIX an toàn.

---

## 4. Chi tiết luồng chạy 4 pha của giao thức

Khi chạy `mpirun -np 2 ./bin/mpi_rsync src/ dst/`:

```text
Rank 0 (Sender)                                      Rank r (Receiver)
───────────────                                      ─────────────────
[Pha 1: Quét & Broadcast metadata]
  fs_scan_path(src/) -> Manifest đã sắp xếp
  MPI_Bcast(SyncConfig + Manifest) ────────────────> Nhận Config + Manifest

[Pha 2: Kiểm tra nhanh & Ra quyết định (lặp từng file)]
                                                     Tạo thư mục thiếu; kiểm tra lstat(dst)
                                                     Chọn: SKIP / FULL / DELTA
  Nhận quyết định (TAG_DECISION)   <──────────────── Gửi quyết định
  (Nếu DELTA) Nhận mảng BlockSig   <──────────────── (Nếu DELTA) Băm file cũ, gửi BlockSig (TAG_SIGNATURES)

[Pha 3: Truyền dữ liệu]
  Nếu FULL:  stream chunk 64 KiB (TAG_FULL_DATA) ──> Ghi vào file tạm mkstemp() + tính SHA-256
  Nếu DELTA: chạy delta_encode_file() gửi các lệnh
             MATCH / LITERAL / END (TAG_DELTA_DATA)> Đọc block từ file cũ + ghi literal vào file tạm

[Pha 4: Xác minh, Commit & Tổng kết]
                                                     fsync() file tạm; so SHA-256 với manifest
  Nhận kết quả OK/FAIL (TAG_VERIFY)<──────────────── Gửi kết quả xác minh
                                                     Nếu OK: rename(tmp, dst) nguyên tử!
                                                     Nếu --delete và không có lỗi verify: xóa file thừa
  ─────────────── MPI_Barrier (tất cả rank chờ nhau hoàn tất) ───────────────
  Nhận SyncStats (TAG_STATS)       <──────────────── Gửi thống kê (byte, thời gian, lỗi)
  In bảng kết quả ra màn hình
```

### Quy tắc chọn chế độ của Receiver (`choose_action` trong `source/app/sync.c`)
1. File chưa tồn tại ở đích (hoặc không phải regular file, kể cả symlink) → **`FULL`**.
2. Bật cờ `--full-only` → **`FULL`**.
3. Nếu bật `--checksum`: so SHA-256 file đích với manifest; bằng nhau → **`SKIP`**.  
   Nếu không bật `--checksum`: so kích thước (`size`) và thời gian sửa (`mtime_sec`); bằng nhau → **`SKIP`** (và tự đồng bộ lại quyền nếu khác).
4. Cần cập nhật: nếu cả file đích cũ lẫn file nguồn mới đều `>= 2 * block_size` → **`DELTA`**, ngược lại (file quá nhỏ) → **`FULL`**.

### Xử lý xung đột kiểu file/thư mục (Type Conflict)
- Nếu nguồn là **file** nhưng đích lại đang có **thư mục** cùng tên (hoặc ngược lại): chương trình **từ chối và báo lỗi** để tránh vô tình xóa mất dữ liệu.
- Chỉ khi người dùng truyền thêm `--delete`, receiver mới xóa vật cản — và với trường hợp thay thư mục bằng file, file mới được **tải và kiểm tra SHA-256 xong xuôi rồi mới xóa thư mục cũ**.

---

## 5. Hướng dẫn Build, Chạy thử, Test & Benchmark

Mọi lệnh code đều chạy bên trong thư mục `source/`:

```bash
cd source

# 1. Biên dịch bằng Open MPI (mpicc)
make

# 2. Chạy toàn bộ Unit Test + 11 kịch bản Integration Test với Open MPI thật
make test-mpi

# 3. (Nếu máy chưa cài MPI) Chạy test bằng bộ giả lập mock_mpi
make test-local

# 4. Chạy đồng bộ thử 2 node (Rank 0 -> Rank 1)
mpirun --oversubscribe -np 2 ./bin/mpi_rsync -v /path/to/src /path/to/dst

# 5. Chạy đồng bộ 1 Sender -> 2 Receiver trên cùng 1 máy (dùng %r để tách thư mục đích)
mpirun --oversubscribe -np 3 ./bin/mpi_rsync -v /path/to/src /tmp/dst_%r
# -> Rank 1 ghi vào /tmp/dst_1, Rank 2 ghi vào /tmp/dst_2

# 6. Chạy đo benchmark Full vs Delta (lấy trung vị 5 lần chạy)
make bench
```

### Các tùy chọn dòng lệnh (CLI flags)
| Cờ | Ý nghĩa |
|---|---|
| `-b N` / `--block-size N` | Đổi kích thước block delta (256 – 65536 byte, mặc định 4096) |
| `--delete` | Xóa file/thư mục thừa ở đích (và cho phép xử lý xung đột kiểu) |
| `--checksum` | So nội dung bằng SHA-256 thay vì chỉ so size + mtime |
| `--full-only` | Ép gửi toàn bộ file (dùng làm mốc so sánh với delta) |
| `--dry-run` | Chạy thử, chỉ báo sẽ làm gì, không ghi hay xóa ổ cứng |
| `-v` / `--verbose` | In chi tiết quyết định cho từng file |

---

## 6. Kết quả thực nghiệm & Cách giải thích số liệu

Đo thật bằng `source/tests/bench.sh` trên Open MPI 5.0.11 (2 rank chạy trên 1 laptop AMD Ryzen 7 5800HS, `block_size = 4096 B`, trung vị 5 lần chạy, sửa liên tiếp 1% hoặc 5% ở giữa file):

| Kích thước file | Mức sửa | Full Copy (B) | Delta Sync (B) | Giảm dữ liệu | Full (ms) | Delta (ms) |
|---|---:|---:|---:|---:|---:|---:|
| 1 MiB | 1% | 1,049,184 | 30,292 | **97.11%** | 14.4 | 22.1 |
| 4 MiB | 1% | 4,194,912 | 102,932 | **97.55%** | 37.8 | 72.4 |
| 8 MiB | 1% | 8,389,216 | 197,068 | **97.65%** | 72.6 | 141.0 |
| 8 MiB | 5% | 8,389,216 | 532,324 | **93.65%** | 72.7 | 147.0 |
| 32 MiB | 1% | 33,555,040 | 761,868 | **97.73%** | 281.6 | 569.2 |
| 32 MiB | 5% | 33,555,040 | 2,102,892 | **93.73%** | 281.3 | 607.2 |

### Giải thích cực dễ nhớ (hay bị hỏi nhất khi bảo vệ!)
1. **Con số 30,292 B ở dòng 1 MiB / 1% từ đâu ra?** (Khớp từng byte!)
   - Metadata broadcast (`SyncConfig` 28 B + số lượng 4 B + 1 `ManifestEntry` 568 B) = `600 B`
   - Quyết định (`4 B`) + Xác minh (`4 B`) + Lệnh `END` (`8 B`) = `16 B`
   - Chữ ký gửi lên (4 B đếm + 256 block × 44 B) = `11,268 B`
   - 252 lệnh `MATCH` (252 × 8 B) = `2,016 B`
   - 4 block bị sửa gửi `LITERAL` (8 B header + 4 × 4096 B dữ liệu) = `16,392 B`
   - **Tổng cộng:** `600 + 16 + 11,268 + 2,016 + 16,392 = 30,292 B`.
2. **Tại sao trên bảng đo, Delta tốn thời gian (ms) gấp ~2 lần Full Copy?**
   - Vì ta đo 2 rank trên **cùng 1 máy tính**: Open MPI truyền qua bộ nhớ chung (shared memory) nhanh tới nhiều GB/giây, nên tiết kiệm dữ liệu hầu như không giúp giảm thời gian truyền, trong khi Delta phải tốn thêm CPU băm file cũ và chạy cửa sổ trượt.
   - **Trên mạng LAN thật 100 Mbit/s (~12.5 MB/s) (ước tính):** truyền 33.6 MB mất khoảng **2.7 giây**, còn truyền 0.76 MB chỉ mất **0.06 giây** — nhanh hơn rất nhiều so với ~0.3 giây CPU tính hash!

---

## 7. Những giới hạn đã biết (Nên nói thẳng nếu thầy hỏi)

1. **Phục vụ tuần tự:** Khi có nhiều Receiver ($N > 2$), Rank 0 phục vụ từng máy lần lượt (thời gian tăng tuyến tính theo $N$). Hướng nâng cấp: dùng `MPI_Isend` / `MPI_Irecv` bất đồng bộ.
2. **Kiến trúc đồng nhất:** Struct được gửi trực tiếp bằng `MPI_BYTE` (giả định các máy cùng endianness và alignment). Hướng nâng cấp: dùng MPI Derived Datatypes.
3. **Fail-stop:** Gặp lỗi nghiêm trọng ở 1 rank sẽ gọi `MPI_Abort` dừng cả phiên; cách phục hồi là chạy lại lệnh (các file đã xong sẽ tự động `SKIP`).
4. **Metadata cơ bản:** Chỉ giữ quyền cơ bản `0777` và `mtime` tới mức giây; không copy symlink, FIFO, device, owner hay ACL (bỏ qua và in cảnh báo).
5. **Môi trường kiểm thử:** Đã kiểm chứng đầy đủ trên Open MPI 5.0.11 (1 máy) và mock MPI; chưa chạy thực tế trên 2 máy vật lý tách rời (cấu hình Docker đã chuẩn bị sẵn trong `source/docker/`).
