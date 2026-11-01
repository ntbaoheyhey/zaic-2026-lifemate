# Nhóm nên làm gì tiếp theo?

Ngày đầu tiên, cả ba bạn cùng đọc `docs/first-baseline.md`, chạy tests và xem một trace lỗi. Chưa cần học mọi paper hoặc bắt đầu fine-tune.

## Chia ba mảng

Đây là đề xuất để nhóm tự nhận việc, chưa gán cố định theo tên.

| Mảng | Việc đầu tiên | Kết quả cần đưa vào Issue |
|---|---|---|
| Agent | Chạy transcript-gold trên 20–50 mẫu dev; phân tích schema/history/tool dependencies | Bảng nhóm lỗi, một thay đổi prompt/controller và so sánh trước/sau |
| ASR | Chạy một ASR hợp lệ trên cùng dev, gồm history; xuất transcript mapping theo interface | WER/CER, lỗi tên/số/ngày, thời gian ASR và file local để ghép agent |
| Evaluation và tích hợp | So proxy với evaluator BTC, thêm holdout app và đo latency; tìm Docker guideline | Sai khác scorer, cách chia dữ liệu, runtime constraints và kết quả end-to-end |

## Nhịp làm việc

1. Nhận một Issue đang có trong repo; tự assign để tránh làm trùng.
2. Mở branch riêng và draft PR khi có thay đổi đầu tiên chạy được.
3. Mỗi ngày ghi ngắn: đã làm / tiếp theo / đang vướng.
4. Mỗi lần chỉ thay một yếu tố lớn; ghi commit, model revision và split.
5. Giữ validation riêng. Không tìm lỗi bằng cách gán nhãn public/private rồi tune.

## Mục tiêu ba ngày đầu

- Ngày 1: tất cả chạy được tests; một bạn chạy model; cả nhóm hiểu output và trace.
- Ngày 2: có baseline transcript-gold trên dev và bảng lỗi; ASR có kết quả bước đầu.
- Ngày 3: ghép transcript ASR vào agent; đo khoảng giảm chất lượng và tổng thời gian.

Nếu điểm thấp, ưu tiên sửa lỗi input/history/schema/slot trước khi thêm model. Nếu model đúng nhưng chậm, đo prefill/context và số vòng gọi trước. Chỉ fine-tune khi lỗi mô hình lặp lại và có dữ liệu train tốt.
