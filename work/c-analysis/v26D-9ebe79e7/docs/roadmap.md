# Roadmap LifeMate

Ngày khởi tạo: 01/11/2026. Đây là kế hoạch làm việc, điều chỉnh theo kết quả thực nghiệm và lịch BTC.

| Ưu tiên | Việc | Kết quả cần có |
|---|---|---|
| P0 | Validation và evaluator | Holdout train cố định; phân biệt proxy/official metric |
| P0 | Agent với transcript gold | Tool loop chạy một phiên; không dùng state trực tiếp; báo lỗi theo nhóm |
| P0 | ASR có history | WER/CER, lỗi tên/số/ngày, P50/P95/max latency |
| P0 | End-to-end và Docker | Offline, context ≤16K, đúng budget tham số và 30 giây/mẫu |
| P1 | Generalization sang tool/app mới | Holdout app/tổ hợp tool từ train, schema đọc động |
| P1 | Fine-tune có mục tiêu | Chỉ làm khi baseline cho thấy lỗi mô hình lặp lại |

## Mốc nội bộ đề xuất

- 01–05/11: chốt holdout và có baseline transcript-gold.
- 06–10/11: ASR end-to-end; sửa history, schema, slot và dependencies.
- 11–14/11: tối ưu latency, kiểm thử Docker, khóa phiên bản.
- 15/11: nộp sớm một bản hợp lệ.
- 16/11 trước 23:59 UTC+7: nộp giải pháp cuối.
- 20–23/11: chạy private bằng giải pháp đã đóng băng.

## Câu hỏi còn mở

- Evaluator F1 chính thức và cách tokenize fuzzy/ghép call.
- Docker base image, entrypoint, output path và cách đo 30 giây.
- Cách dùng cloud GPU riêng tư phù hợp điều khoản dữ liệu.
- Khả năng kiểm thử trên A30 hoặc môi trường tương đương.

Dùng Issues để nhận việc và Discussions để thống nhất các lựa chọn trên.
