# HANDOFF Phiên 2 (Mac) — 2026-11-03T20:08:37+07:00, commit nền bafc3b0
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
M4 audio đang chạy: supervisor PID 62266, worker PID 62267; bắt đầu 2026-11-03T19:43:18+07:00.
Log outputs/logs/m4-l5-audio-v5-01-worker.log; output outputs/m4-l5-audio-v5-01.jsonl; dự kiến khoảng 40–45 phút, cập nhật theo tiến độ thật.
Cùng 152 dev-A, ASR 8-bit như BEST; chỉ thêm min-generation-seconds=3. Giữ source đang dùng bất biến.
M4 gold đã hoàn tất: 32,425856, delta +0,614035, CI [0; 1,622807], timeout 5→1. BEST chưa đổi.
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
Theo dõi M4 audio, chấm v5 latency khi đủ 152; giữ ASR 8-bit và mọi yếu tố khác như BEST.
M4 gold không cần chạy lại; CI lower bằng 0, không dùng làm lý do nới gate controller audio.
M4 gold giữ một journal row pending-completion lịch sử; kết quả cuối nằm trong summary đã liên kết.
Summary gold đã có, không ghi đè hoặc tạo summary thứ hai cho run này.
M4-L5-audio-v5-01 đang chạy, CHƯA có journal row; khi xong chấm một summary rồi thêm đúng một dòng.
Theo yêu cầu mới xử lý timeout: sau M4 ưu tiên M7 R1, rồi E13/E5a; M8 chỉ khi đủ điều kiện.
R1 staged tại outputs/m7-read-batch-prepared-v5-01/read-batch.patch; 361 tests và Ruff xanh; CHƯA sửa source đang chạy.
R1 chỉ gom read có argument đã có trước lượt sinh; vẫn chặn write, ID mới và result lỗi. Gate gold v4 iteration → audio v5 controller.
State giữ base/patch hash và lệnh R1, E13, E5a. Nếu BEST đổi, cập nhật cờ kế thừa trước launch; không chạy riêng mẫu đã soi để chọn kết quả.
## Ngân sách (dev-B x/6)
Dev-B 2/6; validation 0/2 thuộc Phiên 1. Không thêm held-out ở phiên này.
## Kết quả từ Phiên 1 đã đọc
CUDA có 11 run: bảy K3 lỗi, ba K1 lỗi; K5 smoke 5 update đã xong, adapter 5.046.272 tham số, chưa quality gate.
K5 PEFT đã có trong outputs/kaggle/k5-asr-s5-v51-01/results; chưa có checkpoint MLX hay đường Torch CPU/MPS đã kiểm.
Notebook public người dùng gửi: baseline Qwen3-4B, 132/634 timeout (20,82%), latency fail; khác BEST, không dùng public để tuning.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Không helper/subagent/AI khác. Chỉ lịch 15 phút được người dùng cho phép đã khôi phục sau resume.
## Việc người dùng làm
Chưa cần thao tác. Phiên tiếp tục làm việc theo yêu cầu resume mới; tôn trọng mọi pause/stop tiếp theo.
