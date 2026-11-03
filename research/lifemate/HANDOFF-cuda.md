# HANDOFF Phiên 1 (CUDA) — 03/11/2026, commit nền e3013c1
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
K3: hai job train-only E5 đã đóng băng; chuẩn bị upload và chạy private trên acc2/acc3.
## Best đang đóng gói (theo BEST.json, commit)
C1+L3+E5 theo BEST.json; native, block-repeated-calls, bank E5, budget 2048; chưa adapter.
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
Chưa đo CUDA. Mac gold 31,811821; audio 14,442356; P95 30,0176 giây, timeout 8/152.
## Task đã xong (mỗi task một dòng, kèm số chính)
K0 truy cập: CLI 2.2.5, 5/5 tài khoản qua kernels list; tất cả token có mode 600.
K0 đã commit cc5d456 và push; draft PR riêng #8 vào main. 345 unittest + Ruff xanh.
K3 chuẩn bị: 2450 train + 91 heldout từ train gốc, LR 1e-4/5e-5; kiểm hash Hub đúng pin.
Kiểm hiện tại: 349 unittest với LIFEMATE_DATA_ROOT; không chạy model trên Mac.
## Task kế tiếp
Upload và chạy k3-e5-lr1e4-v5-01 / k3-e5-lr5e5-v5-01, smoke50 rồi resume một epoch.
Chuẩn bị K1/K2 audio cùng 152 ID, tải weights trên Kaggle; giữ gold local theo mục 1.2.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
acc1 dùng được: 2,46/30 giờ; acc2–acc5 dùng được: 0/30 giờ. Chưa có job của phiên này.
## Validation (y/2)
0/2; chỉ mở sau khi có ứng viên đủ số CUDA dev-A audio.
## Đã bỏ qua vì bị cấm
Không upload gold dev/validation, nhãn/final_state, weights Mac; không chạy model Mac.
Job C1+L3 cũ là đối chứng; package E5 cũ chứa weights nên không upload theo v5.
Không helper, lịch định kỳ, chi tiền, public, portal, Drive, merge main hoặc force-push.
## Việc người dùng làm
Chưa cần thao tác; sẽ ghi rõ nếu dataset private cần cấp quyền xem giữa các tài khoản.
