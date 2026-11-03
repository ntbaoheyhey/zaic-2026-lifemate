# Báo cáo CUDA v5 — 03/11/2026

Phiên 1 làm trong worktree riêng trên nhánh codex/lifemate-cuda, draft PR #8.
Best nguồn là C1+L3+E5; chưa có best đã đo CUDA hoặc bundle cuối được khuyến nghị.

| Cấu hình | Mac MLX gold | Mac MLX audio | CUDA gold/audio | Latency CUDA |
|---|---:|---:|---|---|
| C1+L3+E5 | 31,811821 | 14,442356 | Chưa đo | Chưa đo |

| Job | Tài khoản | Trạng thái | Bằng chứng hiện có |
|---|---|---|---|
| k3-e5-lr1e4-v5-01 | acc2 | Lỗi trước model load | Dataset mount lồng nhau; results và journal đã giữ |
| k3-e5-lr5e5-v5-01 | acc3 | Lỗi trước model load | Dataset mount lồng nhau; results và journal đã giữ |
| k3-e5-lr1e4-v5-02 | acc2 | Lỗi OOM trên một T4 | Sửa tìm manifest dưới input root; dữ liệu nguyên trạng |
| k3-e5-lr5e5-v5-02 | acc3 | ERROR; xem nguyên nhân dưới bảng | Sửa tìm manifest dưới input root; dữ liệu nguyên trạng |
| k1-e5-audio-backends-v5-02 | acc1 | ERROR; xem nguyên nhân dưới bảng | Không weights; cùng 20 ID audio cho B0/B1 |

Hai job K3 giữ cùng 2450 train và 91 loss-heldout của renderer E5 từ train gốc,
chỉ khác LR. Yêu cầu T4x2; GPU, dtype, memory, loss và thời gian thật phải lấy từ
log chạy. Chưa tuyên bố smoke50 hoặc một epoch thành công.

K1 dự kiến so Transformers/Torch với FLA 0.6.0 + causal-conv1d 1.7.0 trên cùng GPU
trong một notebook, ghi prefill/decode qua trace, P50/P95 và timeout. Mọi bước
giải mã LLM/ASR có numerical guard; lỗi trong năm mẫu đầu chặn phần còn lại.
Subset 20 không phải quality gate đủ 152. B2 vLLM và B3 KV cache còn chưa đo.

Đã đo CPU: 361 unittest với PYTHONPATH=src và LIFEMATE_DATA_ROOT với dữ liệu local, 2 kiểm tensor numerical, Ruff lint và
format xanh. Đây chỉ là bằng chứng triển khai; không chứng minh chất lượng model.
Hai lỗi push HTTP 409 ở acc2 do title kernel trùng dataset đã sửa bằng tên riêng,
không tiêu GPU và không tạo model-run journal. Archive chuẩn bị K1 bản 01 được giữ.

Giờ GPU lúc thiết lập: acc1 đã dùng 2,46/30; acc2–acc5 đã dùng 0/30. Validation
vẫn 0/2. Chưa tạo public submission mới, chưa upload Drive hoặc nộp portal.

Mục 1.2 cấm upload gold transcript dev/validation nên phép đo CUDA gold chưa được
thực hiện. Chỉ upload audio/input/environment dev-A đã lọc; nhãn ở local để chấm.
Weights tải đúng revision trên Kaggle và kiểm hash Hub; không đưa weights Mac lên.

Tên notebook/dataset mới theo [Notebook]ZAIC26_/[Dataset]ZAIC26_, dưới 50 ký tự.
Nhóm Zalo AI Challenge 2026 private đã kiểm trên web; ba dataset K1/K3 đã chia sẻ.
Việc người dùng: notebook còn chờ owner chia sẻ vào nhóm, CLI public không có trường sharing.
Điều khiển Safari đã dừng theo yêu cầu; không bật lại. Chưa có CUDA truth để chọn
adapter, validation hoặc Docker cuối. Không suy tốc độ A30 từ Mac.

K5 có [trainer chính thức](https://github.com/QwenLM/Qwen3-ASR/blob/7c6daf77a2421100f5fb066495372c00129d39ff/finetuning/qwen3_asr_sft.py), nguồn ghim 7c6daf77a2421100f5fb066495372c00129d39ff, Apache-2.0.
Package qwen-asr 0.0.6 ghim Transformers 4.57.6. Trainer full fine-tune có mask prefix và resume, chưa hỗ trợ LoRA.
Cần tích hợp LoRA, kiểm mask/padding và provenance/resume cùng mapping adapter sang runtime Transformers 5.13.0 trước chạy.
Audit CPU T009: phủ 1080/1081 nguồn train gốc, 3516 đường dẫn/hash audio riêng; không hash trùng hoặc gold xung đột.
Heldout tách theo 1080 nguồn, không theo clip. Không chạy lại T009 hay model trên Mac.

Bản 02: hai run K3 đã tải model nhưng OOM khi SDPA cần thêm 3,36 GiB. GPU thực Tesla T4;
Torch chọn bfloat16 vì tính cả BF16 mô phỏng. Chưa có smoke50 hoặc quality hoàn tất.
Base đếm thực 4.539.265.536 và adapter 16.232.448 tham số ở mỗi run K3; ASR chưa load trong run train.
K1 bản 02 lỗi trước model load vì Kaggle tự giải nén archive; đã kiểm qua danh sách file dataset.
Bản 03 chuẩn bị: K3 native FP16, decoder layer chia qua hai GPU; K1 nhận cả archive và payload.
Ba notebook bản 03 đã gửi: acc2 lúc 19:04:03, acc3 lúc 19:07:22 và acc1 lúc 19:07:25 VN.
Dataset được version trên bản private hiện có để giữ quyền nhóm; chưa có kết quả hoàn tất.
K5 training-data đã tạo: 972 nguồn/3166 audio train, 108 nguồn/350 audio heldout; không hash audio giao nhau.
361 unittest và ba kiểm loss/gradient trên tensor CPU xanh; chưa kiểm được multi-GPU bằng CPU.
