# HANDOFF — cập nhật 2026-11-01T22:59:55+07:00, base commit 62b0f217ceebe40e0538312adb403defbffe8c45
## Giai đoạn và cổng hiện tại
P0 đang khởi tạo hạ tầng. Chưa qua G0. Làm theo codex-mega-prompt-v2.1.md.
Nhánh codex/lifemate-autopilot; draft PR #6: https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/6.
## Cấu hình tốt nhất hiện tại
baseline, không flag thử nghiệm, Qwen3.5-4B MLX 4-bit + Qwen3-ASR-0.6B 8-bit.
dev-A gold/audio chưa đo. Số dev50 cũ: gold 12.00, audio 6.67 (proxy).
## Job đang chạy
Không có. Đã kiểm ps trước bootstrap; chưa tải thêm model/dataset.
## Bước vừa xong
Telemetry/cache flag, parity runner và job supervisor đã có; 59 tests/Ruff qua.
Baseline policy AST giữ nguyên sau khi bỏ các field logging; SHA trong p0-telemetry-audit.json.
Supervisor giữ lock/PID identity, reserve held-out use trước run, cleanup process group.
Dev-A 152 / dev-B 80, smoke10 riêng; chưa dùng dev-B/validation cho eval.
## Bước tiếp theo
Commit/chốt source rồi launch P0-cache-parity-01 bằng scripts/launch_job.py.
Lệnh worker: .venv-full/bin/python scripts/cache_parity.py --root /Users/bao/Downloads/train+public_test
--model models/qwen3.5-4b-4bit --prefix outputs/p0-cache-parity-01 (manifest smoke10 mặc định).
Hai lượt nối tiếp, gold, timeout120 chẩn đoán; không dùng timing này cho cổng 30 giây.
Trong lúc parity chạy, chỉ viết scripts/tests chẩn đoán; không đổi src/lifemate.
Sau parity: nếu không khớp dừng P2 để sửa; nếu qua, chạy control dev-A gold 30s.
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
