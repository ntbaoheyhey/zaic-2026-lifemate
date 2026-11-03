# HANDOFF v7 Phiên A — 2026-11-04T06:05:40+07:00, code 28ac269
## Đang làm (job Mac: PID, log, dự kiến xong)
Public ASR2 634 đang chạy: supervisor94873/worker94874, bắt đầu 2026-11-04T05:57:12+07:00; PID/command/start thật đã kiểm. Log outputs/logs/pub-asr2-01.log; dự kiến khoảng3 giờ, không là hạn.
## BEST
C1+L3+E5+L5+ASR2: gold32,425856 (LLM/prompt/bank không đổi), audio18,283873; timeout2/152, P95 27,3591 giây.
ASR fine-tune epoch2 MLX8: models/v7-b-asr2-8bit-01; FP16 models/v7-b-asr2-fp16-01. LLM Qwen3.5-4B MLX4 chưa fine-tune. Hai file BEST giống nhau.
So L5: delta+3,465577, CI95[−1,732340;8,958893], empty đủ điểm5→4, timeout1→2. GIỮ theo nhánh delta≥2; CI còn qua0, không tuyên bố có cận dưới dương.
## Đã xong
A0 hoàn tất; prompt v7, AGENTS và WIP Kaggle/EOS20 đã bàn giao C.
A1 ASR FT vòng1: audio17,521075, delta+2,702780; timeout5 so1, BỎ vì vượt guard+3.
A4 current-read prompt: gold31,644215; audio13,870614, delta−0,947682, timeout1. BỎ, flag tắt; phân tích aggregate train/gold và optional argument đã lưu.
ASR2 kiểm đủ hash MLX8/FP16, pin/licence/layer/tensor; ASR152 CER12,871473%, tên17/26, P95 1,912602 giây. ASR/agent smoke2 qua.
ASR2 agent audio152 đã chấm đúng một summary và một journal row; gate v7 iteration PASS. BEST và outputs/BEST đã cập nhật.
B merge65f365e đã push sau492 unittest. B+C đủ531 unittest với DATA_ROOT và Ruff lint/format PASS trước commit code. Ruff ở .venv/bin; lỗi đường dẫn đã giải quyết.
Tiện ích reserve_v7_audio_pair đã qua 539 unittest và Ruff: journal trước charge, cặp chỉ một lượt cả resume, chặn reservation/job đang chạy, giữ metadata khác; chưa charge thật.
## Hàng đợi Mac
A2 pub-asr2-01 đang chạy full634. Smoke5 PASS,0 timeout/lỗi, đủ actual call; source-03 đúng source đo3a107c8. Đây là bản thứ2 nếu hoàn tất hôm nay; B chưa có LLM và C chưa có public trùng trước launch.
A3 LLM mới từ B được ưu tiên trước public nếu sẵn: gold152 v4 và guard ask_plus_action/rare rồi audio152. Chưa có LLM handoff.
A5 E5a rồi E13 đã kế thừa ASR2 trong queue; chỉ đổi bank hoặc cờ prompt tương ứng. E5a530 ví dụ train1081 và T009 đã kiểm.
A6 dev-B cặp ASR2/L5 đủ điều kiện +3 điểm; chưa charge, sẽ đăng ký cặp trước khi chạy. Validation đợi B không còn train và A3 đo hết; chưa final_candidate.
## Model từ phiên B đã đo / đang chờ
asr-ft-epoch2-01 đã GIỮ trên Mac, kết quả ở research/lifemate/v7-a1-asr2-agent-audio-summary.json và journal. Không sửa handoff/state B/C.
Hai LLM B còn train. Đã merge B/C khi Mac rảnh; không sửa runtime trong lúc ASR2 chạy. C handoff failed-timeouts-and-quality, chưa có public Kaggle.
## Submission public (bản, cấu hình, timeout, 0 call, điểm nếu có)
pub-l5-01: L5, PASS634,5 timeout,149 mẫu0call; điểm người dùng báo18,87000. Không đọc prediction public để tuning; pub-baseline-01 abandoned-by-user.
Public ASR2 đang chạy; mô tả Anh586 ký tự và bản Việt đã có. Chưa make/validate hoặc báo kết quả634; không dùng public để tuning. Giữ mọi source/output cũ.
Reservation pub-asr2-01 active thuộc A; không job model Mac khác. Pub-l5-01/model-research-asr released, hai llm-backup waiting; giữ metadata phiên khác.
## Ngân sách
Dev-B2/6, validation0/2. LLM tensor4.539.265.536; ASR782.426.112; tổng bảo thủ5.471.715.840. CUDA chưa được chứng minh cho BEST mới.
## Việc người dùng làm
Người dùng tự Share notebook/dataset group Zalo AI Challenge 2026 quyền xem, giữ private; tự upload portal khi có public PASS. Không cần xác nhận để A tiếp tục.
Lịch cũ ACTIVE prompt v7 A đã kiểm từ phiên trước. Mốc BTC theo submission-checklist, chưa khẳng định mốc chưa xác minh.
