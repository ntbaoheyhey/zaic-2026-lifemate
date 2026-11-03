# Định dạng public submission

Đã kiểm `VERSION` v3.2.0 (build 24/10/2026), README và ba dòng trong
`$LIFEMATE_DATA_ROOT/public_test/sample_submission.jsonl`. Dữ liệu public gốc
có **634 ID duy nhất**, không có `label` hoặc `audio_text`.

UTF-8 không BOM, mỗi dòng là một JSON object, xuống dòng LF kể cả dòng cuối.
Đúng ba trường: `id` (string), `tool_calls` (list), `state_hash` (string gồm
64 ký tự hex thường). Mỗi call đúng hai trường: `name` (string thuộc catalog
public), `arguments` (object JSON thuần). Không cho NaN/Infinity hoặc trường thừa.
Giữ mọi call thực tế, kể cả call bị runtime từ chối; không replay để thay hash.

Kit không quy định thứ tự khác. File tạo ra theo thứ tự ID trong
`public_test/public_test.jsonl`, mỗi ID đúng một lần. Mẫu chính thức chỉ có ba
dòng minh họa, không phải danh sách ID cần nộp.

Ví dụ **tự tạo**, không lấy từ public và không dùng để nộp:

```json
{"id":"synthetic-example","tool_calls":[],"state_hash":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
```

Chuyển file bằng `scripts/make_submission.py --predictions <file> --output <file>`;
kiểm bằng `scripts/validate_submission.py --submission <file> --traces <file>`.
Cả hai đọc dữ liệu qua `LIFEMATE_DATA_ROOT` và đối chiếu lại mẫu chính thức.
Converter không ghi đè file. Chỉ điền do-nothing ngoài một source selection đã
hoàn tất: run.json phải complete, đúng dataset/selection hash và đủ paired traces.
Run đang chạy, bị ngắt hoặc mất prediction trong selection bị từ chối; không thể
giả định một ID thiếu là chưa từng thực thi. Các ID được chứng minh chưa được chọn
mới lấy hash từ một ToolEnv public mới. Prediction lỗi hoặc ID lạ/trùng bị từ chối.
Số điền bổ sung phải được ghi trong summary và báo người dùng.

CLI hiện từ chối `--resume` ngoài train để tránh tạo lại môi trường của một
mẫu đã thực thi dở. Public chạy một lần vào thư mục mới, không dùng cờ này.
Nếu gián đoạn, giữ nguyên output và provenance; không chạy lại mẫu để chọn kết quả.
Public smoke chỉ kiểm crash, không dùng prediction hoặc điểm public để chỉnh policy.
