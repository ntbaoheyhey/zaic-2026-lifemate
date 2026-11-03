# HANDOFF Phiên 2 (Mac) — 2026-11-03T19:13:06+07:00, commit nền 9d3c1e2
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
Người dùng đã yêu cầu resume. user_paused=false; tiếp tục M4 với đúng provenance đã lưu.
M4 gold đang chạy: supervisor PID 44964, worker PID 44965; bắt đầu 2026-11-03T19:04:14+07:00.
Log outputs/logs/m4-l5-gold-v5-01-worker.log; output outputs/m4-l5-gold-v5-01.jsonl; đã xong 45/152, còn khoảng 31 phút.
Đã xác minh source/command/data/IDs/model/few-shot khớp; 14 cặp hoàn tất được giữ nguyên, repairs=0.
Lịch 15 phút đã ACTIVE với nội dung hiện lưu; lịch cũ 30 phút và một giờ vẫn PAUSED.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST vẫn C1+L3+E5: native, block-repeated-calls, bank outputs/e5-fewshot-bank-v4-02, budget 2.048 token.
LLM Qwen3.5-4B MLX 4-bit; ASR Qwen3-ASR 0.6B MLX 8-bit, Vietnamese; không context/postprocess/adapter.
Gold 31,811821; audio 14,442356; timeout 8/152, P95 audio 30,0176 giây.
Training bundle outputs/e5-training-bundle-v4-01 có 2.450 train + 91 loss-heldout; chưa cần render lại.
## Task đã xong (mỗi task một dòng, kèm số chính)
M0: v5 gates giữ legacy/v3/v4; state 11 khóa, archive v4 nguyên vẹn; BEST đúng cấu hình.
M1: 152 ID, 40 mẫu giảm; CER 20,6708%, mất 15/26 slot tên/chuỗi.
M2 control: 534 transcript khớp E5; recall tên/chuỗi 11/26, P95 ASR 1,7761 giây.
A1 bf16 qua ASR filter: CER 20,6176%, recall 11/26; sau đó trượt agent gate ở M3.
A2 context dài bị loại vì P95; A2-short bị loại vì CER tăng lên 22,3103%.
M3 đủ 152 audio: 15,911654, delta +1,469298, CI95 [−0,768405; 4,147165], timeout 9, lỗi thực thi 0.
M3 discard theo v5; BEST không đổi. Summary research/lifemate/m3-a1-audio-v5-summary.json.
M4 L5 code/test và gold smoke 10 đã qua; full gold từng pause ở 14/152 và đang resume đúng run ID.
M5 E13 prompt và renderer có code/test, mặc định tắt; chưa chạy model.
M6 E5a bank có 530 train với T009 ASR, tối đa 892 token; giữ context/call/result/ranking, chưa evaluation.
Bộ chấm chỉ dùng gold filter của cùng candidate/code/config/control để nới gate audio; không sửa source model đang chạy.
Kiểm trước khi lưu: 350 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format xanh.
## Task kế tiếp và hàng đợi
Theo dõi M4 gold; giữ source đang dùng bất biến và cập nhật trực tiếp, không khởi thêm model.
M4 gold resume dùng đúng command của queue M4-L5-gold-v5-01; không đổi source/model/data/IDs/flags.
Run này ĐÃ CÓ một journal row pending-completion; không thêm dòng thứ hai khi resume hoặc chấm xong.
Khi đủ 152, tạo một summary: research/lifemate/m4-l5-gold-v5-summary.json với --input-mode gold --gate latency.
Sau gold, chạy queue M4-L5-audio-v5-01 với ASR 8-bit; quyết định bằng v5 latency trên audio.
Sau M4: M5 E13 audio, M6 E5a audio, M7 controller và M8 nếu đủ điều kiện.
E5 audio không cắt token 0/441; nhóm mất điểm khác chỉ một mẫu optional thừa. Chọn M7 sau E13/E5a; E14/E15 còn thiếu bằng chứng.
## Ngân sách (dev-B x/6)
Dev-B 2/6; validation 0/2 thuộc Phiên 1. Không thêm held-out ở phiên này.
## Kết quả từ Phiên 1 đã đọc
CUDA có năm run: hai K3 lỗi trước load, hai K3 smoke OOM, một K1 audio lỗi trước load; chưa có số chất lượng/latency.
Chưa có outputs/kaggle/k5-*/results/. Không sửa nhánh, file hoặc .worktrees/ của Phiên 1.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Không helper/subagent/AI khác. Chỉ lịch 15 phút được người dùng cho phép đã khôi phục sau resume.
## Việc người dùng làm
Chưa cần thao tác. Phiên tiếp tục làm việc theo yêu cầu resume mới; tôn trọng mọi pause/stop tiếp theo.
