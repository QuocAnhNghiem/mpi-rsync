# mpi-rsync | Random-member Q&A defense
**USTH ICT · Distributed Systems Midterm · Topic 7 · Lecturer: Tran Giang Son**

**Cách luyện / How to rehearse:** Bốc một câu, trả lời bằng **một** ngôn ngữ trong khoảng 30 giây. Nêu kết luận trước, giải thích bằng một ví dụ trong dự án, rồi nói rõ điều hệ thống **không** bảo đảm. *Basis* là bản cũ tại đích; *source* là bản cần đồng bộ. Không nhầm hai bản này khi chỉ hướng mũi tên.

### 1. Vì sao dùng MPI thay vì TCP socket hay RPC? / Why MPI rather than sockets or RPC?
**VI:** Bài toán có sẵn một nhóm tiến trình: rank 0 gửi, các rank khác nhận. MPI cho ta rank, thông điệp có tag và broadcast manifest. Với TCP, nhóm phải tự đóng khung thông điệp và quản lý kết nối. RPC diễn tả tốt lời gọi như “chọn cách đồng bộ”, nhưng luồng dữ liệu dài còn phụ thuộc framework. Nhóm chọn MPI vì phù hợp mô hình, không phải vì MPI luôn nhanh hơn.  
**EN:** Our peers are known at launch. MPI directly expresses ranked peers, tagged messages and a collective manifest broadcast. TCP gives a byte stream, so we would supply framing and connection management. RPC suits a request like “choose a transfer mode,” but streaming depends on the framework. This is a design fit, not a speed claim.

### 2. Một file đi qua bốn pha thế nào? / Trace one file through all four phases.
**VI:** Rank 0 gửi metadata. Receiver so bản cũ và trả SKIP, FULL hoặc DELTA. Nếu DELTA, **receiver gửi chữ ký lên sender**; sender trả MATCH/LITERAL/END và digest nguồn. Receiver dựng file tạm, xác minh, rồi mới thay tên đích. Sau xử lý `--delete` nếu bật, các rank vào barrier; receiver gửi thống kê cho rank 0.  
**EN:** Rank 0 distributes metadata. The receiver chooses SKIP, FULL or DELTA. For DELTA, signatures travel **from receiver to sender**; instructions and the source digest travel back. The receiver verifies and commits the temporary output. After optional deletion and the barrier, it returns statistics. SKIP sends no file payload, not zero protocol bytes.

### 3. Tag có ngăn deadlock không? / Do tags prevent deadlock?
**VI:** Không. Tag giúp ghép đúng thông điệp nhưng không sửa được thứ tự chờ sai. Ví dụ, nếu sender chờ chữ ký sau quyết định FULL, receiver lại chờ dữ liệu FULL: cả hai chờ nhau. Hai bên phải rẽ cùng nhánh theo quyết định, ghép đúng peer/tag và gọi collective cùng thứ tự. Không dựa vào giả định `MPI_Send` luôn được đệm.  
**EN:** No. A tag identifies a message; it does not make its peer send it. If the sender waits for signatures after FULL, the receiver is already waiting for file data. Match the state transition, peer and tag, and call collectives in the same order. Correctness must not depend on MPI buffering a blocking send.

### 4. Khi nào SKIP, FULL hay DELTA? / How does the receiver choose?
**VI:** Thiếu file thì FULL. Theo mặc định, trùng kích thước và `mtime_sec` thì SKIP; hai thuộc tính này không chứng minh nội dung giống nhau. `--checksum` bỏ lối tắt đó; `--full-only` dùng để đo full copy. Với file cần cập nhật, nếu basis nhỏ hơn hai block hoặc bật `--full-only` thì FULL; còn lại DELTA. Ngưỡng xét trên **file cũ ở đích**.  
**EN:** Missing file: FULL. By default, equal size and modification time allow SKIP, even though different bytes can have the same metadata. `--checksum` bypasses that shortcut; `--full-only` selects the full-copy baseline. For an update, a local basis smaller than two blocks gets FULL; otherwise use DELTA unless full-only is set.

### 5. Vì sao rolling checksum chỉ tốn O(1)? / Derive the constant-time slide.
**VI:** `a` là tổng byte; `b` là tổng có trọng số từ `L` xuống 1. Khi trượt, `a′ = a − out + in`. Byte ra có trọng số `L`, nên trừ `L·out` khỏi `b`. Các byte còn lại cần tăng trọng số một đơn vị, byte mới có trọng số 1: cộng đúng `a′`. Lấy modulo 65.536. Số phép toán không phụ thuộc `L`.  
**EN:** `a` is the byte sum; `b` weights the oldest byte by `L` and the newest by 1. Update `a′ = a − out + in`. Remove `L·out` from `b`, then add `a′` to increase each retained byte’s weight by one and include the new byte. Reduce both modulo 65,536. Only this weak update is O(1), not the entire scan.

### 6. Chèn đầu file thì tìm lại block cũ bằng cách nào? / Why does a prepend not destroy all matches?
**VI:** Giả sử basis là `ABCD|EFGH`, source là `xyABCDEFGH`. Nếu chỉ xét offset chia hết cho 4 thì bỏ lỡ. Encoder xét `xyAB`, rồi `yABC`, rồi `ABCD`. Tại offset 2, nó xác nhận block 0 bằng SHA-256, phát literal `xy` trước MATCH(0), rồi nhảy đến offset 6 để MATCH(1). Kích thước 4 chỉ dùng minh họa.  
**EN:** The basis uses fixed blocks; the source search is not fixed to those boundaries. Windows `xyAB` and `yABC` miss, but `ABCD` matches at offset 2. Flush literal `xy`, emit MATCH(0), then jump four bytes to MATCH(1). We send two literal bytes **plus** instructions and signatures, not just two bytes in total.

### 7. Nếu hai block có cùng weak checksum thì sao? / What if weak checksums collide?
**VI:** Weak sum chỉ chọn nhóm ứng viên trong `SigTable`, không đủ để phát MATCH. Sender kiểm tra độ dài thật và SHA-256 của ứng viên. Nếu không khớp, không tái sử dụng block đó. Receiver còn kiểm tra SHA-256 của toàn file trước commit. SHA-256 giúp kiểm tra toàn vẹn; digest gửi cùng dữ liệu không tự xác thực danh tính sender.  
**EN:** A weak collision is a candidate lookup, not a match. Compare the actual length and strong digest before emitting a block index. The final whole-file digest independently checks the reconstruction. SHA-256 collisions are not mathematically impossible, and an unkeyed digest is not sender authentication.

### 8. `rename()` bảo đảm điều gì? / What exactly is atomic about rename?
**VI:** Receiver ghi file tạm trên cùng filesystem, `fflush` và `fsync`, so digest, rồi áp mode và mtime trước `rename`. Khi thay thế thành công, tiến trình mở đường dẫn đích thấy bản cũ hoặc bản mới hoàn chỉnh, không thấy file đang ghi dở. Đây là tính nguyên tử của **một đường dẫn**, không phải cả cây thư mục hay mọi replica.  
**EN:** Build the replacement on the destination filesystem and verify it before renaming. A successful rename atomically switches the destination pathname: a new open sees either the old complete file or the new complete file. An already-open descriptor can still refer to the old file. A directory tree and multiple receivers do not commit as a single transaction.

### 9. Nếu mất điện hoặc một rank chết thì sao? / What survives a crash or rank failure?
**VI:** Trước rename, nếu checksum sai hay tiến trình dừng, file đích cũ chưa bị thay; có thể còn file tạm. Sau rename, muốn bảo đảm tên mới tồn tại qua mất điện còn phải đồng bộ thư mục cha, không chỉ `fsync` file. MPI barrier không phải cơ chế phục hồi: job có thể dừng hoặc treo và các receiver có thể đã commit khác nhau.  
**EN:** Failure before rename leaves the old destination in place, though a temp file may remain. File `fsync` alone does not guarantee crash-durable publication of the new directory entry. A rank failure can abort or stall the MPI job; a barrier neither rolls back completed files nor restarts failed ranks. Recovery is a rerun, not automatic failover.

### 10. Từ hai lên N node thay đổi gì? / What changes when we add receivers?
**VI:** Manifest chung được `MPI_Bcast` một lần. Mỗi receiver có basis riêng: cùng một file, rank 1 có thể SKIP còn rank 2 cần FULL (test 8 chứng minh điều này). Vì vậy dữ liệu file **không** broadcast được. Hiện rank 0 phục vụ các receiver **lần lượt** nên thời gian tăng tuyến tính theo N. Đây là giới hạn đã biết; hướng cải tiến là dùng `MPI_Isend/MPI_Irecv` hoặc mỗi receiver một luồng. Chạy nhiều receiver trên một máy: `mpirun -np 3 ./bin/mpi_rsync src /tmp/dst_%r`.  
**EN:** The shared manifest is broadcast once. Decisions and block indexes are basis-specific (scenario 8: one receiver gets FULL, the other DELTA), so file data cannot be broadcast. Rank 0 currently serves receivers sequentially, so time grows linearly with N. This is a known limitation; non-blocking MPI would overlap them.

### 11. Vì sao block 4 KiB nhưng chunk 64 KiB? / What is the block-size trade-off?
**VI:** Block quyết định độ mịn của tái sử dụng. Block nhỏ bắt được vùng giống nhau ngắn hơn nhưng tạo nhiều chữ ký, nhiều MATCH và tốn RAM. Block lớn giảm overhead nhưng một chỉnh sửa có thể làm nhiều byte phải gửi literal. Chunk 64 KiB chỉ là đơn vị truyền dữ liệu. Có thể đổi block bằng `-b`; khoảng cho phép trong header là 256–65.536 byte.  
**EN:** A delta block is a reuse unit; a transport chunk is an I/O unit. Smaller blocks can recover shorter unchanged runs but increase signature, instruction and table costs. Larger blocks reduce overhead but can miss reuse around edits. The default 4 KiB block and 64 KiB chunk solve different problems; neither is a universally optimal size.

### 12. Đồng bộ một file khác gì một thư mục? / How do single-file and tree sync differ?
**VI:** Scanner chuẩn hóa đường dẫn để engine dùng chung luồng xử lý từng file. Với thư mục, manifest còn chứa đường dẫn tương đối đã sắp xếp và entry thư mục; receiver tạo thư mục và khôi phục metadata. `--delete` là tùy chọn xóa entry thừa ở đích, sâu nhất trước. Đây là sao chép một chiều từ rank 0, không phải hòa giải chỉnh sửa hai chiều.  
**EN:** A single file uses the same per-file decision and transfer logic. A tree additionally needs a sorted relative-path manifest, directory creation and metadata handling. Optional deletion removes destination-only entries deepest first. Rank 0 is authoritative; the project does not merge concurrent edits in both directions.

### 13. Hãy chỉ đường đi trong mã C. / Walk us through the code without opening every file.
**VI:** Từ `main.c`, theo `run_sender` hoặc `run_receiver` trong `sync_engine.c`. `fs_utils.c` lo manifest. Nhánh DELTA bắt đầu ở `delta_build_signatures` phía receiver. Sender gọi `sigtable_init` rồi `delta_encode_file`; callback chuyển opcode qua transport. Receiver gọi `delta_reconstruct_file` để dựng file tạm và tính digest. **Dựng xong chưa có nghĩa đã commit.**  
**EN:** Start at `main.c`, then follow the rank-specific engine. `fs_utils.c` handles the filesystem; `checksum.c` supplies the hashes. In `delta.c`, follow `delta_build_signatures` → `sigtable_init` → `delta_encode_file` → `delta_reconstruct_file`. The emit/read callbacks separate the algorithm from MPI transport. The resulting temp file still needs verification and publication.

### 14. Demo và test nào chứng minh đúng? / How do you demonstrate correctness?
**VI:** `make test-mpi` chạy 11 kịch bản qua `mpirun` thật (Open MPI 5.0.11), tất cả đều pass. Mỗi kịch bản so nội dung bằng `cmp`/`diff -r` và kiểm số SKIP/FULL/DELTA. Các kịch bản gồm: file đơn, cây lồng nhau (giữ mode 751), chạy lại thì 3 SKIP, sửa 1% thì DELTA tiết kiệm >90%, chèn 200 B đầu file, `--delete`, 3 rank `--dry-run`, 3 rank ghi thật với basis khác nhau, chèn 300 kB, xung đột thư mục/file, symlink. `make test-unit` kiểm vector SHA-256, rolling checksum tại mọi offset, 7 vòng encode/decode (kể cả file 600 KiB lớn hơn buffer) và va chạm weak checksum. Giới hạn: mọi thứ chạy trên **một máy**, chưa chạy trên hai máy vật lý.  
**EN:** `make test-mpi` runs 11 end-to-end scenarios through real `mpirun`; all pass. Each compares bytes with `cmp`/`diff -r` and checks the decision counts. `make test-unit` covers SHA-256 vectors, rolling checksum, 7 delta round trips and a weak-checksum collision. Honest limit: everything ran on one laptop, not two physical machines.

### 15. Các số trên slide 12 lấy từ đâu? / Where do the benchmark numbers come from?
**VI:** Đây là số đo thật, chạy bằng `tests/bench.sh` với Open MPI, 2 rank trên một laptop, block 4096 B, lấy trung vị 5 lần chạy. Mỗi lần đều khôi phục cùng basis rồi mới chạy full và delta. Byte có thể tính tay khớp từng byte. Với 1 MiB sửa 1%: manifest 600 + chữ ký 4 + 256×44 = 11.268 + 252 MATCH × 8 = 2.016 + literal 4 block (8 + 16.384) + END 8 + quyết định 4 + verify 4 = **30.292 B**, đúng như đo. Delta chậm hơn khoảng 2 lần vì chạy trên shared memory (tốc độ GB/s) nên tiết kiệm băng thông không thấy được, trong khi phải hash thêm. Trên mạng 100 Mbit/s, ước tính 33,6 MB mất khoảng 2,7 s so với 0,06 s. Đây là **ước tính**, chưa đo trên mạng thật.  
**EN:** Real measurements: `tests/bench.sh`, Open MPI, 2 ranks on one host, median of 5 runs, same basis restored before each run. The byte count is reproducible by hand (30,292 B for 1 MiB/1%). Delta is slower on shared memory because bandwidth is nearly free and hashing costs CPU; on a 100 Mbit/s link the saved bytes would dominate. That last part is an estimate.

### 16. Hạn chế lớn nhất của dự án? / What are the main limitations?
**VI:** (1) Receiver được phục vụ tuần tự. (2) Struct gửi thô bằng `MPI_BYTE` nên các node phải cùng endianness và cùng layout; muốn hỗ trợ máy khác loại thì dùng MPI derived datatype. (3) Lỗi ở một rank thì `MPI_Abort` cả job; cách phục hồi là chạy lại, file đã commit sẽ được SKIP. (4) mtime chỉ chính xác tới giây; không giữ owner, ACL, hard link, symlink. (5) Mảng chữ ký nằm trong RAM (khoảng 11 MB cho file 1 GB); file nguồn thì được đọc theo luồng với buffer cố định.  
**EN:** Sequential receivers; homogeneous nodes only (raw structs); fail-stop with `MPI_Abort`, recovery by re-run; second-resolution mtime, no owners/symlinks; signatures in RAM (source is streamed).

### 17. Xung đột kiểu (thư mục ở chỗ file) xử lý thế nào? / Directory where a file should be?
**VI:** Nếu ở đích có thư mục nhưng nguồn là file (hoặc ngược lại), chương trình từ chối và báo "type conflict". Chỉ khi có `--delete` mới xoá vật cản rồi thay. Giống rsync: không bao giờ âm thầm xoá cả một cây thư mục (test 10).  
**EN:** Refused with "type conflict" unless `--delete` is given, then the obstacle is removed. Never silently discard a destination tree (scenario 10).
