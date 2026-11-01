# HANDOFF — cập nhật 2026-11-01T22:59:55+07:00, base commit 62b0f217ceebe40e0538312adb403defbffe8c45
## Giai đoạn và cổng hiện tại
P0 đang khởi tạo hạ tầng. Chưa qua G0. Làm theo codex-mega-prompt-v2.1.md.
Nhánh codex/lifemate-autopilot; chưa mở draft PR (sau commit bootstrap).
## Cấu hình tốt nhất hiện tại
baseline, không flag thử nghiệm, Qwen3.5-4B MLX 4-bit + Qwen3-ASR-0.6B 8-bit.
dev-A gold/audio chưa đo. Số dev50 cũ: gold 12.00, audio 6.67 (proxy).
## Job đang chạy
Không có. Đã kiểm ps trước bootstrap; chưa tải thêm model/dataset.
## Bước vừa xong
Đã đọc yêu cầu, tạo nhánh riêng, lưu nguyên prompt, AGENTS và atomic state helper.
Đã tạo checkpoint local và journal aggregate append-only; 43 tests, Ruff lint/format đã qua.
File bàn giao Claude cũ docs/CLAUDE_LIFEMATE_HANDOFF_MEGA_PROMPT.md giữ nguyên.
## Bước tiếp theo
Commit/push bootstrap và mở một draft PR vào baseline; sau đó tiếp tục P0.
Sau đó implement resume chặt provenance; dev-A/dev-B và logging; kiểm G0.
Không chạy model song song; dùng nohup, logs local và ghi PID trước khi theo dõi.
## Giả thuyết đang mở và bằng chứng
D1–D9 là static hypotheses, chưa xác nhận. Chưa có control chính thức dev-A.
Cần xác minh native template local trước E1, không đoán XML/JSON tool protocol.
Giữ baseline mặc định và không sửa hành vi control khi chỉ thêm telemetry.
## Lỗi đã gặp và cách xử lý
Đã sửa 3 lint findings trong tests; 43 tests hiện qua. Chưa chạy inference/train mới.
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
