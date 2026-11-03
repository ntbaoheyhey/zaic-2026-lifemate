# HANDOFF v7 Phiên B (Train) — 2026-11-04T03:12:46+07:00, commit nền 3d440dd
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, update hiện tại / tổng, dự kiến xong)
- acc2: v6-ft-fast-epoch-01 gửi 00:32:48 VN; RUNNING xác minh 2026-11-04T03:12:17+07:00. Log trực tiếp xác minh 59/131 update lúc 2026-11-04T03:06:29+07:00; ước tính cũ 5,435 giờ chưa tính setup/eval/I/O.
- acc4: v6-ft-main-epoch-01 gửi 00:32:56 VN; RUNNING xác minh 2026-11-04T03:12:19+07:00. Log trực tiếp xác minh 49/307 update lúc 2026-11-04T03:07:35+07:00; ước tính cũ 15,238 giờ, cần resume sau phiên 11 giờ.
- Kiểm LLM tiếp không trước 2026-11-04T03:27:17+07:00; không push lại. Giữ nguyên checkpoint, dữ liệu và source đã gửi.
- acc5: v7-b-asr2-epoch-01 gửi private 2026-11-04T02:57:04+07:00 từ checkpoint-5/792; RUNNING lúc 2026-11-04T03:12:21+07:00. Kiểm tiếp không trước 2026-11-04T03:27:21+07:00.
## Model đã giao cho A (id, đường dẫn, heldout loss, A đã đo chưa, kết quả)
- Chưa có adapter LLM mới được heldout chọn. ASR v6 hiện có ở models/v6-asr-ft-8bit-01 và models/p2-asr-ft-396-fp16-v5-02; không nhận là model do phiên B v7 giao.
## Đã xong
- Đọc AGENTS/HANDOFF/state/BEST; prompt v7 mới thay phạm vi v6 của riêng phiên B. Không sửa state, BEST hay reservation của phiên A.
- Tạo worktree .worktrees/train, nhánh codex/lifemate-train từ 198f4af; symlink outputs/models và credentials local. Chỉ commit/push nhánh này, không PR riêng.
- Tạo đúng một heartbeat “LifeMate v7 B — tiếp tục mỗi giờ”, id lifemate-v7-b-ti-p-t-c-m-i-gi. Không thay lịch của phiên khác.
- Kiểm PID/command/start time: chưa thấy tiến trình model Mac tại lúc mở lại. Phiên B không chiếm khe model của A.
- 468 unittest PASS (outputs/logs/v7-b-tests-10.log), Ruff lint/format 319 file PASS; 2 kiểm Torch CPU merge PASS. Thêm 2 epoch có test, fix generation-config và chọn best heldout; converter MLX ép CPU.
- Base LLM models/hf-qwen3.5-4b khớp pin và mọi byte với cả hai smoke. CPU merge dùng ../../.venv-torch-check/bin/python; MLX dùng ../../.venv-full/bin/python.
- Chuẩn bị continuation ASR bằng snapshot payload của smoke, giữ mọi byte source/config/data/dependency thay vì dựng lại từ source mới.
- scripts/check_training_jobs.py đọc đúng enum/legacy CLI, chỉ acc2/acc4/acc5, khóa state atomic, giữ metadata và cách kiểm 15 phút cả khi lỗi. Không in danh tính/token.
- Đăng ký ASR có gate CPU152: đúng ID/audio/hash model, CER thấp hơn control FT8 và tên không giảm; kiểm checkpoint heldout, MLX8 và tổng tensor; không nhận latency/agent gain.
- Audit heldout B1: fast giữ 48/91, main 91/91 do cap khác. Chọn checkpoint trong từng run vẫn hợp lệ; không so trực tiếp hai loss để chọn config B3. Cần cùng heldout train hoặc kết quả cặp của A.
- Smoke ASR có đúng một row experiments-train.jsonl; train 29,94 giây cho 5 update, peak 2,038 GiB, chưa đo chất lượng.
## Kế tiếp
- B1: theo dõi hai job cách 15 phút; tải khi terminal, kiểm checkpoint/hash/provenance và chọn heldout loss thấp nhất.
- B2: gộp CPU nice, xác minh từng lớp và tensor, chuyển MLX4 cùng quantization control, ghi atomic outputs/handoff/models.json.
- B3: checkpoint 396 không thể đổi epoch rồi resume; smoke train mới 2 epoch đã qua. Continuation từ checkpoint-5 giữ mọi byte source/config/data/dependency, chỉ đổi ID và cờ smoke/resume; 4/4 preflight PASS.
- Chỉ journal run do B quản lý vào research/lifemate/experiments-train.jsonl; không lặp row lịch sử v6.
- Render CPU outputs/v7-b-asr-mix4-bundle-01 đã xong: 178 ví dụ ASR riêng, 712 lượt/2.984 lượt train. Mọi row cũ/target giữ nguyên; 91 heldout byte-identical. Chưa train, chờ config B1.
- scripts/register_training_model.py kiểm hash FP16/MLX, provenance, tensor; ghi atomic và giữ metadata A khi đăng ký lại. Chưa có model ready.
## Giờ GPU (acc2, acc4, acc5)
- Quota: acc2 dùng 3,20h/còn 26,80h và acc4 2,31h/27,69h lúc 02:27; acc5 1,10h/còn 28,90h lúc 02:50. Smoke tiêu khoảng 0,12h theo quota làm tròn. Inventory acc5 không có job khác mới chạy.
- Reset theo state đã kiểm: 07/11 07:00 VN. Không gửi job dài khi tài khoản còn dưới 3 giờ.
## Việc người dùng làm (chia sẻ notebook vào group)
- Hai notebook đã gửi từ v6: acc2 v6-ft-fast-epoch-01 và acc4 v6-ft-main-epoch-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link đầy đủ ở outputs/kaggle/<job>/kernel/kernel-metadata.json ngoài Git.
- acc5, notebook và dataset v7-b-asr2-s5-01 đã push private; mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link private ở outputs/train-state.json mục share_actions; không ghi danh tính vào Git.
- acc5, notebook và dataset v7-b-asr2-epoch-01 đã push private; mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link trong outputs/train-state.json mục share_actions, không ghi danh tính vào Git.
