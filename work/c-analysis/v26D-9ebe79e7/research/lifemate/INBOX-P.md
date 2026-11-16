## 2026-11-05T21:35:38.549822+07:00 — v12 research tiếp quản
Q đang nghiên cứu nội bộ theo codex-v12.md. Dừng model/train/sinh dữ liệu/tải/build/push job; không huỷ Kaggle đang chạy. Lịch P đã PAUSED; lịch R không còn trong inventory. Backup tar02 được tự hoàn tất; Q không khởi động backup/export mới.

# INBOX-P: chỉ thị mới cho Phiên P

Đầu mỗi lượt, P đọc file này. Mục nào có `[mới]` thì làm theo, chép tóm tắt vào `P-NOW.md`, rồi đổi `[mới]` thành `[đã nhận <giờ VN>]`. Mục mới thêm ở trên cùng.

---

## [đã nhận 2026-11-05T06:50:50+07:00] 05/11/2026 06:50 VN — vừa làm vừa research
Người dùng muốn phiên vừa triển khai vừa nghiên cứu cách tối ưu. Đọc mục **2b** trong prompt v11 (`codex-v11-P.md`) và làm theo: research trong lúc chờ job, có nguồn thật, biến thành thí nghiệm khi gắn với lỗi đã đo, và cập nhật `research-log-v11.md` mỗi ngày.

## [đã nhận 2026-11-05T06:50:50+07:00] D/L tiếp quản 04/11 23:25
Theo codex-v10-D.md: P/R giữ dừng; D theo dõi V2 acc2 và đối soát claim unknown. Không huỷ Kaggle, không đổi BEST. Trao đổi tại outputs/handoff/research-v10.json.


## [đã nhận 19:36 VN 04/11/2026] 04/11/2026 19:40 VN — phiên S tạo submission main+E5
Người dùng mở một phiên ngắn hạn **S** ở `.worktrees/sub` (nhánh `codex/lifemate-submission`) theo `research/lifemate/codex-v9-S.md`. S tạo submission public 634 bằng LLM main checkpoint-000200 với C1+L3+E5+L5+ASR2, chia 3 phần trên tối đa 3 tài khoản.
- P **không** tạo bản 634 trùng cho main+E5. Trong V3, P chỉ tạo bản 634 nếu biến thể **few-shot 0** tốt hơn E5 ở V2.
- V2 (đánh giá 152) vẫn làm như cũ.
- Không đụng claim hay worktree của S. S sẽ ghi `done-by-S` vào `user-main-ft-submission-01`.

## [đã nhận 19:23 VN 04/11/2026] 04/11/2026 19:30 VN — prompt đầy đủ v9
Đọc `research/lifemate/codex-v9-P.md`. File này thay mọi prompt P cũ (v8, v8.1, v8.2). Làm V1 trước, rồi V2 (gom main E5 và main few-shot 0 vào một notebook).

## [đã nhận 18:55 VN 04/11/2026] 04/11/2026 19:00 VN — phân luồng Mac/Kaggle + giới hạn đĩa (v8.2)
Người dùng thấy tiến độ chậm vì mọi thứ đều đẩy lên Kaggle. Đã kiểm trên journal và xác nhận đúng: ngày 04/11 chỉ có 5 lượt chấm 152 ra quyết định, trong khi có ≥ 7 lượt lỗi hạ tầng và khoảng 10 lượt smoke tài khoản.

Đọc `research/lifemate/codex-v8.2-phan-luong.md`. File này **thay mục "Kaggle trước"** trong mọi prompt cũ. Tóm tắt:
- Thay đổi prompt, agent, hậu xử lý, train ngắn (≤ 1 giờ): **sàng lọc trên Mac (MLX)**, so cặp với control Mac.
- Thắng trên Mac thì **xác nhận trên Kaggle**. Gom control và tối đa 3 biến thể vào **một notebook**, nạp model một lần.
- Latency, fine-tune dài, submission 634, Docker: vẫn chạy Kaggle. **BEST chỉ đổi theo số Kaggle.**
- Mac chỉ chạy một job model tại một thời điểm, dùng khóa chung `outputs/handoff/mac-model.lockdir` (P và R), tối đa 2 giờ mỗi lần giữ khóa.
- Trước mỗi lần push, dry-run CPU 2 mẫu với đúng requirements của Kaggle.
- **Đĩa:** dưới 120 GB trống thì không bắt đầu job mới; dưới 60 GB thì dừng. Checkpoint giữ trên Kaggle, hoặc đẩy lên thư mục Google Drive for desktop rồi mới xoá local sau khi kiểm hash. Không xoá bản duy nhất của model BEST.

Việc ngay cho P:
1. Khi Mac rảnh khóa: chạy **control Mac** cho BEST (152 gold, rồi 152 audio, timeout chẩn đoán 60 giây).
2. Tiếp tục việc 2–3 của v8.1 trên Kaggle như cũ: LLM main (R đã export và kiểm), smoke20, 152, rồi submission 634.
3. Từ nay, mọi thay đổi agent hoặc prompt (ví dụ ứng viên `postproc`/`agent-flag` của R) đều sàng lọc trên Mac trước.
4. Ghi phân luồng mới vào `P-NOW.md`.

## [đã nhận 18:11 VN 04/11/2026] 04/11/2026 18:10 VN — chuyển sang v8.1
Đọc `research/lifemate/codex-v8.1-P.md` và làm theo. Prompt này thay `codex-v8-P.md` ở mọi chỗ nói khác.

Việc trước tiên:
1. Tạo `research/lifemate/P-NOW.md`.
2. Làm gọn `AGENTS.md`.
3. Đổi nội dung lịch mỗi giờ để trỏ tới `P-NOW.md`.
4. Tiếp tục việc 1: FLA conv + soft 27,5 trên 152 mẫu.


## [đã nhận 2026-11-05T21:44:59+07:00] v12 research tiếp quản — Phiên W
Chỉ nghiên cứu theo codex-v12.md; không chạy model/train/sinh dữ liệu/tải model hoặc dataset/build Docker/push job. Không huỷ job Kaggle đang chạy. Q xử lý backup tar02. W làm tài liệu ngoài, bàn giao atomic tại outputs/handoff/research-v12.json.
