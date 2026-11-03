# Public test submissions — 03/11/2026

Bộ kit v3.2.0 có 634 mẫu. Đây là các file tạo bằng inference local, không có
nhãn public, không tinh chỉnh theo prediction hoặc điểm public. Người dùng tự
upload; Codex không nộp bài trên portal.

| Bản | Cấu hình | Trạng thái | SHA-256 của submission.jsonl | Điểm public |
|---|---|---|---|---|
| pub-c1-01 | C1+L3+E5: native, chặn call lặp, few-shot train gốc tối đa 2.048 token | PASS 634/634; 37 timeout; 0 điền bổ sung | `5951464a841d040e0fe7b74a4bce2bc0adc4ffed82348cd35d3f2babfcefa25b` | 18.86000 |
| pub-baseline-01 | Baseline JSON-action; không flag tùy chọn | Đã dừng theo người dùng ở 27/634; chưa có file nộp | Chưa có | |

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
và **SLM / Based on small models**, tổng inference **<6B**. Điền điểm public vào cột cuối hoặc gửi lại
trong chat. Điểm chỉ dùng để so sánh hai cấu hình tổng thể, không chỉnh từng
mẫu hoặc tạo dữ liệu train. Không tự tạo thêm biến thể để thử leaderboard.

Người dùng xác nhận ngày 03/11: giới hạn SLM áp dụng là tổng inference <6B.
Tổng khai báo của pipeline là 5.597.873.664 tham số; audit tensor local cũng dưới 6B.
Bản chính: P50 15,5176 s, P95 30,0243 s trên M3 Pro; ngân sách phối hợp 30 s.
37 timeout vẫn có prediction và hash thực tế; không chạy lại hoặc thay call.

Điểm 18.86000 của pub-c1-01 được ghi từ ảnh leaderboard do người dùng gửi,
thời điểm nộp 03/11/2026 13:11:11 (VN). Không thay đổi configuration hoặc prediction
sau khi xem điểm. Baseline đã dừng theo yêu cầu người dùng ở 27/634 mẫu;
không tạo file nộp và không tự tiếp tục. Output dở được giữ nguyên để kiểm provenance.
