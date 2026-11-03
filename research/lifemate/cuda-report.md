# Báo cáo CUDA v5.1 — 03/11/2026

Phiên 1 làm trên codex/lifemate-cuda, draft PR #8. Best nguồn vừa đổi C1+L3+E5+L5; những job đã gửi trước đó giữ snapshot E5.
Chưa có phép đo chất lượng CUDA hoàn tất, adapter được chấp nhận hoặc bundle cuối.

| Cấu hình | Mac gold | Mac audio | CUDA gold/audio | Latency CUDA |
|---|---:|---:|---|---|
| C1+L3+E5 | 31,811821 | 14,442356 | Chưa có phép đo hoàn tất | Chưa chọn backend |
| C1+L3+E5+L5 | 32,425856 | 14,818296 | Chưa chạy | Mac timeout 1/152, không suy sang CUDA |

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
| k1-e5-smoke-v51-01 | acc1 | Một timeout, một OOM 2,13 GiB; B1 chưa chạy |
| k3-e5-s5-v51-01 | acc2 | Cap 6144 qua forward OOM cũ, lỗi norm đầu decoder khác device |
| k5-asr-s5-v51-01 | acc5 | Qua 5 update, 31,89195 giây, peak 2,03759 GiB |
| k1-e5-smoke-v51-02 | acc1 | SDPA memory-efficient: 2 timeout, 0 execution error; peak chưa quan sát |
| k3-e5-s5-v51-02 | acc2 | Map GPU đã qua forward; OOM backward 2,21 GiB trên GPU0 |
| k1-e5-b1-smoke-v51-01 | acc1 | Hết 15 phút khi build causal-conv1d, 0 mẫu inference |
| k5-asr-heldout-b0-s5-v51-01 | acc3 | ASR gốc smoke 2/2 nguồn, peak 1,52844 GiB; chưa chấm quality |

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
Native Transformers 5.13.0 giữ mapping tensor ASR. Smoke đếm base 782.426.112 và
adapter 5.046.272 tham số; chưa có CER/recall. Resume checkpoint-5 giữ trainer/data/config, đã gửi lúc 20:21 VN, timeout 3 giờ.
Input eval CPU đã kiểm 108 nguồn/350 audio heldout và 152 nguồn/534 audio dev-A.
Model chỉ nhận ID/audio; CER/WER/recall tên-số được chấm local sau inference.
Giữ ASR khi CER giảm, recall tên tăng và P95 tăng tối đa một giây; còn cần agent audio.

403 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format, bốn kiểm ASR mask/gradient CPU xanh.
Đây là bằng chứng triển khai, không chứng minh chất lượng hoặc tốc độ GPU.
Quota mới nhất: acc1 4,76/30; acc2 0,29/30; acc3 0,20/30; acc5 0,18/30 giờ.
Validation 0/2; không dùng dev-B, public prediction hay leaderboard để tuning.
V5.1 cho phép gold dev-A private sau audio; nhãn/final_state/gold dev-B và validation vẫn cấm.
Mọi dataset/notebook private. CLI 2.2.5 không có cờ group/share; người dùng yêu cầu bỏ qua sharing.
Không điều khiển trình duyệt, merge, chi tiền, upload Drive hoặc nộp portal.
K10 chưa được kích hoạt: chỉ làm sau K7 và khi người dùng nhắn đúng train full.

Bậc 2 K3 vẫn OOM, nên bậc 3 dùng NF4/compute FP16 với bitsandbytes 0.50.2
(MIT, wheel có CUDA 13). Giữ cap6144, hai T4, 16 layer cuối và LR 1e-4.
Đếm hình dạng tensor gốc để không coi byte NF4 là số tham số; K4 phải dùng base FP16/bf16.

K1 B1 trước đó hết ngân sách khi build causal-conv1d 1.7.0; release không có
wheel Torch 2.11/Python 3.13. Bản kế tiếp dùng FLA 0.6.0 với convolution Torch fallback,
ghi tên b1-fla; giữ Torch 2.11 và đưa đủ cờ best L5 vào snapshot mới.
