# R1 — Đối chiếu prompt fast/main, kết luận tạm thời

1. `dataset/config.json` của fast/main khai báo native C1, L3, bank E5 giống nhau, budget 2.048; **few-shot 0 là ablation, không phải cấu hình train đã xác minh**.
2. Renderer và inference đều dùng `native_agent.build_messages`, tool schema native và `enable_thinking=False`; system/context/history giữ cùng cấu trúc. Chưa có bằng chứng lệch system/template.
3. Train cung cấp prefix tool-result đã replay; inference nhận kết quả ToolEnv thật, có lỗi/call lặp/time budget. Đây là khác biệt phân phối, chưa phải nguyên nhân được chứng minh.
4. Train token cap fast6.144/main8.072; inference context16.384, max-generation256, watchdog30 và L5 min-generation3 giây. QLoRA train NF4; đánh giá CUDA FP16. Không so trực tiếp native loss hai tập khác độ dài.
5. Sau lọc độ dài: fast1.044 cặp gồm gold925/ASR119; main2.450 gồm gold2.272/ASR178. Cùng hash file nguồn nhưng fast bỏ nhiều ví dụ dài.
6. Fast ASR có80/119 cặp terminal, gold314/925; main ASR119/178, gold733/2.272. **Terminal sau chuỗi call không đồng nghĩa yêu cầu no-call**; chưa được cân bằng empty theo các tỷ lệ này.
7. Heldout-agent150 đã cố định hash `7230e71de8107218a1c90411712fe3990753ffcbb3a01c951c16c88b20fb1876`, không trùng nguồn train hoặc E5 và loại request-text trùng; không dùng dev-A để chọn.
8. Chờ paired fast C1+L3+E5+L5 so cùng cấu hình fewshot0 trên heldout-agent; ghi cả zero-call đúng/sai, F1, state, timeout và lỗi parser. Chưa kết luận nguyên nhân hoặc chọn `needs` cho main.
9. R6 chưa train lại: cần kết quả R1 trước; nếu sửa phân phối ASR/empty thì giữ heldout150 ngoài cả train/few-shot và đo tỷ lệ no-call từ nhãn cấp mẫu của train.
