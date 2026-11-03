# HANDOFF v7 Phiên A — 2026-11-04T06:41:40+07:00, code bd03282
## Đang làm (job Mac: PID, log, dự kiến xong)
Người dùng yêu cầu dừng public trên Mac và chuyển sang Kaggle. Pub-asr2-01 đã dừng lúc 06:39, returncode 130, 117/634 mẫu; PID 94873/94874 đều đã hết. Giữ toàn bộ output, không resume hoặc điền mẫu.
CPU đã xong: kiểm toàn bộ hash, tensor, train-only và parity tokenizer cho LLM nhanh. Mac rảnh, kế tiếp là A3 gold smoke2 rồi full152.
## BEST
C1+L3+E5+L5+ASR2: gold 32,425856; audio 18,283873; timeout 2/152, P95 27,3591 giây. Hai BEST giống nhau; chưa final_candidate.
ASR epoch2 MLX8: models/v7-b-asr2-8bit-01; LLM Qwen3.5-4B MLX4 chưa fine-tune. LLM/prompt/bank/cờ giữ nguyên.
So L5: +3,465577; CI95 [−1,732340;8,958893]; empty đủ điểm 5→4, timeout 1→2. Giữ theo nhánh delta≥2, không có cận dưới CI dương.
## Đã xong
A0 và WIP Kaggle/EOS20 hoàn tất. B/C đã merge bằng merge commit, giữ lịch sử.
A1 ASR FT vòng1: audio 17,521075, +2,702780 nhưng timeout 5 so1; bỏ vì guard.
A4 current-read: gold 31,644215; audio 13,870614, −0,947682; bỏ, flag tắt.
ASR2 ASR152: CER 12,871473%, tên 17/26, P95 1,912602 giây; agent audio152 đã qua gate, đúng một summary/journal.
Tiện ích reserve_v7_audio_pair qua 539 unittest và Ruff: journal trước charge, một lượt cả cặp/resume, chặn Mac reserved, giữ metadata khác; chưa charge thật.
LLM nhanh đã kiểm hash MLX4/FP16, pin/licence, inventory và train gốc1081. Tokenizer khác cờ serialize nhưng 5.082 chuỗi train cùng token/decode, template cùng token; không nạp model.
## Hàng đợi Mac
A3 v7-a3-llm-fast-gold-smoke2-01 rồi gold-152-01 đã ghi command/reason/conditions; nguồn đóng băng source-03, chỉ đổi LLM. Qua v4 và guard ask_plus_action/dev-A-rare mới audio smoke2/full152.
A5 E5a rồi E13 kế thừa BEST sau A3. E5a 530 ví dụ train và T009 đã kiểm, không chạy lại T009.
A6 dev-B đủ điều kiện +3 điểm, chọn sau A3/A5 và đăng ký cặp trước khi chạy. Validation đợi B hết train và A3 đo hết.
## Model từ phiên B đã đo / đang chờ
asr-ft-epoch2-01 đã giữ. llm-ft-fast-01 mới nhận: models/v7-b-llm-fast-4bit-01 và FP16 tương ứng; chưa có điểm agent.
LLM nhanh có 4.205.751.296 tham số ngôn ngữ, FP16 nguồn 4.539.265.536; tổng MLX+ASR2 kể cả phụ trợ 5.138.201.600. LLM chính B còn train.
## Submission public (bản, cấu hình, timeout, 0 call, điểm nếu có)
pub-l5-01: PASS634, 5 timeout, 149 mẫu 0 call; điểm người dùng báo 18,87000. Không dùng public để tuning; pub-baseline-01 abandoned-by-user.
pub-asr2-01: dừng theo người dùng ở117/634, không có submission. Summary và journal đã ghi; reservation A đã released. Không đổi output cũ.
Kaggle: C đã paused theo người dùng, giữ nguyên state C. ASR2 smoke20 trên acc3 vẫn chạy; status kế tiếp không trước 06:44:32. ASR2 full152 acc1 đã chuẩn bị/private dataset ready, chỉ push sau smoke PASS và kiểm quota/khe GPU.
Ngoại lệ mới của người dùng cho phép A chuyển public sang Kaggle; không gửi public634 khi chưa qua gate CUDA152 đúng cấu hình/GPU. Không bật lại public Mac hoặc lịch C.
## Ngân sách
Dev-B 2/6, validation 0/2. BEST hiện tại tổng tensor bảo thủ 5.471.715.840. Giữ mọi reservation và metadata phiên khác.
## Việc người dùng làm
Giữ notebook/dataset private và Share group Zalo AI Challenge 2026 quyền xem sau push; tự upload portal khi có bản PASS.
Lịch cũ A đang ACTIVE theo v7; tiếp tục đọc override mới trong HANDOFF/state. Mốc BTC theo submission-checklist, chưa khẳng định mốc chưa xác minh.
