# K3 bậc 2 — smoke 5 update

1. Chỉ acc2 LR 1e-4; cap 6144, bỏ nguyên ví dụ dài, không cắt target.
2. FP16/hai T4/checkpointing/LoRA FP32/GradScaler giữ như bậc 1.
3. Chạy CPU preflight đủ bốn bố cục; lỗi thì không push.
4. Version dataset private, kiểm status và quota trước push notebook mới.
5. Smoke 5 optimizer update, số loss hữu hạn và peak memory; không train full ở notebook này.
6. Khi qua, tải checkpoint để resume 50 update trên acc2; acc3 tiếp tục chờ.
7. Mở Share, thêm group Zalo AI Challenge 2026 (quyền xem), giữ private.
