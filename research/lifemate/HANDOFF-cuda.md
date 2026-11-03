# HANDOFF Phiên 1 (CUDA) — 03/11/2026 19:40 VN, commit nền dacdee0
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
Đã nhận v5.1; làm một mình trong worktree CUDA. Không điều khiển trình duyệt.
Ba job bản 03 đều ERROR; đã journal, không gửi lại hoặc gửi trùng.
K1 sửa lỗi Transformers 5.13 trả BatchEncoding: backend yêu cầu return_dict=False.
K1 smoke acc1 notebook-zaic26-k1-e5-smoke-v51-01 gửi 19:33:46; kiểm từ 19:43:46 VN.
Preflight bốn bố cục trên gói thật qua, 369 unittest/Ruff xanh; smoke mỗi backend 2 mẫu.
K3 smoke acc2 notebook-zaic26-k3-e5-s5-v51-01; gửi 19:40:16, kiểm từ 19:50:16 VN.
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
K5 LoRA có trainer native, mask transcript/EOS, resume và smoke5; dữ liệu 3166 train/350 heldout.
K3 cap 6144 giữ 1044 train/48 heldout; bỏ 1347 gold+59 ASR train và 43 gold heldout.
Hai notebook smoke K3/K5 qua preflight bốn bố cục; 376 unittest, Ruff và bốn kiểm mask/gradient CPU xanh.
K2 có flag 152 ID/backend và test; K1 có tổng hợp parity/latency từ output, không chạy lại mẫu.
## Task kế tiếp
K1 smoke mới ≤15 phút qua mới gửi full; sau đó K2 đủ 152 audio trước gold.
K3 acc2 thử bậc 2: cap 6144, bỏ nguyên ví dụ dài và đếm theo nguồn gold/ASR.
Acc3 chờ acc2 qua smoke50. K5 chạy acc5 sau preflight và smoke5 riêng.
K4 → K6 → K7 → K8 sau khi có số CUDA; K10 chỉ khi người dùng nhắn đúng train full.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Quota CLI: acc1 4,20/30; acc2 0,15/30; acc3 0,16/30 giờ. Reset 07/11 07:00 VN.
Acc4/acc5 chưa có job GPU; sẽ kiểm quota/status trước push. State có K1 smoke đang gửi/chạy trên acc1.
## Validation (y/2)
0/2. Chưa mở; không dùng dev-B của Phiên 2.
## Đã bỏ qua vì bị cấm
Không model Mac, helper, merge main, force-push, trả phí, public, portal hoặc Drive.
Giữ lịch 15 phút hiện có và tôn trọng stop/pause mới. Không tạo lịch khác.
Gold dev-A private được v5.1 cho phép; nhãn/final_state và gold dev-B/validation vẫn cấm.
## Việc người dùng làm
Ba dataset K1/K3 đã chia sẻ group; notebook cũ chưa xác minh. State có group_sharing.
Acc1: dataset lifemate-k1-e5-audio-backends-v5-02 đã version; kiểm lại Share nhóm.
Acc1: notebook-zaic26-k1-e5-smoke-v51-01; mở Share, thêm group Zalo AI Challenge 2026 (quyền xem).
Link Share theo yêu cầu v5.1:
Acc1 dataset: https://www.kaggle.com/datasets/nguynlthanhhuy/lifemate-k1-e5-audio-backends-v5-02
Acc1 notebook: https://www.kaggle.com/code/nguynlthanhhuy/notebook-zaic26-k1-e5-smoke-v51-01
acc2 dataset-version: https://www.kaggle.com/datasets/heyu96/lifemate-k3-e5-lr1e4-v5-01 — mở Share, thêm group quyền xem.
acc2 notebook: https://www.kaggle.com/code/heyu96/notebook-zaic26-k3-e5-s5-v51-01 — mở Share, thêm group quyền xem.
