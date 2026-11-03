# HANDOFF Phiên 1 (CUDA) — 03/11/2026 19:12 VN, commit nền fb3545b
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
Người dùng đã xác nhận lại tiếp tục Phiên 1; giữ nguyên job Mac của Phiên 2 và không điều khiển Safari.
Ba notebook private version 1 đã được Kaggle nhận; chưa có số đo CUDA hoàn tất.
K3 acc2: notebook-zaic26-k3-e5-lr1e4-v5-03, gửi 19:04:03 VN; kiểm từ 19:14:03.
K3 acc3: notebook-zaic26-k3-e5-lr5e5-v5-03, gửi 19:07:22 VN; kiểm từ 19:17:22.
K1 acc1: notebook-zaic26-k1-e5-audio-backends-v5-03, gửi 19:07:25 VN; kiểm từ 19:17:25.
Thời gian xong chưa biết; state đã đối chiếu cả ba log push để tránh gửi trùng.
Bản 03 sửa native FP16/hai GPU cho K3 và đầu vào archive/payload cho K1.
Lịch 15 phút giữ nguyên; CLI/CPU local tiếp tục, không inference hoặc train trên Mac.
## Best đang đóng gói (theo BEST.json, commit)
C1+L3+E5; remote BEST c90644b, native, block-repeated-calls, bank E5, budget 2048.
Không adapter, ASR context/postprocess none. Không inference/train trên Mac.
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
Chưa có quality/latency CUDA. K3 lỗi: Tesla T4, torch.bfloat16; base 4.539.265.536, adapter 16.232.448 tham số.
Mac gold 31,811821; audio 14,442356; P95 30,0176 giây, timeout 8/152.
## Task đã xong (mỗi task một dòng, kèm số chính)
K0: CLI 2.2.5, 5/5 tài khoản dùng được, token mode 600; draft PR #8.
K3 dữ liệu: 2450 train + 91 heldout, LR 1e-4/5e-5; pin/hash HF giữ nguyên.
Bản 03 dùng FP16 trên T4 theo compute capability, model-parallel giữ nguyên layer và embedding/head cùng GPU0.
K1 nhận archive hoặc payload đã giải nén, từ chối input mơ hồ; cùng 20 ID audio cho B0/B1.
Kiểm: 361 unittest với PYTHONPATH=src và LIFEMATE_DATA_ROOT, 3 kiểm loss tensor CPU, Ruff xanh.
Năm lượt Kaggle lỗi đã có đúng một journal row mỗi lượt, chưa có adapter được chấp nhận.
K5 bundle CPU: 972 nguồn/3166 audio train, 108 nguồn/350 audio heldout, không hash audio trùng giữa hai phần.
Trainer Qwen chính thức đã ghim; K5 còn cần LoRA và tích hợp runtime, chưa chạy model.
## Task kế tiếp
Theo dõi ba job bản 03 cách ít nhất 10 phút; tải results vào thư mục riêng, chấm và ghi đúng một journal row mỗi run.
Giữ nguyên output cũ; theo dõi job cách ít nhất 10 phút. K5 trainer làm khi GPU chạy.
K2 đủ 152 audio sau khi chọn backend; gold giữ local theo mục 1.2.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Quota thiết lập: acc1 2,46/30 giờ; acc2–acc5 0/30 giờ; cần cập nhật sau các lượt lỗi.
K3 acc2/acc3 và K1 acc1 bản 03 đã gửi; quota sẽ kiểm lại cùng trạng thái job.
## Validation (y/2)
0/2; chỉ mở sau khi có ứng viên đủ số CUDA dev-A audio.
## Đã bỏ qua vì bị cấm
Không upload gold dev/validation, nhãn/final_state hoặc weights Mac; không helper, chi tiền, public, portal, Drive.
Không merge main, force-push, chạy model Mac. Lịch 15 phút là ngoại lệ trước, tôn trọng stop/pause mới.
Chat này là Phiên 1; chỉ thị Phiên 2 tự đính kèm không chuyển vai trò.
## Việc người dùng làm
Ba dataset đã ở nhóm Zalo AI Challenge 2026 private; notebook cần owner sharing, CLI public không có trường đó.
Không tự bật lại Safari. Tất cả notebook private, tên theo [Notebook]ZAIC26_ và dưới 50 ký tự.
