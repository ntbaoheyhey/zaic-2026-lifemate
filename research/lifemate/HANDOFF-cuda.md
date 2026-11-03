# HANDOFF Phiên 1 (CUDA) — 03/11/2026 19:31 VN, commit nền cf7af3e
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
Đã nhận v5.1; làm một mình trong worktree CUDA. Không điều khiển trình duyệt.
Ba job bản 03 đều ERROR theo kernels status; không push lại hoặc gửi trùng.
K1 sửa lỗi Transformers 5.13 trả BatchEncoding: backend yêu cầu return_dict=False.
369 unittest và Ruff xanh; chuẩn bị smoke mới 2 mẫu trước lượt đủ 20 mẫu.
## Best đang đóng gói (theo BEST.json, commit)
C1+L3+E5, c90644b; remote BEST kiểm lại không đổi. Native, block-repeated-calls, bank E5/2048.
Mac gold 31,811821; audio 14,442356; P95 30,0176 giây, timeout 8/152.
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
Chưa có phép đo chất lượng hoàn tất. K1 bản 03 load được model FP16/T4 nhưng 5 lỗi backend.
K3 bản 03 acc2/acc3: FP16, hai T4, OOM SDPA GPU0; chưa qua smoke50.
## Task đã xong (mỗi task một dòng, kèm số chính)
K0: CLI 2.2.5, 5 tài khoản dùng được; draft PR #8.
Lưu prompt v5.1 và quyền ghi đè trong AGENTS.md; giữ các luật v5 còn lại.
K1 xác định lỗi kiểu trả về tokenizer, regression CPU đã qua, không load model trên Mac.
Preflight dùng đúng cell setup notebook: archive, giải nén và mỗi trường hợp lồng thêm cấp.
Kiểm manifest, hash, allowlist, cấu hình; từ chối thiếu/thừa file hoặc input mơ hồ.
Journal hiện có 8 run, mỗi run đúng một dòng; giữ nguyên lịch sử và output cũ.
K5 dữ liệu giữ 972 nguồn/3166 audio train, 108 nguồn/350 audio heldout; trainer CPU đang soạn.
## Task kế tiếp
K1 smoke mới ≤15 phút qua mới gửi full; sau đó K2 đủ 152 audio trước gold.
K3 acc2 thử bậc 2: cap 6144, bỏ nguyên ví dụ dài và đếm theo nguồn gold/ASR.
Acc3 chờ acc2 qua smoke50. K5 chạy acc5 sau preflight và smoke5 riêng.
K4 → K6 → K7 → K8 sau khi có số CUDA; K10 chỉ khi người dùng nhắn đúng train full.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Quota CLI: acc1 4,20/30; acc2 0,15/30; acc3 0,16/30 giờ. Reset 07/11 07:00 VN.
Acc4/acc5 chưa có job GPU; sẽ kiểm quota/status trước push. State không còn job đang chạy.
## Validation (y/2)
0/2. Chưa mở; không dùng dev-B của Phiên 2.
## Đã bỏ qua vì bị cấm
Không model Mac, helper, merge main, force-push, trả phí, public, portal hoặc Drive.
Giữ lịch 15 phút hiện có và tôn trọng stop/pause mới. Không tạo lịch khác.
Gold dev-A private được v5.1 cho phép; nhãn/final_state và gold dev-B/validation vẫn cấm.
## Việc người dùng làm
Ba dataset K1/K3 đã chia sẻ group; notebook cũ chưa xác minh. State có group_sharing.
Mỗi notebook/dataset mới sẽ có link và yêu cầu mở Share, thêm group Zalo AI Challenge 2026 (quyền xem).
