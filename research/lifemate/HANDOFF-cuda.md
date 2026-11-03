# HANDOFF Phiên 1 (CUDA) — 03/11/2026 20:52 VN, commit nền 2d3b1bd
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
Tiếp tục CUDA theo v5.1; người dùng đã dừng trình duyệt và yêu cầu bỏ qua sharing.
Acc1 đã gửi K1 L5/FLA-only lúc 20:44:30; kiểm từ 20:54:30, timeout 15 phút.
Acc2 K3 NF4 RUNNING lúc 20:44:46; kiểm từ 20:54:46, timeout job 15 phút.
Acc5 K5 resume RUNNING lúc 20:42:59; kiểm tiếp từ 20:52:59, timeout job 3 giờ.
Acc3 đã gửi k5-asr-heldout-b0-v51-01 lúc 20:50:18; kiểm từ 21:00:18, timeout 1 giờ.
Đây là thời điểm gửi, chưa xác nhận thời điểm bắt đầu GPU; không push trùng.
## Best đang đóng gói (theo BEST.json, commit)
BEST mới C1+L3+E5+L5, 9bd7c5f; min-generation-seconds=3, các cờ/bank E5 giữ nguyên.
Mac gold 32,425856; audio 14,818296; P95 28,0554 giây, timeout 1/152. Chưa suy sang CUDA.
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
Chưa có quality CUDA. K1 smoke02: P95 30,28883 giây, timeout 2/2, execution error 0.
Không thấy OOM ở smoke02, nhưng thiếu peak và đầu ra hữu hạn; chưa đạt smoke, B1 chưa chạy.
K5 T4 FP16: 5 update, 31,89195 giây, peak 2,03759 GiB; chưa CER/recall.
K5 base 782.426.112 và adapter 5.046.272 tham số; đây chỉ là smoke, chưa giữ adapter.
## Task đã xong (mỗi task một dòng, kèm số chính)
K0: CLI 2.2.5, 5 tài khoản dùng được; draft PR #8.
V5.1 đã lưu; ưu tiên K1 rồi K2 audio. Preflight thật bốn bố cục trước mỗi notebook mới.
K1 sửa BatchEncoding; SDPA memory-efficient opt-in đã kiểm CPU, giữ mặc định auto.
K1 đổi sang best L5, FLA 0.6.0 + convolution Torch fallback; ghi rõ backend b1-fla.
K3 cap6144 giữ 1044 train/48 heldout; bỏ 1347 gold+59 ASR train và 43 gold heldout.
K3 map không chồng đã qua forward; bậc NF4 giữ GPU/cap/layer/LR, compute FP16 và LoRA FP32.
K5 resume checkpoint-5 đã kiểm trainer/data/config cùng optimizer/scheduler/scaler/RNG.
K5 input eval chỉ ID/audio: 108 nguồn/350 audio heldout train, 152 nguồn/534 audio dev-A.
Acc3 ASR base smoke COMPLETE: 2/2 nguồn, peak 1,52844 GiB; chuẩn bị đủ heldout train.
Scorer ASR local kiểm cùng GPU/dtype/source; chưa có quality eval hoặc adapter được giữ.
Journal có 15 run; không ghi đè outcome hoặc chạy lại T009.
403 unittest với LIFEMATE_DATA_ROOT và Ruff xanh; các kiểm CPU trước vẫn giữ.
Checklist/triển khai đã sửa đúng E5, K1/K2/K7/K10; image v4 chưa tương đương CUDA 2.11.
## Task kế tiếp
K1 B1 smoke qua mới gửi full20, rồi K2 đủ 152 audio trước gold.
K3 smoke5 qua thì resume 50 update acc2; acc3 tiếp tục chờ mốc 50 update.
K5 train trên 3166 audio train gốc; sau đó smoke/eval ASR heldout, dev-A và agent audio.
K10 chỉ sau K7 và khi người dùng nhắn đúng train full; chưa được kích hoạt.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Acc1 4,76/30; acc2 0,29/30; acc3 0,20/30; acc5 0,18/30 giờ; acc4 chưa dùng.
Quota này trước các job mới; cập nhật sau khi hoàn tất. Reset 07/11 07:00 VN.
Một job GPU/tài khoản; không gửi train dài khi quota còn dưới 3 giờ.
## Validation (y/2)
0/2, chưa mở; không dùng dev-B của Phiên 2.
## Đã bỏ qua vì bị cấm
Không model Mac, helper, merge main, force-push, trả phí, public, portal hoặc Drive.
Không mở tab ngoài hoặc điều khiển trình duyệt; dùng CLI/API. Sharing deferred, giữ private.
Người dùng đã xoá lịch 15 phút lúc 20:32 VN; tool xác nhận deleted, không tạo lại.
## Việc người dùng làm
Sharing deferred trong cuda-state/group_sharing; không cần thao tác để job private tiếp tục.
Chưa có bundle đã đo để nộp portal.
