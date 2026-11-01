# Scheduled: checkpoint và tiếp tục mỗi 30 phút

Automation ID: lifemate-l-u-handoff-v-ti-p-t-c-m-i-30-ph-t.
Loại: heartbeat của chính chat LifeMate, chu kỳ 30 phút, trạng thái ACTIVE.
Tạo theo yêu cầu người dùng ngày 02/11/2026. Không tạo task/chat riêng mỗi lượt.

Đây là nhắc checkpoint định kỳ cho chương trình LifeMate đang thực hiện trong chat này, không phải một nhiệm vụ mới. Làm việc tại /Users/bao/Documents/ChatGPT/zaic. Đọc AGENTS.md, research/lifemate/HANDOFF.md và outputs/autopilot-state.json; chỉ đọc phần liên quan của research/lifemate/codex-mega-prompt-v2.1.md nếu cần.

Trước tiên lưu tiến độ: chạy .venv-full/bin/python scripts/job_status.py --write-handoff để kiểm PID identity, số mẫu hoàn tất và trạng thái thực của job. Cập nhật HANDOFF (tối đa 150 dòng) với giai đoạn, việc đã xong, việc đang dở, lỗi và bước tiếp theo cụ thể. Nếu cập nhật JSON state, dùng scripts/autopilot_state.py để ghi atomic; giữ nguyên các bộ đếm dev-B/validation và không tự đánh dấu cổng đã qua khi chưa đủ bằng chứng. Tạo một bản sao mới có timestamp trong outputs/handoff-backups/ chứa HANDOFF.md, autopilot-state.json, experiments.jsonl và thông tin git HEAD/status; không ghi đè các bản sao cũ hoặc sao chép dataset/weights/raw traces.

Sau khi lưu xong, tiếp tục đúng bước tiếp theo của chương trình v2.1 từ checkpoint. Nếu job model còn sống, không chạy trùng hoặc chạy model thứ hai; theo dõi job và làm việc độc lập được phép trong giai đoạn hiện tại. Không sử dụng subagent hoặc helper; toàn bộ công việc phải được thực hiện trực tiếp trong chat chính. Không merge/force-push, không chi tiền hoặc vượt ngân sách held-out. Nếu người dùng đã yêu cầu tạm dừng, chương trình đã hoàn tất, hoặc đang chờ quyết định bắt buộc theo mục 1.3/6.4, chỉ lưu checkpoint và giữ nguyên trạng thái đó, không tự vượt qua điều kiện dừng.
