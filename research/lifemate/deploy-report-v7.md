# Báo cáo Phiên C v7.1 — 04/11/2026

Đang chờ quyền đọc nguồn private cho acc2; chưa có GPU run mới hoặc Docker cuối.

| Hạng mục | Kết quả đã xác minh |
|---|---|
| Reporter | Chỉ Kaggle cùng dữ liệu/GPU/dtype/pip;557unittest và Ruff PASS. Có CI95 và guard latency. |
| ASR2 smoke20 cũ | COMPLETE;3timeout,0lỗi,P95=30,299giây; không đủ gate152. |
| ASR2 fs1024 mới | Smoke20 và152 đã soạn, preflight4 PASS; chỉ đổi few-shot2048→1024. Chưa push. |
| Acc2 | B đã nhường; còn22,85giờ. Ba nguồn private trả403; cần Share dataset ASR2 acc3 cho acc2. |
| Acc3/public | Trial634 do A quản lý đang chạy; C không tạo trùng. |
| Causal-conv1d | Chưa thấy wheel cp313/Torch2.11/CUDA13 trong5release đã kiểm; giữ FLA0.6.0 hiện có. |
| Docker | Runtime và CPU cấu trúc2 đã PASS từ trước; chưa có gate152 đúng BEST để tạo bản cuối. |

Lịch C mỗi giờ vẫn ACTIVE theo codex-v7.1-C.md. BEST và state A/B giữ nguyên; không model trên Mac, không dọn disk.
