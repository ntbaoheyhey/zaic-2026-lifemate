# HANDOFF v7 Phiên B (Train) — 2026-11-04T04:24:25+07:00, commit nền 35b922a
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, update hiện tại / tổng, dự kiến xong)
- acc2: v6-ft-fast-epoch-01 gửi 00:32:48 VN; RUNNING lúc 2026-11-04T04:18:01+07:00. Log 80/131 update lúc 2026-11-04T04:01:18+07:00; chờ terminal, không push lại.
- acc4: v6-ft-main-epoch-01 gửi 00:32:56 VN; RUNNING lúc 2026-11-04T04:18:02+07:00. Log 68/307 update lúc 2026-11-04T04:01:33+07:00; chờ terminal, không push lại.
- Kiểm tiếp hai LLM không trước 2026-11-04T04:33:02+07:00; giữ nguyên checkpoint, dữ liệu và source đã gửi.
- acc5: v7-b-asr2-epoch-01 COMPLETE; đủ792/792 update, heldout tốt nhất0,451962 tại checkpoint-792. Tải46 file/1,78GB, hash và provenance khớp smoke; đã journal đúng một row.
## Model đã giao cho A (id, đường dẫn, heldout loss, A đã đo chưa, kết quả)
- Chưa có adapter LLM mới được heldout chọn. ASR v6 hiện có ở models/v6-asr-ft-8bit-01 và models/p2-asr-ft-396-fp16-v5-02; không nhận là model do phiên B v7 giao.
## Đã xong
- Đọc AGENTS/HANDOFF/state/BEST; prompt v7 mới thay phạm vi v6 của riêng phiên B. Không sửa state, BEST hay reservation của phiên A.
- Tạo worktree .worktrees/train, nhánh codex/lifemate-train từ 198f4af; symlink outputs/models và credentials local. Chỉ commit/push nhánh này, không PR riêng.
- Tạo đúng một heartbeat “LifeMate v7 B — tiếp tục mỗi giờ”, id lifemate-v7-b-ti-p-t-c-m-i-gi. Không thay lịch của phiên khác.
- Kiểm PID/command/start time: A chạy audio từ 04:04:16 VN, supervisor84455/worker84456. B không chiếm khe model Mac; CPU merge phải kiểm lại RAM và chạy nice.
- 478 unittest PASS với DATA_ROOT và PYTHONPATH (outputs/logs/v7-b-tests-13.log), Ruff lint/format 322 file PASS. Hai kiểm Torch CPU merge đã PASS; converter MLX ép CPU.
- Base LLM models/hf-qwen3.5-4b khớp pin và mọi byte với cả hai smoke. CPU merge dùng ../../.venv-torch-check/bin/python; MLX dùng ../../.venv-full/bin/python.
- Base ASR models/hf-qwen3-asr-native-v4-02 đã kiểm hash mọi file, pin, converter và payload. Manifest Kaggle/local khác byte nhưng trùng chính cặp đã gộp checkpoint396 thành công; chi tiết ở asr_round2.export_base_preflight trong train-state.
- Chuẩn bị continuation ASR bằng snapshot payload của smoke, giữ mọi byte source/config/data/dependency thay vì dựng lại từ source mới.
- scripts/check_training_jobs.py đọc đúng enum/legacy CLI, chỉ acc2/acc4/acc5, khóa state atomic, giữ metadata và cách kiểm 15 phút cả khi lỗi. Không in danh tính/token.
- Đăng ký ASR có gate CPU152: đúng ID/audio/hash model, CER thấp hơn control FT8 và tên không giảm; kiểm checkpoint heldout, MLX8 và tổng tensor; không nhận latency/agent gain.
- Audit heldout B1: fast giữ 48/91, main 91/91 do cap khác. Chọn checkpoint trong từng run vẫn hợp lệ; không so trực tiếp hai loss để chọn config B3. Cần cùng heldout train hoặc kết quả cặp của A.
- Smoke ASR có đúng một row experiments-train.jsonl; train 29,94 giây cho 5 update, peak 2,038 GiB, chưa đo chất lượng.
- Sửa kiểm đếm chuyển LLM: mlx_lm bỏ vision đúng thiết kế. Kiểm đủ426 tensor ngôn ngữ khớp base/control; FP16 runtime4.539.265.536, MLX text4.205.751.296. Ghi riêng hai số và kiểm cả hai ngân sách; chưa chạy model hay đổi BEST.
## Kế tiếp
- B1: theo dõi hai job cách 15 phút; tải khi terminal, kiểm checkpoint/hash/provenance và chọn heldout loss thấp nhất.
- B2: gộp CPU nice, xác minh từng lớp và tensor, chuyển MLX4 cùng quantization control, ghi atomic outputs/handoff/models.json.
- B3 ASR2: FP16 models/v7-b-asr2-fp16-01 đã kiểm196 lớp, MLX8 models/v7-b-asr2-8bit-01 có782.426.112 tham số, tổng5.471.715.840. CPU152 đang chạy PID86384 từ2026-11-04T04:24:02+07:00, nice19/hai luồng, output outputs/v7-b-asr2-cpu152-01.
- Chỉ journal run do B quản lý vào research/lifemate/experiments-train.jsonl; không lặp row lịch sử v6.
- ASR-mix4 đã render: 178 ví dụ ASR riêng, 712/2.984 lượt train; 91 heldout byte-identical. Preparer mới giữ runtime/config baseline, chỉ đổi exposure; 5 test gồm preflight4 và audit dữ liệu thật cả fast/main PASS. Chưa chọn config/chưa push.
- scripts/register_training_model.py kiểm hash FP16/MLX, provenance, tensor; ghi atomic và giữ metadata A khi đăng ký lại. Chưa có model ready.
- Đã fetch kết quả A: ASR vòng trước +2,702780 điểm audio nhưng timeout 1→5, A không giữ. ASR2 vẫn phải qua CER/tên rồi A đo agent; không suy ra chất lượng từ loss. CLI output đã kiểm tự phân trang toàn bộ; tải vào results riêng, không ghi đè.
- CPU152 hoàn tất: chỉ đăng ký ASR2 qua scripts/register_asr_training_model.py nếu CER thấp hơn14,0752% và tên giữ ít nhất15/26. Chưa giao model, chưa có kết luận agent/latency; không sửa source CPU job đang dùng.
## Giờ GPU (acc2, acc4, acc5)
- Quota: acc2 dùng 3,20h/còn 26,80h và acc4 2,31h/27,69h lúc 02:27, chưa cập nhật khi còn chạy. Acc5 sau ASR2 dùng 2,36h/còn 27,64h; ASR2 tính khoảng 1,26h theo chênh lệch quota làm tròn.
- Reset theo state đã kiểm: 07/11 07:00 VN. Không gửi job dài khi tài khoản còn dưới 3 giờ.
## Việc người dùng làm (chia sẻ notebook vào group)
- Hai notebook đã gửi từ v6: acc2 v6-ft-fast-epoch-01 và acc4 v6-ft-main-epoch-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link đầy đủ ở outputs/kaggle/<job>/kernel/kernel-metadata.json ngoài Git.
- acc5, notebook và dataset v7-b-asr2-s5-01 đã push private; mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link private ở outputs/train-state.json mục share_actions; không ghi danh tính vào Git.
- acc5, notebook và dataset v7-b-asr2-epoch-01 đã push private; mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link trong outputs/train-state.json mục share_actions, không ghi danh tính vào Git.
