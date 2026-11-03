# Báo cáo CUDA v5 — 03/11/2026

Phiên 1 làm trong worktree riêng trên nhánh codex/lifemate-cuda, draft PR #8.
Best nguồn là C1+L3+E5; chưa có best đã đo CUDA hoặc bundle cuối được khuyến nghị.

| Cấu hình | Mac MLX gold | Mac MLX audio | CUDA gold/audio | Latency CUDA |
|---|---:|---:|---|---|
| C1+L3+E5 | 31,811821 | 14,442356 | Chưa đo | Chưa đo |

| Job | Tài khoản | Trạng thái | Bằng chứng hiện có |
|---|---|---|---|
| k3-e5-lr1e4-v5-01 | acc2 | Đã push private version 1 | Dataset ready; kernel gửi lúc 16:32:48 VN |
| k3-e5-lr5e5-v5-01 | acc3 | Đã push private version 1 | Dataset ready; kernel gửi lúc 16:32:54 VN |
| k1-e5-audio-backends-v5-02 | acc1 | Đang upload dataset | Không weights; cùng 20 ID audio cho B0/B1 |

Hai job K3 giữ cùng 2450 train và 91 loss-heldout của renderer E5 từ train gốc,
chỉ khác LR. Yêu cầu T4x2; GPU, dtype, memory, loss và thời gian thật phải lấy từ
log chạy. Chưa tuyên bố smoke50 hoặc một epoch thành công.

K1 dự kiến so Transformers/Torch với FLA 0.6.0 + causal-conv1d 1.7.0 trên cùng GPU
trong một notebook, ghi prefill/decode qua trace, P50/P95 và timeout. Mọi bước
giải mã LLM/ASR có numerical guard; lỗi trong năm mẫu đầu chặn phần còn lại.
Subset 20 không phải quality gate đủ 152. B2 vLLM và B3 KV cache còn chưa đo.

Đã đo CPU: 351 unittest với dữ liệu local, 2 kiểm tensor numerical, Ruff lint và
format xanh. Đây chỉ là bằng chứng triển khai; không chứng minh chất lượng model.
Hai lỗi push HTTP 409 ở acc2 do title kernel trùng dataset đã sửa bằng tên riêng,
không tiêu GPU và không tạo model-run journal. Archive chuẩn bị K1 bản 01 được giữ.

Giờ GPU lúc thiết lập: acc1 đã dùng 2,46/30; acc2–acc5 đã dùng 0/30. Validation
vẫn 0/2. Chưa tạo public submission mới, chưa upload Drive hoặc nộp portal.

Mục 1.2 cấm upload gold transcript dev/validation nên phép đo CUDA gold chưa được
thực hiện. Chỉ upload audio/input/environment dev-A đã lọc; nhãn ở local để chấm.
Weights tải đúng revision trên Kaggle và kiểm hash Hub; không đưa weights Mac lên.

Việc người dùng: hiện chưa cần thao tác. Nếu cần chia sẻ private dataset giữa tài
khoản, sẽ ghi rõ quyền xem cần thêm; không chuyển public. Chưa có CUDA truth nên
chưa thể chọn adapter, validation hoặc gói Docker cuối. Không suy tốc độ A30 từ Mac.
