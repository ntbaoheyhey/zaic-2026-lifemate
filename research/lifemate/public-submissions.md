# Public test submissions — 03/11/2026

Bộ kit v3.2.0 có 634 mẫu. Đây là các file tạo bằng inference local, không có
nhãn public, không tinh chỉnh theo prediction hoặc điểm public. Người dùng tự
upload; chưa có bài nào được nộp lên portal bởi Codex.

| Bản | Cấu hình | Trạng thái | SHA-256 của submission.jsonl | Điểm public |
|---|---|---|---|---|
| pub-c1-01 | C1+L3+E5: native, chặn call lặp, few-shot train gốc tối đa 2.048 token | Đang chạy; chưa có file nộp đã kiểm | Chưa có | |
| pub-baseline-01 | Baseline JSON-action; không flag tùy chọn | Chờ bản chính validator PASS | Chưa có | |

Cấu hình chính dùng Qwen3.5-4B MLX 4-bit và Qwen3-ASR-0.6B MLX 8-bit live,
không adapter. E5 đã được giữ theo luật v4 trên dev-A gold: delta +2,295844
điểm so với C1+L3; CI95 [−3,992899; 8,222144], timeout 6→5. Đây là luật
delta ≥2, không phải bằng chứng tăng có ý nghĩa thống kê. Cấu hình được chốt
trước lượt public; không dùng public để điều chỉnh policy. CUDA chưa xác minh.

Hai bản cùng model, ASR, tối đa 10 lượt, 256 token/lượt, context 16.384 token
và ngân sách phối hợp 30 giây gồm ASR. Mỗi bản dùng process public riêng và
một ToolEnv cho mỗi mẫu, giữ toàn bộ call thực tế. Snapshot inference nằm ở
`outputs/submissions/source-01`; mỗi lượt có một dòng journal và một summary.

Sau khi hoàn tất, file của mỗi bản nằm tại `outputs/submissions/<bản>/`:
`submission.jsonl`, `description.txt`, `description.vi.txt`, `summary.json`.
Các output này chỉ lưu local, không commit. Định dạng đã xác minh và lệnh
validator ở `docs/submission-format.md`.

Thứ tự nộp: `pub-c1-01` trước, `pub-baseline-01` sau. Chọn **Public test data**
và **Based on small models (<6B)**. Điền điểm public vào cột cuối hoặc gửi lại
trong chat. Điểm chỉ dùng để so sánh hai cấu hình tổng thể, không chỉnh từng
mẫu hoặc tạo dữ liệu train. Không tự tạo thêm biến thể để thử leaderboard.
