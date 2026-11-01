# HANDOFF — cập nhật 2026-11-01T23:34:11+07:00, source commit 1e19b43 (cache boundary)
## Giai đoạn và cổng hiện tại
P0 đang khởi tạo hạ tầng. Chưa qua G0. Làm theo codex-mega-prompt-v2.1.md.
Nhánh codex/lifemate-autopilot; draft PR #6: https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/6.
## Cấu hình tốt nhất hiện tại
baseline, không flag thử nghiệm, Qwen3.5-4B MLX 4-bit + Qwen3-ASR-0.6B 8-bit.
dev-A gold/audio chưa đo. Số dev50 cũ: gold 12.00, audio 6.67 (proxy).
## Job đang chạy
P0-cache-parity-02: supervisor PID38842, worker PID38846, bắt đầu 2026-11-01T23:31:27+07:00.
Log outputs/logs/p0-cache-parity-02-worker.log; output outputs/p0-cache-parity-02.parity.json.
Command/identity trong state. Không sửa src/lifemate khi đo; không chạy model khác.
## Bước vừa xong
Đã khoanh đúng một khác biệt ở lời kết tự do; tool calls/state cuối không đổi.
Giả thuyết: cache ở partial prefill chunk làm lưới chunk của lượt sau khác fresh.
Đã đổi snapshot boundary thành bội số512 token, không sửa prompt/controller.
64 tests/Ruff qua; cần đo lại parity, chưa coi giả thuyết là đã xác nhận.
Gold replay dev-A152/dev-B80 đều 100/100; research/lifemate/p0-gold-replay.json.
Đây là evaluator sanity, không phải model accuracy.
## Bước tiếp theo
Commit fix, launch P0-cache-parity-02 (prefix outputs/p0-cache-parity-02), không resume -01.
Gold-replay A/B đã xong; không chạy lại dev-B. Chờ parity-02 rồi control dev-A.
Sau parity qua mới chạy control dev-A gold 30s; chưa bắt đầu P2.
## Giả thuyết đang mở và bằng chứng
D1–D9 là static hypotheses, chưa xác nhận. Chưa có control chính thức dev-A.
Cần xác minh native template local trước E1, không đoán XML/JSON tool protocol.
Giữ baseline mặc định và không sửa hành vi control khi chỉ thêm telemetry.
## Lỗi đã gặp và cách xử lý
Đã sửa lint trong tests; 49 tests hiện qua, log outputs/logs/resume-check-*.log. Chưa chạy inference/train mới.
Compaction: CLI 0.166.0; root threshold có sẵn 64000, scope total, no scoped override.
Nguồn official: https://learn.chatgpt.com/docs/config-file/config-reference.
Chưa xác định cửa sổ context thực tế nên chưa suy đoán ngưỡng 70%; giữ 64000.
Chưa xác minh client đang chạy đã áp dụng setting; không tuyên bố đã compact.
Không có native compact tool được expose. Lưu handoff trước nén tự động;
không tự chạy app-server mới hoặc sửa transcript. Nếu cần nén thủ công, dùng /compact.
## Cần người quyết
Chưa có. Không merge, force-push, chi tiền hoặc thêm model ngoài danh sách.
## Số lần đã dùng dev-B / validation
Dev-B 1/6 (P0 gold replay); validation 0/2. Không chạy lại audit này.
Một cặp control/candidate tính hai lần; split/dedup metadata không tính inference.
232 validation khóa cho model eval tới G5; splits.json gốc bất biến.
