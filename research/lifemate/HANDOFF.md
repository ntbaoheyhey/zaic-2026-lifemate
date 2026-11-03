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
Yêu cầu MỚI đang có hiệu lực: tạo một submission public từ BEST chốt lúc bắt đầu, chạy MLX trên Mac; đây thay thế hướng Kaggle cũ ở phần trên.
Reservation pub-l5-01 active; không khởi chạy model khác. Reservation model-research-asr waiting thuộc phiên khác, giữ nguyên.
Full đang chạy từ 23:06:27 ngày 03/11: supervisor PID 20543, worker PID 20544; identity/command thật trong state.
Output outputs/submissions/pub-l5-01/predictions.jsonl; log outputs/logs/pub-l5-01-worker.log; supervisor log cùng tiền tố.
Snapshot bất biến outputs/submissions/source-02, code commit 9bd7c5f; BEST C1+L3+E5+L5, không adapter; metadata/hash tại source-02/run.json.
Code điều phối đã commit/push f936014; full 375 unittest và Ruff đạt. Không sửa source snapshot hoặc khởi động lại model đang chạy.
Smoke 5/5 hoàn tất, 0 lỗi/timeout; mean 20,75464 s. Full ETA khoảng 02:46 ngày 04/11, chỉ là ước tính từ 5 mẫu.
Chỉ kiểm tiến độ full mỗi ít nhất 10 phút bằng job_status và tail 5; không đọc nội dung prediction để tuning. Không tự tăng timeout hoặc thay cấu hình.
Khi full xong, chạy outputs/submissions/finalize_l5.py pub-l5-01 với LIFEMATE_DATA_ROOT đã biết; script dùng make_submission/validator, kiểm hash nguồn/model/bank.
description.txt (664 ký tự) và description.vi.txt (572 ký tự) đã có trong thư mục run. Chưa có submission.jsonl/summary full.
Sau validator PASS: thêm bảng public-submissions.md, đúng một journal row full, release reservation bằng atomic update; chỉ cập nhật mục HANDOFF này.
Journal đang có dòng chưa commit của phiên fine-tune; chỉ stage dòng pub-l5-01-smoke của mình, giữ nguyên phần khác. Không commit data/output/trace.
Giao file và mô tả; nhắc Public test data / Based on small models (<6B), so timeout với 37 và 0-call với 149, xin điểm để ghi bảng.
Phiên 1 fine-tune vẫn paused theo yêu cầu riêng; broad user_paused đã được gỡ riêng cho yêu cầu submission hiện tại, không launch CUDA/training.
Chưa compact thật: không có native compaction tool; cần người dùng nhập /compact. Sau nén đọc mục này, compact-handoff.md và kiểm PID trước khi làm.
