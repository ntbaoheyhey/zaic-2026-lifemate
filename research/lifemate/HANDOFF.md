# HANDOFF Phiên 2 (Mac) — 2026-11-03T17:04:06+07:00, commit nền b6320df
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
M4 full gold đang chạy: supervisor PID 37881, worker PID 37882, bắt đầu 2026-11-03T17:02:50+07:00.
Log outputs/logs/m4-l5-gold-v5-01-worker.log; output outputs/m4-l5-gold-v5-01.jsonl; dự kiến khoảng 40 phút.
Nguồn chỉ thị v5 Phiên 2; user_paused=false. Người dùng yêu cầu giữ phiên hoạt động và cập nhật job trực tiếp.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST vẫn C1+L3+E5: native, block-repeated-calls, bank outputs/e5-fewshot-bank-v4-02, budget 2.048 token.
LLM Qwen3.5-4B MLX 4-bit; ASR Qwen3-ASR 0.6B MLX 8-bit, Vietnamese; không context/postprocess/adapter.
Gold 31,811821; audio 14,442356; timeout 8/152, P95 audio 30,0176 giây.
Training bundle outputs/e5-training-bundle-v4-01: 2.450 train + 91 loss-heldout; chưa cần render lại.
## Task đã xong (mỗi task một dòng, kèm số chính)
M0: v5 gates giữ legacy/v3/v4; state 11 khóa, archive v4 nguyên vẹn; BEST đúng cấu hình.
M1: 152 ID, 40 mẫu giảm; CER 20,6708%, WER 36,5317%, mất 15/26 slot tên/chuỗi.
M2 control: 534 transcript khớp E5; recall tên/chuỗi 11/26, P95 ASR 1,7761 giây.
A1 bf16: CER 20,6176%, recall 11/26, P95 2,8282; qua ASR filter, sau đó trượt agent gate M3.
A2 context 2.048 ký tự: CER 20,5705%, recall 13/26, P95 3,1548; discard vì chậm hơn guard.
A2-short 512 ký tự: CER 22,3103%, recall 14/26, P95 2,3322; discard vì CER tăng.
M3 audio bf16: 15,911654, delta +1,469298, CI95 [−0,768405; 4,147165], timeout 9, lỗi thực thi 0.
M3 empty tăng 5→6; các guard qua nhưng điểm không đạt nhánh CI hoặc delta ≥2. BEST không đổi.
M3 summary: research/lifemate/m3-a1-audio-v5-summary.json; một journal row cho full run, không chạy lại.
M4: code đúng base hashes và smoke 10 đã qua; ngưỡng 3 giây giữ nguyên, chưa full evaluation.
M5 CPU: E13 asr-aware-prompt và renderer có code/test; mặc định tắt, chưa model evaluation.
M6 CPU: outputs/e5a-audio-fewshot-v5-01 có 530 train với T009 ASR, tối đa 892 token; chưa agent evaluation.
E5a giữ context/call/result/ranking; T009 không chạy lại. Các source đang dùng phải bất biến.
Kiểm mới nhất: 348 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format xanh.
## Task kế tiếp và hàng đợi
M4 L5 gold smoke 10 → full gold 152 → full audio 152; audio chọn bằng v5 latency, control là BEST hiện tại.
Sau M4: M5 E13 audio, M6 E5a audio, M7 controller và M8 nếu best tăng ít nhất 3 điểm audio.
Chấm gold: summarize_v5_run.py --candidate outputs/m4-l5-gold-v5-01 --run-id M4-L5-gold-v5-01 --input-mode gold --gate latency --output research/lifemate/m4-l5-gold-v5-summary.json.
Sau gold: chạy queue M4-L5-audio-v5-01 với ASR 8-bit; chấm bằng --gate latency, một summary cho mỗi run.
M4 gold là số chẩn đoán; lựa chọn latency cuối cần audio theo mục M4 và luật 2.2.4.
A3 đã Vietnamese/greedy, không beam và không gần cap; A4 chưa đủ bằng chứng, A5 đã dedup.
E14 chưa thấy trigger trong 309 kết quả tool E5; E15 không có lỗi parser/blank ở 22 mẫu không call.
## Ngân sách (dev-B x/6)
Dev-B 2/6; validation 0/2 thuộc Phiên 1. Không dùng held-out cho M0–M3.
## Kết quả từ Phiên 1 đã đọc
Đã fetch origin/codex/lifemate-cuda. Journal có hai run K3, đều failed-before-model-load; chưa có số GPU.
Chưa có outputs/kaggle/k5-*/results/. Không sửa nhánh, file hoặc .worktrees/ của Phiên 1.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Lịch cũ 30 phút và một giờ PAUSED; lịch lifemate-ti-p-t-c-m-i-15-ph-t ACTIVE theo yêu cầu mới.
Lịch mới gửi đúng "tiếp tục công việc"; tôn trọng stop/pause mới. Không helper/subagent/AI khác.
## Việc người dùng làm
Chưa cần thao tác. Giữ phiên hoạt động theo yêu cầu và tiếp tục M4 sau commit/push kết quả M3.
