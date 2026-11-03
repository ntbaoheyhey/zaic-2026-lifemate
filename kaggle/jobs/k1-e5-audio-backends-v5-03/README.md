# K1 audio B0/B1 — k1-e5-audio-backends-v5-03

1. Version dataset private bản 02 bằng `outputs/kaggle/k1-e5-audio-backends-v5-03/dataset/`; giữ version cũ và quyền nhóm.
2. Điền OWNER vào metadata local rồi push notebook mới trên acc1 với T4x2; không chi tiền.
3. Setup nhận archive hoặc payload đã giải nén, từ chối input mơ hồ.
4. Tải checkpoint HF đúng pin, kiểm hash; không upload weights Mac.
5. T4 dùng FP16 theo compute capability; cả hai nhánh dùng GPU0 và cùng 20 ID audio.
6. Đo B0 Torch rồi B1 thêm FLA 0.6.0 và causal-conv1d 1.7.0.
7. Tải results về `outputs/kaggle/k1-e5-audio-backends-v5-03/results/`, chấm local, giữ artifact khi lỗi.
8. Cần K2 đủ 152 dev-A audio; chưa chấp nhận chất lượng từ smoke hoặc parity.
