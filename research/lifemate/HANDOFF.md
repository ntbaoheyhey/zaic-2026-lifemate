# HANDOFF — cập nhật 2026-11-01T22:59:55+07:00, base commit 62b0f217ceebe40e0538312adb403defbffe8c45
## Giai đoạn và cổng hiện tại
P0 đang khởi tạo hạ tầng. Chưa qua G0. Làm theo codex-mega-prompt-v2.1.md.
Nhánh codex/lifemate-autopilot; draft PR #6: https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/6.
## Cấu hình tốt nhất hiện tại
baseline, không flag thử nghiệm, Qwen3.5-4B MLX 4-bit + Qwen3-ASR-0.6B 8-bit.
dev-A gold/audio chưa đo. Số dev50 cũ: gold 12.00, audio 6.67 (proxy).
## Job đang chạy
Không có. P0-cache-parity-01 đã kết thúc (returncode2: parity không đạt).
Supervisor PID37522 / worker37523 đã xong; kiểm state/ps trước job mới.
## Bước vừa xong
Đã khoanh đúng một khác biệt ở lời kết tự do; tool calls/state cuối không đổi.
Giả thuyết: cache ở partial prefill chunk làm lưới chunk của lượt sau khác fresh.
Đã đổi snapshot boundary thành bội số512 token, không sửa prompt/controller.
64 tests/Ruff qua; cần đo lại thực tế, chưa coi giả thuyết là đã xác nhận.
## Bước tiếp theo
Commit fix, launch P0-cache-parity-02 (prefix outputs/p0-cache-parity-02), không resume -01.
Trong lúc chạy, gold-replay dev-A và dev-B; dev-B audit cần reserve một use.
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
Dev-B 0/6; validation 0/2. Gold replay dev-B cũng tính một lần dùng.
Một cặp control/candidate tính hai lần; split/dedup metadata không tính inference.
232 validation khóa cho model eval tới G5; splits.json gốc bất biến.
