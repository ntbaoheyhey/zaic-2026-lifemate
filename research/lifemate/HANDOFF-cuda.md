# HANDOFF Phiên 1 (CUDA) — 03/11/2026 17:12 VN, commit nền 95fd861
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
Ba job bản 02 đã ERROR, results tải đủ. Chưa có job GPU mới đang chạy.
K3 acc2/acc3 OOM trên một T4: cần thêm 3,36 GiB. PyTorch chọn BF16 mô phỏng trên SM75.
K1 acc1 dừng trước model load: Kaggle giải nén archive thành payload nên không còn bundle.tar.gz.
Bản 03 đã sửa input, native dtype và chia layer hai GPU; sắp version dataset rồi push.
Safari vẫn dừng điều khiển; chỉ dùng CLI và CPU local.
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
Commit/push code; version ba dataset hiện có để giữ quyền nhóm và lịch sử, rồi push ba notebook bản 03.
Giữ nguyên output cũ; theo dõi job cách ít nhất 10 phút. K5 trainer làm khi GPU chạy.
K2 đủ 152 audio sau khi chọn backend; gold giữ local theo mục 1.2.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Quota thiết lập: acc1 2,46/30 giờ; acc2–acc5 0/30 giờ; cần cập nhật sau các lượt lỗi.
K3 acc2/acc3 và K1 acc1 bản 02 đã kết thúc; bản 03 chưa gửi.
## Validation (y/2)
0/2; chỉ mở sau khi có ứng viên đủ số CUDA dev-A audio.
## Đã bỏ qua vì bị cấm
Không upload gold dev/validation, nhãn/final_state hoặc weights Mac; không helper, chi tiền, public, portal, Drive.
Không merge main, force-push, chạy model Mac. Lịch 15 phút là ngoại lệ trước, tôn trọng stop/pause mới.
Chat này là Phiên 1; chỉ thị Phiên 2 tự đính kèm không chuyển vai trò.
## Việc người dùng làm
Ba dataset đã ở nhóm Zalo AI Challenge 2026 private; notebook cần owner sharing, CLI public không có trường đó.
Không tự bật lại Safari. Tất cả notebook private, tên theo [Notebook]ZAIC26_ và dưới 50 ký tự.
