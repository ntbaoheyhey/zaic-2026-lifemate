# Báo cáo CUDA v5.1 — 03/11/2026

Phiên 1 làm trên codex/lifemate-cuda, draft PR #8. Best nguồn vẫn C1+L3+E5.
Chưa có phép đo chất lượng CUDA hoàn tất, adapter được chấp nhận hoặc bundle cuối.

| Cấu hình | Mac gold | Mac audio | CUDA gold/audio | Latency CUDA |
|---|---:|---:|---|---|
| C1+L3+E5 | 31,811821 | 14,442356 | Chưa có phép đo hoàn tất | Chưa chọn backend |

| Run | Tài khoản | Kết quả |
|---|---|---|
| k3-e5-lr1e4-v5-01 | acc2 | Lỗi mount trước load model |
| k3-e5-lr5e5-v5-01 | acc3 | Lỗi mount trước load model |
| k3-e5-lr1e4-v5-02 | acc2 | OOM một T4, bf16 mô phỏng |
| k3-e5-lr5e5-v5-02 | acc3 | OOM một T4, bf16 mô phỏng |
| k1-e5-audio-backends-v5-02 | acc1 | Kaggle tự giải nén archive, lỗi discovery |
| k3-e5-lr1e4-v5-03 | acc2 | FP16/hai T4 vẫn OOM SDPA GPU0 |
| k3-e5-lr5e5-v5-03 | acc3 | FP16/hai T4 vẫn OOM SDPA GPU0 |
| k1-e5-audio-backends-v5-03 | acc1 | ASR chạy, 5 backend AttributeError trước LLM generation |
| k1-e5-smoke-v51-01 | acc1 | Đã gửi, chờ kiểm trạng thái từ 19:43:46 VN |
| k3-e5-s5-v51-01 | acc2 | Cap 6144, smoke riêng 5 update; đang triển khai |
| k5-asr-s5-v51-01 | acc5 | Smoke ASR LoRA 5 update; đang triển khai |

K1 đã sửa việc Transformers 5.13 mặc định trả BatchEncoding: backend yêu cầu tensor
rõ ràng. Regression CPU dùng tokenizer thật và model mock; không load model trên Mac.
Notebook mới dùng cùng CPU setup trong preflight archive/giải nén với hai độ sâu.
Kiểm manifest, hash, model pin và cấu hình trước tải trọng số. Cả ba gói thật đều qua.
Smoke GPU tách riêng; full chỉ sau smoke qua. Chỉ K2 đủ 152 audio mới là quality gate.
Bộ tổng hợp K1 từ chối smoke/incomplete/reordered hoặc khác GPU, dtype, nguồn/model.

K3 bậc 2 giữ FP16, chia layer qua hai T4, checkpointing, LoRA FP32, GradScaler và LR 1e-4.
Cap 6144 bỏ nguyên ví dụ: train giữ 1044, bỏ 1347 gold+59 ASR; heldout giữ 48, bỏ 43 gold.
Không cắt target hoặc giảm số layer train. Acc3 chờ acc2 qua 50 update.
Base thực của run K3 trước: 4.539.265.536; adapter 16.232.448 tham số, chưa được giữ.

K5 dùng dữ liệu T009 đã chấp nhận, không chạy lại: 972 nguồn/3166 audio train,
108 nguồn/350 audio heldout, không giao nguồn/hash. LoRA rank8 trên decoder,
mask prompt/audio/padding và giữ transcript/EOS. Có kiểm loss hữu hạn, checkpoint/resume.
Trainer tham chiếu Qwen3-ASR ghim 7c6daf77a2421100f5fb066495372c00129d39ff, Apache-2.0.
Native Transformers 5.13.0 giữ mapping tensor ASR; chưa có kết quả fine-tune.

376 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format, bốn kiểm ASR mask/gradient CPU xanh.
Đây là bằng chứng triển khai, không chứng minh chất lượng hoặc tốc độ GPU.
Quota mới nhất: acc1 4,20/30; acc2 0,15/30; acc3 0,16/30; acc5 0/30 giờ.
Validation 0/2; không dùng dev-B, public prediction hay leaderboard để tuning.
V5.1 cho phép gold dev-A private sau audio; nhãn/final_state/gold dev-B và validation vẫn cấm.
Mọi dataset/notebook private. CLI 2.2.5 không có cờ group/share; link thao tác ở HANDOFF/chat.
Không điều khiển trình duyệt, merge, chi tiền, upload Drive hoặc nộp portal.
K10 chưa được kích hoạt: chỉ làm sau K7 và khi người dùng nhắn đúng train full.
