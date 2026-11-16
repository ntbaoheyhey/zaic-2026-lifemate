# HANDOFF — cập nhật 2026-11-01T23:34:11+07:00, source commit 1e19b43 (cache boundary)
## Giai đoạn và cổng hiện tại
P0 đang khởi tạo hạ tầng. Chưa qua G0. Làm theo codex-mega-prompt-v2.1.md.
Nhánh codex/lifemate-autopilot; draft PR #6: https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/6.
## Cấu hình tốt nhất hiện tại
baseline, không flag thử nghiệm, Qwen3.5-4B MLX 4-bit + Qwen3-ASR-0.6B 8-bit.
dev-A gold/audio chưa đo. Số dev50 cũ: gold 12.00, audio 6.67 (proxy).
## Job đang chạy
Không còn job được ghi nhận; kiểm last_job/output trước khi chạy tiếp.
Không sửa src/lifemate hoặc chạy model khác khi job model đang hoạt động.
## Bước vừa xong
74 tests/Ruff qua; job_status.py theo dõi cặp prediction/trace hoàn chỉnh.
User02/11: hạn chế subagent, chỉ dùng thật sự cần thiết; hiện chưa dùng agent phụ.
Tensor local bound 5,471,715,840 kể cả quant auxiliary; khai báo vẫn 5,597,873,664.
Cache parity26/26 và gold-replay A/B100 đã qua; G0 chỉ còn control đầy đủ.
## Bước tiếp theo
Control152 đã hoàn tất (returncode0); chưa chấm, cần evaluate ngay sau checkpoint.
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
Compaction: CLI0.166.0; session metadata của chat này báo context window258400.
Đã cấu hình180880 (70%) scope total; chưa xác minh client active đã nhận setting.
Receipt ~/.codex/handoffs/context-compact/config-20261101T170809-4f639e30.json.
Đã lưu checkpoint chuẩn bị nén; chưa có bằng chứng native compaction sau checkpoint.
Nguồn official: https://learn.chatgpt.com/docs/config-file/config-reference.
Không có native compact tool; không dùng app-server mới hoặc sửa transcript.
Scheduled checkpoint mỗi30phút ACTIVE: lifemate-l-u-handoff-v-ti-p-t-c-m-i-30-ph-t.
Prompt: research/lifemate/periodic-handoff-prompt.md; nhắc lưu rồi tiếp tục đúng phase.
Không có subagent nào được dùng trong lượt autopilot này.
## Cần người quyết
Chưa có. Không merge, force-push, chi tiền hoặc thêm model ngoài danh sách.
## Số lần đã dùng dev-B / validation
Dev-B 1/6 (P0 gold replay); validation 0/2. Không chạy lại audit này.
Một cặp control/candidate tính hai lần; split/dedup metadata không tính inference.
232 validation khóa cho model eval tới G5; splits.json gốc bất biến.
