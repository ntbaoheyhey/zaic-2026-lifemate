# Chương trình LifeMate tự chạy

Yêu cầu gốc: [mega prompt v2.1](../research/lifemate/codex-mega-prompt-v2.1.md).
Đọc [HANDOFF](../research/lifemate/HANDOFF.md) và local
`outputs/autopilot-state.json` trước khi làm tiếp. Draft PR #6 vào nhánh baseline;
không tự merge. Các cổng chưa có đủ bằng chứng không được đánh dấu đã qua.

## Resume thí nghiệm phát triển

Thêm `--resume` vào đúng lệnh infer trước đó. Runner so config (trừ chính flag
resume), source hashes, dataset, model manifests, thứ tự ID, file manifest và
transcript cache. Khác bất kỳ yếu tố nào thì từ chối trước khi sửa output.

Chỉ bỏ qua mẫu có cả prediction và trace hoàn chỉnh. Dòng cuối không parse được
và một mẫu chưa ghi đủ cặp được sao lưu dưới hậu tố `.interrupted-*`, rồi thử lại
mẫu chưa hoàn tất. Dòng hỏng ở giữa, ID lặp/sai thứ tự hoặc khoảng thiếu lớn hơn
một mẫu đều bị từ chối. Hai writer cùng output bị khóa; resume một lượt đã đủ
mẫu không load model lại. Thời điểm resume và các sửa chữa được ghi trong run.json.
ASR của các mẫu đã hoàn tất được dựng lại từ trace; không fallback sang gold.

Resume chỉ hỗ trợ `--split train` cho development. Retry một mẫu đang dang dở
có thể tạo môi trường mới trong một attempt phát triển; không khẳng định cách
này phù hợp test chính thức. Public/private không được resume khi chưa có cơ chế
khôi phục runtime bảo toàn mọi hành động. Những run cũ thiếu provenance mới cũng
không được tự nâng cấp hoặc ghép vào run mới.

Nếu cần đổi code/config, dùng tên output mới và ghi là thí nghiệm khác.
Giữ PID, command, start time, log/output và phase trong checkpoint; không chạy
hai job model cùng lúc. Script chẩn đoán chỉ in tối đa 40 dòng.

## Compaction

CLI cài đặt: 0.166.0. Đã tra [official configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference).
Config hiện có `model_auto_compact_token_limit=64000`, scope `total`.
Chưa xác định context window hiệu lực của chat này, nên giữ ngưỡng có sẵn thay
vì đoán 70% từ một model khác. Chưa xác minh client đang chạy đã nhận config.
Lưu handoff không đồng nghĩa đã compact. Không có native compact tool được
expose trong phiên này; dùng nén tự động hoặc lệnh `/compact` khi cần, không
khởi chạy app-server khác hay sửa lịch sử chat.
