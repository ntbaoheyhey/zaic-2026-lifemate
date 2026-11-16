# K1 audio B0/B1 — k1-l5-fla-s5-v51-01

1. Version dataset private hiện có bằng `outputs/kaggle/k1-l5-fla-s5-v51-01/dataset`; giữ version cũ và quyền nhóm.
2. Điền OWNER vào metadata local, push notebook mới trên acc1 với T4x2; không chi tiền.
3. Setup nhận archive hoặc payload đã giải nén; từ chối nhiều gói input.
4. Tải checkpoint HF đúng pin và kiểm hash; không upload weights Mac.
5. T4 dùng FP16 theo compute capability; cả hai nhánh dùng cùng GPU0 và 20 ID audio.
6. Backend B1 là b1-fla: fla; FLA 0.6.0, convolution Torch fallback khi chọn fla.
7. Tải output về `outputs/kaggle/k1-l5-fla-s5-v51-01/results/`, chấm local; giữ log khi lỗi.
8. Chưa coi smoke/parity là quality gate; cần K2 audio đủ 152 ID trước chọn bundle.
