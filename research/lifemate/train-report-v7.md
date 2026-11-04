# Cập nhật dừng phiên B — 2026-11-04T10:43:03+07:00

B và lịch B đã PAUSED theo yêu cầu; job Kaggle được giữ chạy.

- Main acc4 RUNNING lúc10:40, tiến độ log191/307; sau khi được tiếp tục phải kiểm terminal và checkpoint đúng provenance.
- Fast và ASR2 đã giao kaggle_source; chưa có đánh giá agent CUDA mới của A để chọn LLM.
- acc7 CPU/GPU smoke PASS T4×2 và Internet, quota hiển thị30h. acc6 CPU PASS, GPU ERROR thiếu nvidia-smi dù metadata T4×2; đã unavailable, cần kiểm phone/quyền GPU.
- Fast48 chưa push notebook; upload private dataset acc7 timeout55giây, chưa thấy dataset trong inventory; claim đã trả.
- Kiểm code gần nhất:499 unittest, Ruff lint/format343 file PASS. Không model run trên Mac.

# Báo cáo phiên B Train v7

Cập nhật 2026-11-04T06:45:28+07:00. ĐÃ DỪNG theo yêu cầu sau khi đọc follow-up Kaggle; heartbeat PAUSED. Phiên B chưa chạy hoặc push tác vụ mới.

| Run | Tài khoản | Tiến độ đã xác minh | Loss heldout được chọn | Giờ GPU của run | Bàn giao / kết quả |
|---|---|---|---|---|---|
| v6-ft-fast-epoch-01 | acc2 | COMPLETE, 131/131 update | 0,088440794; checkpoint-000131 | Train 5,7361 giờ; quota acc2 tổng 7,09 giờ | llm-ft-fast-01 đã giao FP16/MLX4; chờ A |
| v6-ft-main-epoch-01 | acc4 | RUNNING lúc 06:26; log gần nhất 108/307 update | Chờ kết quả terminal | Cập nhật sau job | Chưa giao LLM |
| v7-b-asr2-s5-01 | acc5 | COMPLETE, smoke 5 update | Chưa chọn bằng heldout | Khoảng 0,12 | Kiểm vận hành trước continuation |
| v7-b-asr2-epoch-01 | acc5 | COMPLETE, 792/792 update | 0,4519623816; checkpoint-792 | Khoảng 1,26 | asr-ft-epoch2-01 đã được A giữ |

Giờ GPU ASR là chênh lệch quota được làm tròn. acc2 còn 22,91 giờ và acc5 còn 27,64 giờ lúc 06:27; acc4 còn 27,69 giờ lúc 02:27 là số cũ. Thời gian train fast không phải quota chính xác từng job vì thiếu mẫu quota ngay trước job. Chưa dùng số cũ này để quyết định gửi job mới.

Model ASR đã giao gồm `models/v7-b-asr2-fp16-01` và `models/v7-b-asr2-8bit-01`, với hash và provenance trong `outputs/handoff/models.json`. Đã kiểm gộp đúng 196 lớp và đếm 782.426.112 tham số ASR. Tổng bảo thủ cùng LLM control là 5.471.715.840.

CPU152 cho CER 13,0063% và giữ 17/26 tên, so control 14,0752% và 15/26. A đo lại Mac ASR152: CER 12,8715%, tên 17/26. Audio agent152 của A đạt 18,283873 điểm, tăng 3,465577 điểm so L5; CI95 [−1,732340; 8,958893], timeout 1→2, empty đủ điểm 5→4. A giữ theo nhánh delta ≥2; kết quả CUDA chưa được suy ra từ phép đo Mac. Bằng chứng: `research/lifemate/v7-a1-asr2-agent-audio-summary.json` và journal A trên `origin/codex/lifemate-autopilot`.

Hai pipeline LLM dùng cùng nguồn train gốc và LR 1e-4, nhưng cap6144 giữ 1.044/48 ví dụ train/heldout, cap8072 giữ 2.450/91. Không so trực tiếp hai loss heldout này. Bộ chung `outputs/v7-b-llm-common-heldout-01` đã chuẩn bị đúng 48 ví dụ thuộc 16 nguồn train-heldout, gồm 4 ví dụ ASR; chưa chạy model để so hai adapter. Notebook private common-s2 đã chuẩn bị và kiểm bốn layout thật trước Ruff format; chưa upload/push, phải preflight lại hash cuối sau khi được resume.

Bản nhanh đã gộp CPU nice19, kiểm 124 lớp và chuyển MLX4 cùng lượng tử control; đã giao FP16/MLX4 với cặp ASR2 lúc 06:31:43. Registry giữ đầy đủ hash và provenance. FP16 có 4.539.265.536 tham số, MLX text 4.205.751.296; tổng MLX cùng ASR2 kể cả phụ lượng tử là 5.138.201.600. Chưa có kết quả audio của A. Exporter kiểm checkpoint có loss heldout nhỏ nhất, đúng update/attempt, cùng hash và provenance; CLI chuyển/đăng ký bắt buộc chỉ rõ ASR đi kèm. 491 unittest với DATA_ROOT cùng Ruff lint/format 329 file đã PASS; log `outputs/logs/v7-b-tests-20.log`.

ASR-mix4 đã render và audit: cap8072 có 712/2.984 lượt ASR trong train, heldout giữ nguyên byte. Chưa chọn cấu hình B1 và chưa gửi job mix. Biến thể LR5e-5 chỉ được gửi nếu lịch sử heldout B1 cho thấy tăng sớm. `training_render_needed` hiện false; nếu A bật cờ thì render prompt mới được ưu tiên. Nhánh B có 0 model bị A loại liên tiếp.

Notebook và dataset giữ private. Người dùng cần mở Share, thêm group Zalo AI Challenge 2026 quyền xem cho các mục trong `outputs/train-state.json` → `share_actions`; link đầy đủ chỉ lưu local.

Tại lúc dừng, selected checkpoint và hai model LLM đã xác minh đầy đủ. Tải các checkpoint fast còn lại đã dừng, giữ 48 file local và 2 partial; chưa audit đủ. CLI size không khớp bytes thật nên không dùng để xác nhận hoàn tất. Monitor cục bộ đã dừng; main giữ nguyên trạng thái lần kiểm 06:26.

Follow-up mới lưu tại `research/lifemate/codex-v7-B-kaggle-followup.md`: mọi model run và gộp adapter của B chuyển lên Kaggle acc2/acc4/acc5; bỏ yêu cầu MLX mới. Hai mục registry hiện chưa có `kaggle_source` đã xác minh. Bước ưu tiên sau khi được tiếp tục là notebook gộp FP16 trên Kaggle rồi công bố nguồn private cùng hash để A/C dùng trực tiếp. Mọi so sánh chất lượng mới phải cùng T4×2/dtype/pip; các số Mac ở trên chỉ là lịch sử.

Quota đo riêng theo yêu cầu người dùng lúc 04/11 06:46 VN: acc2 còn 22,91/30 giờ, acc4 còn 23,36/30 giờ, acc5 còn 27,64/30 giờ; tổng 73,91 giờ. API ghi reset 07/11 07:00 VN. Phiên và heartbeat vẫn PAUSED; không kiểm status hay chạy job mới.
