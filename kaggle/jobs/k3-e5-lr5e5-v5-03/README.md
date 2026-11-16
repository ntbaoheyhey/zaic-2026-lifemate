# K3 — acc3, best C1+L3+E5, hai GPU

1. Version dataset private của bản 01 bằng thư mục `outputs/kaggle/k3-e5-lr5e5-v5-03/dataset`; giữ các version cũ và quyền nhóm.
2. Điền OWNER trong metadata local rồi push notebook mới; yêu cầu T4x2, không chi tiền.
3. Checkpoint tải từ HF đúng pin và kiểm hash; không upload weights Mac.
4. Dùng FP16 trên T4 theo compute capability; chia nguyên decoder layer qua hai GPU.
5. Giữ nguyên 2450 train, 91 heldout, LR/rank/layer/seed/cap so với bản trước.
6. Smoke 50 optimizer update; lỗi thì giữ log và không chạy full. Nếu qua, resume từ checkpoint sang output mới.
7. Train một epoch, eval mỗi 100 update và patience 3; không rewind hoặc đổi provenance lúc resume.
8. Tải results vào `outputs/kaggle/k3-e5-lr5e5-v5-03/results/`; ghi dtype, GPU và peak memory từng GPU.
9. Chưa chấp nhận adapter trước gate CUDA dev-A audio và tensor count; không nộp portal.

Bản 02 OOM trên một T4 khi PyTorch chọn BF16 mô phỏng. Bản 03 sửa dtype và placement; chưa có kết quả chất lượng từ các lượt lỗi.
