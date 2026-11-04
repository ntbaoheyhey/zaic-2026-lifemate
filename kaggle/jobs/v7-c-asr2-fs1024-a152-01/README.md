# v7-c-asr2-fs1024-a152-01 — đã soạn, chưa push

- BEST ASR2; chỉ giảm few-shot 2048 xuống 1024. Giữ model, source exact-cache, max_tokens256 và watchdog30.
- Dùng lại dataset private acc3 lifemate-v7-c-asr2-s20-01; không upload lại trọng số.
- Notebook kiểm hash package gốc trước khi sửa config trong bản giải nén của riêng job.
- Preflight bốn bố cục đã PASS trên hash notebook cuối; model_loaded=false.
- Acc2 được B nhường; phải xác minh lại dòng nhường, quota và trạng thái rảnh trước push.
- Acc2 đang bị403 với dataset nguồn; thay YOUR_USERNAME và ACC3_OWNER chỉ trong metadata local sau khi có quyền đọc.
- Smoke20 phải xong trước bản152; chưa có kết luận chất lượng hay latency.
- So với run152 của A cùng dữ liệu/T4/dtype/pip; CI95 lower>−1 và giảm ≥3 timeout hoặc ≥2giây P95, giữ guard empty/timeout.
- Giữ notebook private; sau push nhắc Share group Zalo AI Challenge 2026 quyền xem.
