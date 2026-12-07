# mpi-rsync — Bộ câu hỏi & trả lời bảo vệ (Random-Member Q&A)

**USTH ICT · Distributed Systems Midterm · Topic 7 · Giảng viên: Trần Giang Sơn**  
**Nhóm (6 thành viên):** Nghiêm Trọng Quốc Anh (`23BA14004`), Nguyễn Trung Hiếu (`22BA13138`), Dương Đình Phong (`23BA14228`), Đặng Gia Phúc (`23BA14231`), Nguyễn Minh Quang (`23BA14243`), Nguyễn Tiến Đạt (`22BA13066`).

> **Cách luyện nhanh:** Mỗi bạn bốc 1 câu, trả lời trong **~30 giây** theo công thức: **Kết luận trước → Ví dụ cụ thể trong dự án → Nêu rõ giới hạn hệ thống**.  
> Nhớ phân biệt: **Basis** = file cũ ở đích (Receiver); **Source** = file mới ở nguồn (Sender).

---

### 1. Vì sao dùng MPI thay vì TCP socket hay RPC? / Why MPI rather than sockets or RPC?
**VI:** Bài toán có sẵn nhóm tiến trình cố định: Rank 0 gửi, các Rank khác nhận. MPI cung cấp sẵn rank, thông điệp gắn tag và `MPI_Bcast` gửi manifest một lần. Nếu dùng TCP, nhóm phải tự đóng khung thông điệp và quản lý nhiều kết nối. RPC gọn cho các lệnh nhỏ nhưng stream file lớn phụ thuộc framework. Chọn MPI vì hợp mô hình bài toán, không phải khẳng định MPI luôn nhanh hơn.  
**EN:** Our peers are known at launch. MPI gives us ranked peers, tagged messages, and collective broadcast for the manifest. TCP needs manual framing and connection management; RPC streaming depends on the framework. It is a model fit, not a speed claim.

### 2. Một file đi qua bốn pha thế nào? / Trace one file through all four phases.
**VI:** (1) Rank 0 quét nguồn và `MPI_Bcast` cấu hình + manifest đã sắp xếp. (2) Receiver so file cũ và gửi quyết định `SKIP`, `FULL` hay `DELTA`; nếu `DELTA`, **Receiver gửi chữ ký lên Sender**. (3) Sender gửi toàn bộ file (`FULL`) hoặc các lệnh `MATCH`/`LITERAL`/`END` (`DELTA`). (4) Receiver kiểm tra SHA-256 toàn file, gửi kết quả xác minh, rồi mới `rename()` nguyên tử. Sau `--delete` và `MPI_Barrier`, Receiver gửi thống kê về Rank 0.  
**EN:** (1) Rank 0 broadcasts config and sorted manifest. (2) Receiver sends SKIP, FULL, or DELTA; for DELTA, **signatures travel from receiver to sender**. (3) Sender streams bytes or delta ops. (4) Receiver verifies SHA-256, commits atomically via `rename()`, runs optional `--delete`, enters the barrier, and reports stats.

### 3. Tag trong MPI có ngăn deadlock không? / Do MPI tags prevent deadlock?
**VI:** Không. Tag chỉ phân loại thông điệp, không tự sửa thứ tự chờ sai. Ví dụ nếu Receiver gửi `FULL` rồi chờ dữ liệu, mà Sender lại chờ nhận chữ ký, cả hai sẽ treo mãi. Tránh deadlock bằng cách hai bên rẽ cùng nhánh theo quyết định, khớp peer/tag, và mọi rank gọi collective (`MPI_Bcast`, `MPI_Barrier`) đúng cùng thứ tự.  
**EN:** No. Tags separate message types; they do not fix mismatched send/recv order. Both peers must follow the same decision state machine, match tags, and invoke collectives in identical order.

### 4. Khi nào chọn SKIP, FULL hay DELTA? / How does the receiver choose?
**VI:** Thiếu file hoặc không phải regular file (kể cả symlink qua `lstat`) thì `FULL`. Nếu bật `--full-only` thì luôn `FULL`. Mặc định, trùng kích thước và `mtime_sec` thì `SKIP` (và cập nhật lại quyền nếu lệch); `--checksum` buộc so bằng SHA-256. Khi cần đồng bộ, nếu file cũ nhỏ hơn 2 block (`< 2B`) thì `FULL`, ngược lại chọn `DELTA`.  
**EN:** Missing or non-regular file (checked with `lstat`): FULL. `--full-only`: FULL. Equal size and mtime (or matching SHA-256 with `--checksum`): SKIP (reconciling permissions if needed). Otherwise DELTA if both old and new files are at least $2B$, else FULL.

### 5. Vì sao rolling checksum chỉ tốn $O(1)$? / Why is rolling checksum $O(1)$?
**VI:** `a` là tổng byte trong cửa sổ, `b` là tổng có trọng số từ $L$ xuống 1. Khi trượt 1 byte (`out` ra, `in` vào): `a' = (a - out + in) mod 65536`. Với `b`, trừ trọng số byte cũ `L * out`, rồi cộng `a'` để tăng trọng số mỗi byte còn lại lên 1 và thêm byte mới. Số phép tính là hằng số, không phụ thuộc kích thước block $L$.  
**EN:** `a` is the sum of bytes and `b` is the weighted sum. Sliding one byte does `a' = (a - out + in) mod 65536` and `b' = (b - L*out + a') mod 65536`. Only a fixed number of arithmetic ops, independent of block length $L$.

### 6. Chèn byte vào đầu file thì tìm lại block cũ thế nào? / How do shifted matches work?
**VI:** Ví dụ file cũ chia block 4 byte: `ABCD | EFGH`. File mới chèn `xy` thành `xyABCDEFGH`. Sender trượt từng 1 byte: `xyAB` trượt, `yABC` trượt, tới vị trí 2 gặp `ABCD` khớp Block 0 → phát `LITERAL("xy")`, phát `MATCH(0)`, nhảy 4 byte tới `EFGH` khớp Block 1 (`MATCH(1)`). Nhờ trượt 1 byte mà không bị mất đồng bộ vị trí.  
**EN:** Basis blocks are fixed (`ABCD`, `EFGH`), but the sender slides 1 byte at a time. `xyAB` and `yABC` miss; at offset 2, `ABCD` matches block 0, flushing literal `xy`, emitting `MATCH(0)`, and jumping 4 bytes to `MATCH(1)`.

### 7. Nếu 2 block khác nhau có cùng weak checksum thì sao? / What if weak checksums collide?
**VI:** Weak checksum chỉ để lọc nhanh ứng viên trong `SigTable`. Trước khi phát `MATCH`, Sender bắt buộc kiểm tra đúng độ dài block và khớp toàn bộ 32 byte **SHA-256**. Nếu sai thì bỏ qua, không tái sử dụng. Ngoài ra Receiver còn kiểm tra SHA-256 của cả file sau khi ghép xong trước khi commit.  
**EN:** A weak hit is only a candidate lookup. The sender verifies exact length and 32-byte SHA-256 before emitting `MATCH`, and the receiver checks the whole-file SHA-256 before committing.

### 8. `rename()` nguyên tử (atomic) bảo đảm điều gì? / What does atomic rename guarantee?
**VI:** Receiver mở file tạm độc quyền bằng `mkstemp()` trên cùng filesystem, ghi dữ liệu, `fflush` + `fsync`, kiểm tra SHA-256, áp quyền (`0777`) và `mtime`, cuối cùng gọi `rename(tmp, dst)`. Người đọc mở đường dẫn đích sẽ thấy bản cũ nguyên vẹn hoặc bản mới nguyên vẹn, không bao giờ thấy file đang ghi dở. Giới hạn: chỉ nguyên tử trên **từng file**, không phải giao dịch cho cả cây thư mục.  
**EN:** We stage into an exclusive `mkstemp()` file on the destination filesystem, `fsync`, verify SHA-256, apply mode/mtime, then `rename()`. Readers see either the full old file or the full new file. Atomicity is per file, not tree-wide.

### 9. Nếu mất điện hoặc một rank chết giữa chừng thì sao? / What if a rank crashes?
**VI:** Trước `rename()`, file đích cũ vẫn nguyên vẹn (có thể còn file tạm). Nếu lỗi SHA-256, file tạm bị xóa và hệ thống cũng tắt luôn bước xóa file thừa `--delete` để bảo toàn dữ liệu. Nếu một rank chết, MPI sẽ dừng job (fail-stop); cách phục hồi là chạy lại lệnh, các file đã commit trước đó sẽ được `SKIP`.  
**EN:** Before `rename()`, the old file stays intact. Verification failures also suppress final `--delete` cleanup. A dead MPI rank stops the job (fail-stop); recovery is a re-run where already-committed files skip.

### 10. Từ 2 node lên $N$ node hoạt động thế nào? / How does scaling to $N$ ranks work?
**VI:** Manifest chung được `MPI_Bcast` 1 lần. Mỗi Receiver tự chọn `SKIP`/`FULL`/`DELTA` theo file cũ của riêng nó (test 8 chứng minh Rank 1 chạy FULL còn Rank 2 chạy DELTA cùng lúc). Hiện Rank 0 phục vụ các Receiver **lần lượt**, nên thời gian tăng tuyến tính theo $N$. Chạy nhiều receiver trên 1 máy dùng mẫu `%r`: `mpirun -np 3 ./bin/mpi_rsync src /tmp/dst_%r`.  
**EN:** The manifest is broadcast once, then each receiver decides independently (scenario 8: Rank 1 FULL, Rank 2 DELTA). Rank 0 currently serves receivers sequentially (linear in $N$); future work is non-blocking `MPI_Isend/MPI_Irecv`.

### 11. Block size 4 KiB khác gì Chunk size 64 KiB? / Block size vs chunk size?
**VI:** `block_size` (mặc định 4 KiB, chỉnh bằng `-b`) là độ mịn tái sử dụng của thuật toán delta. `CHUNK_SIZE` (64 KiB) chỉ là kích thước buffer khi truyền qua MPI và đọc/ghi đĩa. Hai tham số giải quyết hai việc khác nhau.  
**EN:** `block_size` (4 KiB default) controls delta reuse granularity; `CHUNK_SIZE` (64 KiB) is just the I/O and MPI streaming buffer size.

### 12. Đồng bộ 1 file khác gì đồng bộ 1 thư mục? / Single file vs directory sync?
**VI:** Dùng chung luồng xử lý file. Với thư mục, `source/fs/files.c` quét đệ quy tạo manifest có đường dẫn tương đối đã sắp xếp, Receiver tạo thư mục thiếu, khôi phục quyền, và nếu bật `--delete` thì xóa các mục thừa từ sâu nhất ra ngoài. Đây là đồng bộ **1 chiều** từ Rank 0, không trộn sửa đổi 2 chiều.  
**EN:** Both share per-file transfer logic. Directory mode adds sorted relative paths, directory creation/permissions, and deepest-first `--delete`. Sync is strictly one-way from Rank 0.

### 13. Chỉ đường đi trong mã nguồn C? / Code walkthrough across modules.
**VI:** Mã nguồn nằm gọn trong `source/` chia 4 module:
- `source/app/main.c` → đọc CLI, khởi chạy MPI, gọi `sync_run_sender` / `sync_run_receiver` trong `source/app/sync.c`.
- `source/fs/files.c` → quét manifest, tạo file tạm `mkstemp()`, atomic commit, `--delete`.
- `source/algo/hash.c` → rolling checksum & SHA-256.
- `source/algo/delta.c` → `delta_build_signatures` → `sigtable_init` → `delta_encode_file` (streaming) → `delta_reconstruct_fp`.
- `source/net/mpi_io.c` → bọc `MPI_Send/Recv/Bcast` theo chunk và đếm byte.  
**EN:** Follow `app/main.c` → `app/sync.c`, backed by `fs/files.c` (filesystem), `algo/hash.c` (rolling + SHA-256), `algo/delta.c` (sign/encode/reconstruct), and `net/mpi_io.c` (chunked MPI + counters).

### 14. Chứng minh chương trình chạy đúng bằng cách nào? / How do you verify correctness?
**VI:** `cd source && make test-mpi` chạy unit test (`tests/unit.c`: vector SHA-256, rolling checksum ở mọi offset, 7 vòng encode/reconstruct kể cả file 600 KiB lớn hơn buffer, test đụng độ weak hash) và **11 kịch bản end-to-end** (`tests/integration.sh`) qua Open MPI 5.0.11 thật (và cả `mock_mpi`). Mỗi test đều đối chiếu byte-by-byte bằng `cmp`/`diff -r`.  
**EN:** `make test-mpi` runs unit tests plus 11 end-to-end MPI scenarios (single file, nested tree, skip, 1% edit, 200 B & 300 kB prepends, `--delete`, 3-rank dry-run, 3-rank live mixed FULL/DELTA, type conflict, symlink skip), all verified byte-for-byte with `cmp`/`diff -r`.

### 15. Số liệu benchmark lấy từ đâu và tại sao Delta chậm hơn Full trên laptop? / Explain the benchmark.
**VI:** Đo thật bằng `source/tests/bench.sh` trên Open MPI 5.0.11, 2 rank trên 1 laptop, block 4096 B, lấy trung vị 5 lần chạy. Delta giảm **93.2–97.7%** lượng byte truyền (ví dụ 1 MiB sửa 1% chỉ tốn **30,292 B** so với **1,049,184 B**, tính tay khớp từng byte). Delta chậm hơn ~2 lần trên cùng laptop vì shared memory nhanh cỡ GB/s trong khi delta tốn thêm CPU băm file. Qua mạng LAN 100 Mbit/s (ước tính), 33.6 MB mất ~2.7 s còn 0.76 MB chỉ mất ~0.06 s.  
**EN:** Real measurements via `tests/bench.sh` (median of 5 runs on one host). Delta cuts MPI payload by 93.2–97.7% (exact byte budget verified by hand). Shared memory makes transfer nearly free so extra hashing CPU shows up; over a 100 Mbit/s network (estimate), transfer savings dominate.

### 16. Hạn chế lớn nhất của project? / Main limitations?
**VI:** (1) Phục vụ nhiều receiver tuần tự. (2) Gửi struct bằng `MPI_BYTE` nên cần máy đồng nhất. (3) Gặp lỗi gọi `MPI_Abort` (fail-stop). (4) Chỉ giữ quyền `0777` và `mtime` mức giây; bỏ qua symlink/owner/ACL. (5) Chữ ký giữ trong RAM (~11 MB cho file 1 GB), còn file nguồn đọc streaming. (6) Chưa đo trên 2 máy vật lý thật.  
**EN:** Sequential multi-receiver serving; homogeneous struct layout; fail-stop on error; basic `0777`/1-second mtime metadata; signatures in RAM; tested on one host rather than two physical machines.

### 17. Nếu đích có thư mục trùng tên với file nguồn thì sao? / Directory vs file conflict?
**VI:** Chương trình từ chối với thông báo `"type conflict"` trừ khi bật `--delete`. Khi bật `--delete`, file mới được **nhận vào file tạm và kiểm tra SHA-256 xong** rồi mới xóa thư mục cũ để thay thế — nếu truyền lỗi, thư mục cũ ở đích vẫn an toàn (test 10).  
**EN:** Refused with `"type conflict"` unless `--delete` is given. Even with `--delete`, the replacement file is staged and SHA-256 verified first before removing the old directory tree (scenario 10).
