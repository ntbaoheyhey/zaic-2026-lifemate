# K1 audio B0/B1 — k1-e5-smoke-v51-02

1. Version dataset private hiện có bằng `outputs/kaggle/k1-e5-smoke-v51-02/dataset`; giữ version cũ và quyền nhóm.
2. Điền OWNER vào metadata local, push notebook mới trên acc1 với T4x2; không chi tiền.
3. Setup nhận archive hoặc payload đã giải nén; từ chối nhiều gói input.
4. Tải checkpoint HF đúng pin và kiểm hash; không upload weights Mac.
5. T4 dùng FP16 theo compute capability; cả hai nhánh dùng cùng GPU0 và 20 ID audio.
6. Đo B0 Torch, sau đó cài FLA 0.6.0 và causal-conv1d 1.7.0 để đo B1.
7. Tải output về `outputs/kaggle/k1-e5-smoke-v51-02/results/`, chấm local; giữ log khi lỗi.
8. Chưa coi smoke/parity là quality gate; cần K2 audio đủ 152 ID trước chọn bundle.

V5.1 smoke02: --cuda-attention memory-efficient; lặp K/V rồi buộc kernel efficient thay GQA math.
Mỗi nhánh 2 mẫu; peak chỉ trên mẫu có telemetry, báo rõ coverage khi watchdog cắt mẫu.
