## 2026-11-05T21:35:38.549822+07:00 — v12 research tiếp quản
Q đang nghiên cứu nội bộ theo codex-v12.md. Dừng model/train/sinh dữ liệu/tải/build/push job; không huỷ Kaggle đang chạy. Lịch P đã PAUSED; lịch R không còn trong inventory. Backup tar02 được tự hoàn tất; Q không khởi động backup/export mới.

# INBOX-R: chỉ thị mới cho Phiên R

Đầu mỗi lượt, R đọc file này. Mục nào có `[mới]` thì làm theo, tóm tắt vào HANDOFF-train, rồi đổi `[mới]` thành `[đã nhận <giờ VN>]`. Mục mới thêm ở trên cùng. Chỉ thị ở đây ghi đè prompt cũ nếu khác.

---

## [đã nhận 2026-11-05T06:50:50+07:00] 05/11/2026 06:50 VN — vừa làm vừa research
Người dùng muốn phiên vừa triển khai vừa nghiên cứu cách tối ưu. Đọc mục **2b** trong prompt v11 (`codex-v11-R.md`) và làm theo: research trong lúc chờ job, có nguồn thật, biến thành thí nghiệm khi gắn với lỗi đã đo, và cập nhật `research-log-v11.md` mỗi ngày.

## [đã nhận 2026-11-05T06:50:50+07:00] L tiếp quản 04/11 23:25
Theo codex-v10-L.md, L tiếp quản nghiên cứu tại worktree train; R giữ PAUSED. Không huỷ hay sửa job Kaggle. L dùng L-NOW/L-FINDINGS và handoff research-v10.json.

## [đã nhận 2026-11-05T06:50:50+07:00] D/L tiếp quản 04/11 23:25
Theo codex-v10-D.md: P/R giữ dừng; D theo dõi V2 acc2 và đối soát claim unknown. Không huỷ Kaggle, không đổi BEST. Trao đổi tại outputs/handoff/research-v10.json.


## [đã nhận 2026-11-04T19:33:06+07:00] 04/11/2026 19:30 VN — prompt đầy đủ v9
Đọc `research/lifemate/codex-v9-R.md`. File này thay mọi prompt R/B cũ. Làm R0, rồi R1 (giao main cho P ngay), rồi R2 khi fastpair xong.

## [đã nhận 2026-11-04T19:33:06+07:00] 04/11/2026 19:00 VN — phân luồng Mac/Kaggle + giới hạn đĩa (v8.2)
Người dùng thấy tiến độ chậm vì mọi thứ đều đẩy lên Kaggle. Đã kiểm trên journal và xác nhận đúng: ngày 04/11 chỉ có 5 lượt chấm 152 ra quyết định, trong khi có ≥ 7 lượt lỗi hạ tầng và khoảng 10 lượt smoke tài khoản.

Đọc `research/lifemate/codex-v8.2-phan-luong.md`. File này **thay mục "Kaggle trước"** trong mọi prompt cũ. Tóm tắt:
- Thay đổi prompt, agent, hậu xử lý, train ngắn (≤ 1 giờ): **sàng lọc trên Mac (MLX)**, so cặp với control Mac.
- Thắng trên Mac thì **xác nhận trên Kaggle**. Gom control và tối đa 3 biến thể vào **một notebook**, nạp model một lần.
- Latency, fine-tune dài, submission 634, Docker: vẫn chạy Kaggle. **BEST chỉ đổi theo số Kaggle.**
- Mac chỉ chạy một job model tại một thời điểm, dùng khóa chung `outputs/handoff/mac-model.lockdir` (P và R), tối đa 2 giờ mỗi lần giữ khóa.
- Trước mỗi lần push, dry-run CPU 2 mẫu với đúng requirements của Kaggle.
- **Đĩa:** dưới 120 GB trống thì không bắt đầu job mới; dưới 60 GB thì dừng. Checkpoint giữ trên Kaggle, hoặc đẩy lên thư mục Google Drive for desktop rồi mới xoá local sau khi kiểm hash. Không xoá bản duy nhất của model BEST.

Việc ngay cho R (khi người dùng cho tiếp tục):
1. Theo dõi `fastpair-h150` trên acc6 như cũ.
2. R2 (ASR context), R3 (sửa argument), R4 (call đọc): thử trên Mac trước. R3/R4 chạy lại trên prediction có sẵn (CPU). R2 đo CER heldout bằng MLX nếu ≤ 1 giờ.
3. Thử recipe train (tỉ lệ empty, prompt khớp lúc inference) bằng LoRA MLX ngắn trên tập con. Hướng nào tốt thì train đủ trên Kaggle.
4. Giao ứng viên cho P kèm số Mac. P sẽ xác nhận trên Kaggle.
5. Giữ khóa Mac chung với P. Kiểm đĩa trước mỗi job.


## [mới 2026-11-05T21:36:11+07:00] v12 research tiếp quản — Phiên W
Chỉ nghiên cứu theo codex-v12.md; không chạy model/train/sinh dữ liệu/tải model hoặc dataset/build Docker/push job. Không huỷ job Kaggle đang chạy. Q xử lý backup tar02. W làm tài liệu ngoài, bàn giao atomic tại outputs/handoff/research-v12.json.
