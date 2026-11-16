# K1 smoke B0/B1 — v5.1

1. Preflight CPU đã kiểm archive/giải nén ở hai độ sâu, hash và cấu hình.
2. Version dataset private K1 trên acc1; giữ phiên bản và quyền nhóm cũ.
3. Điền OWNER vào metadata local; push notebook mới bằng T4x2.
4. Mỗi backend dùng cùng 2 mẫu dev-A audio; mọi subprocess nằm trong budget 900 giây.
5. In GPU, capability, dtype, versions và cây input tên ở độ sâu 3 trước cài đặt.
6. Checkpoint tải đúng pin, kiểm hash; inference offline, logits hữu hạn và peak memory phải có.
7. Chỉ gửi bản đủ 20 mẫu khi smoke hoàn tất; smoke không chứng minh chất lượng.
8. Mở Share, thêm group Zalo AI Challenge 2026 (quyền xem); không chuyển public.
