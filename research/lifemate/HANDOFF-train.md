# HANDOFF v7 Phiên B (Train) — 2026-11-04T02:31:31+07:00, commit nền a1eec6b
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, update hiện tại / tổng, dự kiến xong)
- acc2: v6-ft-fast-epoch-01, gửi 04/11 00:32:48 VN; CLI RUNNING lúc 02:25:54. Chưa có update trực tiếp; mốc đã kiểm là 5/131. Ước tính cũ 5,435 giờ train, chưa tính setup/eval/I/O.
- acc4: v6-ft-main-epoch-01, gửi 04/11 00:32:56 VN; CLI RUNNING lúc 02:25:54. Mốc đã kiểm 5/307. Ước tính cũ 15,238 giờ train; cần resume sau phiên 11 giờ.
- Kiểm tiếp không trước 02:40:54 VN; không push lại hai job. Giữ nguyên checkpoint, dữ liệu và source đã gửi.
## Model đã giao cho A (id, đường dẫn, heldout loss, A đã đo chưa, kết quả)
- Chưa có adapter LLM mới được heldout chọn. ASR v6 hiện có ở models/v6-asr-ft-8bit-01 và models/p2-asr-ft-396-fp16-v5-02; không nhận là model do phiên B v7 giao.
## Đã xong
- Đọc AGENTS/HANDOFF/state/BEST; prompt v7 mới thay phạm vi v6 của riêng phiên B. Không sửa state, BEST hay reservation của phiên A.
- Tạo worktree .worktrees/train, nhánh codex/lifemate-train từ 198f4af; symlink outputs/models và credentials local. Chỉ commit/push nhánh này, không PR riêng.
- Tạo đúng một heartbeat “LifeMate v7 B — tiếp tục mỗi giờ”, id lifemate-v7-b-ti-p-t-c-m-i-gi. Không thay lịch của phiên khác.
- Kiểm PID/command/start time: chưa thấy tiến trình model Mac tại lúc mở lại. Phiên B không chiếm khe model của A.
- 457 unittest PASS (outputs/logs/v7-b-tests-03.log), Ruff lint/format PASS; thêm 2 epoch có test, fix generation-config và exporter chọn best heldout, converter MLX ép CPU.
- Base LLM models/hf-qwen3.5-4b khớp pin và mọi byte với cả hai smoke. CPU merge dùng ../../.venv-torch-check/bin/python; MLX dùng ../../.venv-full/bin/python.
## Kế tiếp
- B1: theo dõi hai job cách 15 phút; tải khi terminal, kiểm checkpoint/hash/provenance và chọn heldout loss thấp nhất.
- B2: gộp CPU nice, xác minh từng lớp và tensor, chuyển MLX4 cùng quantization control, ghi atomic outputs/handoff/models.json.
- B3: checkpoint 396 đã hết epoch, resume khác số epoch bị provenance chặn; dùng fallback v7 train mới 2 epoch. Smoke v7-b-asr2-s5-01 acc5 đã đóng gói, đang preflight bản cuối.
- Chỉ journal run do B quản lý vào research/lifemate/experiments-train.jsonl; không lặp row lịch sử v6.
## Giờ GPU (acc2, acc4, acc5)
- Quota CLI 02:27 VN: acc2 dùng 3,20h/còn 26,80h; acc4 2,31h/27,69h; acc5 0,98h/29,02h. Hai job acc5 cũ terminal; acc2/acc4 tiếp tục tiêu quota.
- Reset theo state đã kiểm: 07/11 07:00 VN. Không gửi job dài khi tài khoản còn dưới 3 giờ.
## Việc người dùng làm (chia sẻ notebook vào group)
- Hai notebook đã gửi từ v6: acc2 v6-ft-fast-epoch-01 và acc4 v6-ft-main-epoch-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link đầy đủ ở outputs/kaggle/<job>/kernel/kernel-metadata.json ngoài Git.
- Chưa có push notebook/dataset mới của phiên B v7.
