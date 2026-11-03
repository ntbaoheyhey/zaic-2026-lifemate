# Báo cáo phiên B Train v7

Cập nhật 04/11/2026, 06:12 VN. Phiên B vẫn đang làm B1–B3; chưa đạt điều kiện kết thúc B4.

| Run | Tài khoản | Tiến độ đã xác minh | Loss heldout được chọn | Giờ GPU của run | Bàn giao / kết quả |
|---|---|---|---|---|---|
| v6-ft-fast-epoch-01 | acc2 | RUNNING lúc 06:11; log 128/131 update | Chờ kết quả terminal | Cập nhật sau job | Chưa giao LLM |
| v6-ft-main-epoch-01 | acc4 | RUNNING lúc 06:11; log 108/307 update | Chờ kết quả terminal | Cập nhật sau job | Chưa giao LLM |
| v7-b-asr2-s5-01 | acc5 | COMPLETE, smoke 5 update | Chưa chọn bằng heldout | Khoảng 0,12 | Kiểm vận hành trước continuation |
| v7-b-asr2-epoch-01 | acc5 | COMPLETE, 792/792 update | 0,4519623816; checkpoint-792 | Khoảng 1,26 | asr-ft-epoch2-01 đã được A giữ |

Giờ GPU ASR là chênh lệch quota được làm tròn. acc5 còn 27,64 giờ lúc 04:19; acc2/acc4 còn 26,80/27,69 giờ lúc 02:27, trước khi hai job dài hoàn tất. Chưa dùng số cũ này để quyết định gửi job mới.

Model ASR đã giao gồm `models/v7-b-asr2-fp16-01` và `models/v7-b-asr2-8bit-01`, với hash và provenance trong `outputs/handoff/models.json`. Đã kiểm gộp đúng 196 lớp và đếm 782.426.112 tham số ASR. Tổng bảo thủ cùng LLM control là 5.471.715.840.

CPU152 cho CER 13,0063% và giữ 17/26 tên, so control 14,0752% và 15/26. A đo lại Mac ASR152: CER 12,8715%, tên 17/26. Audio agent152 của A đạt 18,283873 điểm, tăng 3,465577 điểm so L5; CI95 [−1,732340; 8,958893], timeout 1→2, empty đủ điểm 5→4. A giữ theo nhánh delta ≥2; kết quả CUDA chưa được suy ra từ phép đo Mac. Bằng chứng: `research/lifemate/v7-a1-asr2-agent-audio-summary.json` và journal A trên `origin/codex/lifemate-autopilot`.

Hai pipeline LLM dùng cùng nguồn train gốc và LR 1e-4, nhưng cap6144 giữ 1.044/48 ví dụ train/heldout, cap8072 giữ 2.450/91. Không so trực tiếp hai loss heldout này. Bộ chung `outputs/v7-b-llm-common-heldout-01` đã chuẩn bị đúng 48 ví dụ thuộc 16 nguồn train-heldout, gồm 4 ví dụ ASR; chưa chạy model để so hai adapter. Trình so sánh CUDA đã có code và kiểm bốn layout bằng fixture; smoke thật sẽ chạy sau khi giao LLM nhanh, trên tài khoản được phép đang rảnh.

Bản nhanh sẽ gộp CPU trước, chuyển MLX4 cùng lượng tử control rồi giao FP16/MLX4 với cặp ASR2 theo BEST hiện tại. Exporter kiểm checkpoint có loss heldout nhỏ nhất, đúng update/attempt, cùng hash và provenance; CLI chuyển/đăng ký bắt buộc chỉ rõ ASR đi kèm. 491 unittest với DATA_ROOT cùng Ruff lint/format đã PASS; log `outputs/logs/v7-b-tests-17.log`.

ASR-mix4 đã render và audit: cap8072 có 712/2.984 lượt ASR trong train, heldout giữ nguyên byte. Chưa chọn cấu hình B1 và chưa gửi job mix. Biến thể LR5e-5 chỉ được gửi nếu lịch sử heldout B1 cho thấy tăng sớm. `training_render_needed` hiện false; nếu A bật cờ thì render prompt mới được ưu tiên. Nhánh B có 0 model bị A loại liên tiếp.

Notebook và dataset giữ private. Người dùng cần mở Share, thêm group Zalo AI Challenge 2026 quyền xem cho các mục trong `outputs/train-state.json` → `share_actions`; link đầy đủ chỉ lưu local.
