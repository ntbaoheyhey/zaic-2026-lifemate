# HANDOFF — cập nhật 2026-11-01T23:34:11+07:00, source commit 1e19b43 (cache boundary)
## Giai đoạn và cổng hiện tại
P0 đang khởi tạo hạ tầng. Chưa qua G0. Làm theo codex-mega-prompt-v2.1.md.
Nhánh codex/lifemate-autopilot; draft PR #6: https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/6.
## Cấu hình tốt nhất hiện tại
baseline, không flag thử nghiệm, Qwen3.5-4B MLX 4-bit + Qwen3-ASR-0.6B 8-bit.
dev-A gold/audio chưa đo. Số dev50 cũ: gold 12.00, audio 6.67 (proxy).
## Job đang chạy
Không có; đã xác minh PID parity cũ không tồn tại. Control chưa tạo run.json.
Sắp khởi chạy qua detach_job.py (nohup + session riêng + handshake PID).
## Bước vừa xong
Cache boundary bội512: 26/26 outputs trùng, prediction/state giống nhau; G0 parity qua.
Gold replay dev-A152/dev-B80 đều 100/100. 64 tests/Ruff đã qua.
Journal đã ghi cả parity lỗi, parity sửa và replay audits; không xóa kết quả âm.
## Bước tiếp theo
Launch P0-control-dev-A-gold-01 qua supervisor, output outputs/p0-control-dev-a-gold-01.jsonl.
Worker infer: root train+public_test, manifest outputs/dev-ab.json, partition dev-A,
backend mlx, controller baseline, model models/qwen3.5-4b-4bit, timeout30, gold.
Đợi đủ152, evaluate cùng manifest/partition, diagnose và ghi control chính thức P2.
G0 chỉ còn control dev-A gold chưa xong; không đánh dấu qua trước kết quả đủ.
Không sửa src/lifemate hoặc khởi chạy model khác khi control đang chạy.
Cách launch mới: scripts/detach_job.py --id RUN --supervisor-log LOG -- <launch_job.py ...>.
## Giả thuyết đang mở và bằng chứng
D1–D7 còn cần đo; cache exact parity đã đạt trên smoke10 sau fix (không chứng minh mọi mẫu).
Chưa có control chính thức dev-A; không dùng số dev50 cũ thay thế.
Cần xác minh native template local trước E1, không đoán XML/JSON tool protocol.
Giữ baseline mặc định và không sửa hành vi control khi chỉ thêm telemetry.
## Lỗi đã gặp và cách xử lý
66 tests hiện qua (outputs/logs/detach-check-*.log).
Shell nohup riêng đã không để lại worker control; chưa có metadata/output control.
Supervisor parity kết thúc không ghi completion; PIDs đã mất, artifact parity hoàn chỉnh.
Đã thêm session riêng + PID handshake và test worker CPU sống sau khi hàm detach trả về. Chưa chạy inference/train mới.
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
