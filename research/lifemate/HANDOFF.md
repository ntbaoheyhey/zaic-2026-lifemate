# HANDOFF — cập nhật 2026-11-01T23:34:11+07:00, source commit 1e19b43 (cache boundary)
## Giai đoạn và cổng hiện tại
P0 đang khởi tạo hạ tầng. Chưa qua G0. Làm theo codex-mega-prompt-v2.1.md.
Nhánh codex/lifemate-autopilot; draft PR #6: https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/6.
## Cấu hình tốt nhất hiện tại
baseline, không flag thử nghiệm, Qwen3.5-4B MLX 4-bit + Qwen3-ASR-0.6B 8-bit.
dev-A gold/audio chưa đo. Số dev50 cũ: gold 12.00, audio 6.67 (proxy).
## Job đang chạy
P0-control-dev-A-gold-01: supervisor PID41244, worker PID41245; active=True.
Bắt đầu 2026-11-01T23:43:41+07:00; snapshot 2026-11-02T00:02:32+07:00: 92/152, ETA khoảng733s.
Log outputs/logs/p0-control-dev-a-gold-01.log; output outputs/p0-control-dev-a-gold-01.jsonl.
Dùng state/PID identity trước resume. Không sửa src/lifemate, không chạy model khác.
Launch ổn định qua scripts/detach_job.py + scripts/launch_job.py.
## Bước vừa xong
72 tests/Ruff qua; numeric gate checker chống nhầm smoke/mode/latency guard.
Tensor local bound 5,471,715,840 kể cả quant auxiliary; khai báo vẫn 5,597,873,664.
Cache parity26/26 và gold-replay A/B100 đã qua; G0 chỉ còn control đầy đủ.
## Bước tiếp theo
Đợi đủ152 và supervisor hoàn tất; không đánh giá partial run như kết quả đầy đủ.
Evaluate cùng root, outputs/dev-ab.json, partition dev-A; predictions prefix p0-control-dev-a-gold-01.
Output metrics: outputs/p0-control-dev-a-gold-01.metrics.json (phải chưa tồn tại).
Chạy diagnose_runs.py --runs <metrics> --output outputs/p0-control-dev-a-gold-01.diagnosis.json.
Ghi journal một dòng control, state.best.dev_a_gold và g0_checks.dev_a_gold_control; sau đó G0.
P1: E0 do-nothing dev-A, train-policy stats, diagnosis control; xác minh template local trước E1.
P2 chỉ bắt đầu sau G0; G1-pre cần toàn152 +10 điểm/CI/has_write/noop/latency trước dev-B.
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
