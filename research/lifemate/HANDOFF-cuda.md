# HANDOFF Phiên 1 (CUDA) — 03/11/2026 19:57 VN, commit nền 17769af
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
Tiếp tục CUDA theo v5.1; người dùng đã dừng trình duyệt và yêu cầu bỏ qua điều tra sharing.
K1 smoke 01 lỗi OOM 2,13 GiB trên T4; tokenizer đã sửa, giữ nguyên hai outcome (một timeout, một lỗi).
Smoke02 SDPA tiết kiệm bộ nhớ đã qua preflight bốn bố cục; có flag tắt mặc định và kiểm CPU tương đương.
K3 smoke5 cap6144 lỗi device tại norm đầu decoder; chưa tới optimizer update, không nâng bậc OOM.
K5 smoke5 COMPLETE, checkpoint đã tải; hiện không còn job GPU đang chạy theo status cuối.
## Best đang đóng gói (theo BEST.json, commit)
C1+L3+E5, c90644b; remote BEST không đổi. Native, block-repeated-calls, bank E5/2048.
Mac gold 31,811821; audio 14,442356; P95 30,0176 giây, timeout 8/152.
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
Chưa có phép đo quality CUDA hoàn tất. K1 FP16/T4: smoke01 timeout 1/2, lỗi 1/2.
K5 T4 FP16: 5 update, 31,89195 giây, peak 2,03759 GiB; loss finite, chưa CER/recall.
K5 base 782.426.112 và adapter 5.046.272 tham số; đây chỉ là smoke, chưa giữ adapter.
## Task đã xong (mỗi task một dòng, kèm số chính)
K0: CLI 2.2.5, 5 tài khoản dùng được; draft PR #8.
V5.1 đã lưu, AGENTS có quyền ghi đè; giữ các luật v5 còn lại.
K1 sửa BatchEncoding; preflight thật đủ bốn bố cục cho K1/K3/K5 trước push.
K1 có backend SDPA opt-in, lặp K/V để tránh GQA math fallback; hai kiểm tensor CPU qua.
K2 có flag 152 ID/backend; K1 có tổng hợp parity/latency, không chạy lại mẫu để chọn output.
K3 cap 6144 giữ 1044 train/48 heldout; bỏ 1347 gold+59 ASR train và 43 gold heldout.
K5 dữ liệu T009 giữ 3166 train/350 heldout từ 972/108 nguồn; smoke5 có checkpoint-5 để resume.
Journal có 11 run, đúng một dòng mỗi run; không ghi đè outcome hoặc chạy lại T009.
377 unittest với LIFEMATE_DATA_ROOT, Ruff, tokenizer CPU, bốn kiểm mask/gradient ASR xanh.
## Task kế tiếp
K1 smoke02 ≤15 phút qua mới gửi full20; sau đó K2 đủ 152 audio trước gold.
K3 đã sửa map không chồng root/decoder, giữ cap6144 và mọi layer/hyperparameter; chuẩn bị smoke5 mới.
K5 resume checkpoint-5 trong job full mới sau K1 được gửi; kiểm đầy đủ provenance và RNG/optimizer.
Acc3 tiếp tục chờ acc2 qua 50 update. K10 chỉ sau K7 và khi người dùng nhắn đúng train full.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Acc1 4.36/30; acc2 0.2/30; acc3 0,16/30; acc5 0.18/30 giờ; acc4 chưa dùng.
Quota reset 07/11 07:00 VN; một job GPU mỗi tài khoản; không gửi train dài khi còn dưới 3 giờ.
## Validation (y/2)
0/2. Chưa mở; không dùng dev-B của Phiên 2.
## Đã bỏ qua vì bị cấm
Không model Mac, helper, merge main, force-push, trả phí, public, portal hoặc Drive.
Không điều khiển trình duyệt. Người dùng vừa bảo bỏ qua sharing; dừng điều tra endpoint.
Giữ lịch 15 phút hiện có, tôn trọng stop/pause mới; không tạo lịch khác.
## Việc người dùng làm
Sharing notebook/dataset còn pending trong cuda-state/group_sharing; người dùng yêu cầu bỏ qua lúc này.
Không cần thao tác để các job private tiếp tục. Chưa có bundle để nộp portal.
