# HANDOFF v6 — 2026-11-03T23:08:52+07:00, commit nền e8cc5fa
## Đang làm (job Mac: PID, log, dự kiến xong; job Kaggle: tài khoản, slug, gửi lúc)
A: merge origin/codex/lifemate-cuda đã sạch; 420 unittest, 15 Torch checks và Ruff đều xanh. Phiên này chỉ CPU/Kaggle.
Mac do phiên submission giữ: PID supervisor 20543, worker 20544, bắt đầu 23:06:27; log outputs/logs/pub-l5-01-worker.log. Chưa ước lượng xong.
## BEST
C1+L3+E5+L5; gold 32,425856, audio 14,818296; timeout 1/152, P95 28,0554 giây.
ASR gốc 8-bit và Qwen3.5-4B 4-bit; chưa giữ ASR hoặc LLM fine-tune.
## Đã xong
A1: e8cc5fa lưu việc dở CUDA/training; 378 unittest, 10 Torch checks, Ruff lint/format xanh.
A2: fetch và merge nhánh CUDA không conflict; giữ nguyên HANDOFF-cuda và experiments-cuda làm lịch sử.
Đã lưu prompt v6, cập nhật AGENTS, tiếp tục state atomic và giữ reservation/job của phiên khác.
FLA cap6144 đo 5 update, trung vị ổn định 149,514 giây so Torch 238,715; loss hữu hạn, chưa chứng minh chất lượng.
ASR epoch396 đã gộp đúng 196 lớp tại models/p2-asr-ft-396-fp16-v5-02; chưa đo CER/recall.
## Kế tiếp
Kiểm Kaggle các job cũ khi đủ 10 phút từ snapshot 23:04; tải kết quả thiếu; cập nhật journal chỉ khi chưa có.
CPU preflight bốn layout rồi gửi private cap8072 trên acc3 nếu rảnh; tính giờ GPU trước epoch.
Mac: đợi mọi reservation active released, chuyển ASR fine-tune bf16/8-bit rồi smoke/full asr_eval, qua lọc mới agent audio.
E5a rồi E13 chỉ khi B xong/chờ Kaggle; R1 audio bỏ vì gold trượt.
## Kaggle
Snapshot lịch sử: acc1 dùng 4,76h; acc2 0,55h; acc3 0,20h; acc4 0h; acc5 0,18h. Cần lấy quota mới.
Snapshot trực tiếp 23:04 từ phiên CUDA: 23 job đều terminal, không còn RUNNING/QUEUED.
FLA cap8072 đã upload dataset private, chưa gửi notebook. Không tự nhận số train loss là quality.
## Ngân sách
Dev-B 2/6, validation 0/2, chưa dùng thêm; phiên v6 quản lý cả hai theo task F.
## Reservation của phiên submission
pub-l5-01 active; model-research-asr waiting. Không sửa reservation hoặc output của hai phiên.
## Đã bỏ qua vì bị cấm
Không job model Mac mới khi reservation active; không browser, helper, public Kaggle, portal, Drive, trả phí, merge main hoặc lịch mới.
## Việc người dùng làm
Chưa cần thao tác. Chưa có bundle CUDA cuối đã kiểm; mốc freeze 16/11 chưa được submission-checklist xác nhận.
