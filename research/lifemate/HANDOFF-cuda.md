# HANDOFF Phiên 1 (CUDA) — 03/11/2026, commit nền e3013c1
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
K3: acc2/acc3 đã push kernel private version 1 lúc 16:32:48/16:32:54 VN; chưa đọc trạng thái GPU.
Slug lần lượt lifemate-run-k3-e5-lr1e4-v5-01 và lifemate-run-k3-e5-lr5e5-v5-01; kiểm sau 16:42:54.
K1: gói audio B0/B1 bản 02 không weights đã chuẩn bị; bản 01 lỗi lint, giữ nguyên archive.
K1 dataset đang upload trên acc1; chưa push kernel. K5 đang chuẩn bị nguồn train-only.
## Best đang đóng gói (theo BEST.json, commit)
C1+L3+E5 theo BEST.json; native, block-repeated-calls, bank E5, budget 2048; chưa adapter.
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
Chưa đo CUDA. Mac gold 31,811821; audio 14,442356; P95 30,0176 giây, timeout 8/152.
## Task đã xong (mỗi task một dòng, kèm số chính)
K0 truy cập: CLI 2.2.5, 5/5 tài khoản qua kernels list; tất cả token có mode 600.
K0 đã commit cc5d456 và push; draft PR riêng #8 vào main. 345 unittest + Ruff xanh.
K3 chuẩn bị: 2450 train + 91 heldout từ train gốc, LR 1e-4/5e-5; kiểm hash Hub đúng pin.
Kiểm hiện tại: 349 unittest với LIFEMATE_DATA_ROOT; không chạy model trên Mac.
K1 CPU: NaN/overflow guard cho LLM/ASR, dừng sau prefix5 lỗi, subset dev-A không áp dụng test.
351 unittest và 2 kiểm numerical bằng tensor CPU; đây chưa là bằng chứng CUDA/quality.
## Task kế tiếp
HTTP 409 đã rõ: title kernel trùng dataset; đổi riêng title/slug kernel, giữ nguyên thí nghiệm.
Theo dõi K3 cách ít nhất 10 phút, tải kết quả khi xong; chuẩn bị K5 trong lúc đợi.
Chuẩn bị K1/K2 audio cùng 152 ID, tải weights trên Kaggle; giữ gold local theo mục 1.2.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Quota lúc thiết lập: acc1 2,46/30 giờ; acc2–acc5 0/30 giờ. K3 acc2/acc3 đã gửi chạy, dtype/GPU thực chờ log.
## Validation (y/2)
0/2; chỉ mở sau khi có ứng viên đủ số CUDA dev-A audio.
## Đã bỏ qua vì bị cấm
Không upload gold dev/validation, nhãn/final_state, weights Mac; không chạy model Mac.
Job C1+L3 cũ là đối chứng; package E5 cũ chứa weights nên không upload theo v5.
Không helper, chi tiền, public, portal, Drive, merge main hoặc force-push.
Ngoại lệ người dùng mới: lịch ti-p-t-c-c-ng-vi-c-lifemate gửi đúng "tiếp tục công việc" mỗi 15 phút vào chat Phiên 1; tôn trọng stop/pause mới.
Người dùng đã xác nhận lại chat này là Phiên 1; không chuyển sang nhánh Mac.
## Việc người dùng làm
Chưa cần thao tác; sẽ ghi rõ nếu dataset private cần cấp quyền xem giữa các tài khoản.
