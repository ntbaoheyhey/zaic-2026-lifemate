# Báo cáo phiên B Train v7.2 — 2026-11-04T11:26:53+07:00

B đã tiếp tục theo lệnh11:21; user_paused=false và đúng lịch B ACTIVE. Mọi model run ở Kaggle, dùng pool acc1–acc7 với khóa claim; hiện B giữ acc4 và acc7.

| Run | Trạng thái đã xác minh | Kết quả / bước tiếp |
|---|---|---|
| v6-ft-fast-epoch-01 | COMPLETE131/131 | Checkpoint131, heldout gốc0,088440794; kaggle_source PEFT và hash đã giao A |
| v6-ft-main-epoch-01 | RUNNING11:21:04, log191/307 lúc10:32 | Budget dự kiến11:32:56; lấy metadata và checkpoint cùng optimizer/RNG khi terminal, resume nếu chưa đủ epoch |
| v7-b-asr2-epoch-01 | COMPLETE792/792 | Checkpoint792, heldout0,451962382; nguồn merged FP16 đã giao A |
| v7-b-llm-common-s2-01 | COMPLETE, smoke PASS | T4×2 FP16,2 ví dụ,47 completion token; smoke không phải chất lượng agent |
| v7-b-llm-common-fast48-01 | Push private acc7 lúc11:23:08 | Dataset READY, preflight4, cùng notebook hash đã kiểm; budget4200giây, chờ đủ48 ví dụ |

Loss gốc fast48 và main91 không so trực tiếp. Chỉ so trên bộ48 ví dụ train-heldout chung khi token hash, GPU/dtype/pip và provenance khớp. A quyết model bằng đánh giá agent CUDA; các số Mac cũ chỉ là lịch sử.

ASR-mix4 đã render178 ví dụ ASR riêng thành712 lượt trong2.984 ví dụ train cap8072, heldout91 nguyên byte. Chờ main và bằng chứng chọn cấu hình. training_render_needed=false; chưa có bằng chứng overfit để chạy LR5e-5. Chưa có2 model bị A loại liên tiếp.

acc7 đã PASS smoke T4×2 và Internet; quota30h lúc claim11:22. acc6 CPU PASS nhưng GPU ERROR thiếu nvidia-smi; unavailable cho tới khi kiểm lại đạt. Cần người dùng kiểm phone verification/quyền GPU acc6.

Kiểm code gần nhất:499 unittest, Ruff lint/format343 file PASS. Lần cập nhật này chỉ tài liệu/trạng thái. Không tải model gộp9GB về Mac, không đổi BEST/state A/C.

Người dùng mở Share, thêm group Zalo AI Challenge 2026 quyền xem cho notebook và dataset fast48 private trên acc7, cùng các mục trong outputs/train-state.json → share_actions. Người dùng tự nộp submission khi phiên A/C báo đạt.
