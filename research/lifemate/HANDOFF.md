# HANDOFF Phiên 2 (Mac) — 2026-11-03T19:42:59+07:00, commit nền d12ee23
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
M4 gold đã hoàn tất 152/152 lúc 19:42:26; supervisor/worker cũ đã thoát, returncode=0.
Điểm 32,425856, delta +0,614035, CI95 [0; 1,622807]; timeout 5→1, P95 29,3629→27,6988 giây.
Qua latency gold; chỉ diagnostic. BEST chưa đổi, đang chuẩn bị full audio đúng queue.
Output outputs/m4-l5-gold-v5-01.jsonl; summary research/lifemate/m4-l5-gold-v5-summary.json.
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
M4 L5 gold smoke và full 152 đã xong; giữ nguyên một journal row đã có và provenance khi resume.
M5 E13 prompt và renderer có code/test, mặc định tắt; chưa chạy model.
M6 E5a bank có 530 train với T009 ASR, tối đa 892 token; giữ context/call/result/ranking, chưa evaluation.
Bộ chấm chỉ dùng gold filter của cùng candidate/code/config/control để nới gate audio; không sửa source model đang chạy.
Kiểm trước khi lưu: 350 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format xanh.
## Task kế tiếp và hàng đợi
Chạy M4 audio ngay sau commit/push kết quả gold; giữ ASR 8-bit và mọi yếu tố khác như BEST.
M4 gold không cần chạy lại; CI lower bằng 0, không dùng làm lý do nới gate controller audio.
M4 gold giữ một journal row pending-completion lịch sử; kết quả cuối nằm trong summary đã liên kết.
Summary gold đã có, không ghi đè hoặc tạo summary thứ hai cho run này.
Queue M4-L5-audio-v5-01 sẵn sàng; quyết định giữ/bỏ bằng v5 latency trên 152 audio.
Sau M4: M5 E13 audio, M6 E5a audio, M7 controller và M8 nếu đủ điều kiện.
E5 audio không cắt token 0/441; nhóm mất điểm khác chỉ một mẫu optional thừa. Chọn M7 sau E13/E5a; E14/E15 còn thiếu bằng chứng.
## Ngân sách (dev-B x/6)
Dev-B 2/6; validation 0/2 thuộc Phiên 1. Không thêm held-out ở phiên này.
## Kết quả từ Phiên 1 đã đọc
CUDA có tám run lỗi: hai K3 trước load, bốn K3 smoke OOM, K1 trước load và tokenizer; chưa có số chất lượng/latency.
Chưa có outputs/kaggle/k5-*/results/. Không sửa nhánh, file hoặc .worktrees/ của Phiên 1.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Không helper/subagent/AI khác. Chỉ lịch 15 phút được người dùng cho phép đã khôi phục sau resume.
## Việc người dùng làm
Chưa cần thao tác. Phiên tiếp tục làm việc theo yêu cầu resume mới; tôn trọng mọi pause/stop tiếp theo.
