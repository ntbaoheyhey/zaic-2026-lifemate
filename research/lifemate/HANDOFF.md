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
Đã có outputs/dev-ab.json: dev-A 152, dev-B 80; 75 ID cũ đều ở dev-A.
Manifest gốc bất biến; smoke/parity 10 ID dùng outputs/dev-a-smoke10.json.
53 tests, Ruff qua, gồm check SYSTEM trên cả catalog train/public thật.
Không có model inference hoặc held-out evaluation trong bước chia metadata.
## Bước tiếp theo
Implement telemetry, --no-prefix-cache, cache_parity.py và diagnose_runs.py.
Ghi SHA baseline_agent trước/sau; chỉ thêm logging, không đổi prompt/hành vi.
Sau kiểm tra, commit/chốt source rồi chạy parity/control bằng job nền duy nhất.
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
