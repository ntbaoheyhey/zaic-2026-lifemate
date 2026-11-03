# HANDOFF Phiên 2 (Mac) — 2026-11-03T22:58:57+07:00, commit nền 64c830a
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
ĐANG TẠM DỪNG theo yêu cầu mới nhất; state user_paused=true. Không khởi chạy job mới.
Người dùng muốn tạo submission hoàn toàn trên Kaggle; chưa upload dataset hoặc launch notebook mới trong lượt này.
Không có job model local lúc kiểm PID/command/start time; không chạy inference trên Mac.
Job Kaggle baseline người dùng gửi COMPLETE; k1-l5-fla-s5-v51-01 ERROR. Không sửa hoặc chạy lại chúng.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST giữ nguyên C1+L3+E5+L5: native, block-repeated-calls, few-shot 2.048 token, min-generation-seconds=3.
Qwen3.5-4B và Qwen3-ASR 0.6B bản gốc; chưa đưa adapter chưa kiểm chứng vào submission.
Mac gold 32,425856; audio 14,818296; timeout 1/152, P95 28,0554 giây. CUDA chưa chứng minh chất lượng/latency.
## Task đã xong (mỗi task một dòng, kèm số chính)
Đã đọc AGENTS, prompt v5, HANDOFF, state, BEST; fetch origin và đọc journal CUDA qua remote.
Đã xác nhận public_test có 634 mẫu, không label/audio_text; đã có dataset private trên acc1.
Acc1 còn 25,05 giờ GPU lúc kiểm; đây chỉ là snapshot quota, cần kiểm lại khi resume.
Chuẩn bị bốn file mới chưa commit: kaggle_submission_entrypoint.py, kaggle_submission_job.py, prepare_kaggle_submission.py trong scripts/ và tests/test_kaggle_submission.py.
Luồng dự kiến: snapshot BEST không weights → tải model trên Kaggle → synthetic warmup → smoke 2 dev-A → một lượt public → validate file.
Warmup chỉ dùng chuỗi tổng hợp, không tool/input thật; chưa có bằng chứng chạy GPU của thay đổi này.
Full unittest với LIFEMATE_DATA_ROOT exit 0; log outputs/logs/kaggle-submission-tests-01.log.
Torch checks exit 1, chưa soi lỗi; log outputs/logs/kaggle-submission-torch-01.log. Ruff chưa chạy vì chưa tìm đúng executable.
## Task kế tiếp và hàng đợi
Chỉ sau khi người dùng resume: đọc lại bốn file, kiểm Torch log tail 5, tìm Ruff, format/lint và full tests.
Review các thay đổi CUDA đã có từ trước, không ghi đè. Chỉ đóng gói sau khi checks đạt.
Chưa gọi prepare_kaggle_submission.py; chưa có outputs/kaggle/p2-sub-c1l3e5l5-v5-01.
Lệnh chuẩn bị dùng --owner nguynlthanhhuy, --public-dataset nguynlthanhhuy/dataset-zaic26-lifemate-inputs-v1, --root qua LIFEMATE_DATA_ROOT.
Smoke bundle có sẵn tại outputs/kaggle/deploy-c1l3e5-v4-01/dataset/dev-a-input. Giữ output cũ.
Auth CLI lấy access_token từ thư mục credential ngoài repo vào env subprocess, không in token; KAGGLE_CONFIG_DIR riêng không đủ với token mới.
Bản tham chiếu notebook và CUDA summary tại outputs/submission-c1l3e5l5-v5-01; CUDA smoke cũ 2/2 timeout, không execution error.
Các thay đổi training trước đó giữ nguyên: prepare_p2_llm_recovery.py, prepare_p2_llm_continuation.py và notebook cap8072; không commit lẫn.
Fine-tune cũ: ASR xong 396 bước, LLM control mới 5 update; không launch continuation trong lượt này.
## Ngân sách (dev-B x/6)
Dev-B 2/6; validation 0/2 thuộc Phiên 1. Lượt này không dùng held-out hoặc public inference.
## Kết quả từ Phiên 1 đã đọc
Remote có K1 B1 hết 900 giây khi build causal-conv1d; ASR base smoke 2 mẫu hoàn tất. Chưa có full CUDA quality/latency.
Không sửa .worktrees, cuda-state hoặc experiments-cuda.jsonl.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user; không resume, merge, force-push, chi tiền, thêm model/data hay nộp portal.
Không helper/subagent/AI khác; không tạo lịch hoặc heartbeat mới.
## Việc người dùng làm
Phiên đã dừng. Nhắn tiếp tục khi muốn hoàn thiện và upload notebook Kaggle mới; chưa có submission mới để tải.
## Reservation của phiên submission
pub-l5-01 đang chuẩn bị theo yêu cầu mới; snapshot outputs/submissions/source-02, BEST C1+L3+E5+L5. Reservation waiting, chưa chạy model.
