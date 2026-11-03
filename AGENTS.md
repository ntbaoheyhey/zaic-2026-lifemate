# LifeMate — Phiên 2 trên Mac, v5

- Nguồn chỉ thị là `research/lifemate/codex-mega-prompt-v5-phien2.md`.
- Đây là yêu cầu tiếp tục mới; không còn pause ngày 03/11. Tôn trọng mọi stop mới.
- Làm một mình, trực tiếp, liên tục; không helper, subagent hoặc gọi AI khác.
- Không dùng thư mục điều phối cũ; giữ nguyên lịch sử của chúng.
- Không tạo checkpoint, lịch hoặc backup định kỳ ngoài ngoại lệ người dùng mới nhất.
- Ngoại lệ lịch 15 phút của chat CUDA đã bị người dùng thu hồi lúc 20:32 ngày 03/11; không tạo lại.
- Lịch này phải tôn trọng yêu cầu pause/stop mới nhất; không tự thêm lịch khác.
- Chỉ làm trên `codex/lifemate-autopilot`, cập nhật draft PR #7 vào `main`.
- Không merge, force-push, rewrite history, chi tiền hoặc nộp portal.
- Phiên 1 lo Kaggle, CUDA, LoRA, validation và bundle cuối trên `codex/lifemate-cuda`.
- Không sửa `.worktrees/` hoặc file của Phiên 1, gồm `experiments-cuda.jsonl`.
- Đọc kết quả CUDA qua remote và `outputs/kaggle/k5-*/results/` khi có.
- Đọc HANDOFF, state và BEST trước khi làm; sau nén context đọc thêm file này.
- Kiểm PID, command và start time thật trước khi khởi chạy job mới.
- Chỉ một job model trên Mac; job dài detached qua launch_job/detach_job, có resume.
- Không chạy tiếp `pub-baseline-01`; giữ output dở, trạng thái abandoned-by-user.
- Không thêm model/dataset ngoài `configs/models.json`; kiểm release, licence và tensor.
- Được chuyển model từ đúng base_model và base_revision đã khai báo, ghi cách và hash.
- LLM dưới 5B; tổng inference gồm ASR và adapter dưới 6B.
- Không đưa label, final_state hoặc hidden environment vào input agent.
- Một ToolEnv mỗi mẫu; giữ mọi actual call; không API ngoài lúc inference.
- Training, few-shot và trajectory chỉ từ partition train gốc.
- Không sửa `outputs/splits.json`; không dùng public prediction hoặc điểm để tuning.
- Không hard-code tên app, tool, ID, argument hay nội dung dev vào policy/ASR context.
- Dev-B đã dùng 2/6, chỉ Phiên 2 dùng; reserve và journal trước khi chạy cặp M8.
- Validation 0/2 thuộc Phiên 1; phiên Mac không chạy validation.
- Audio là thước đo chính trên 152 dev-A cùng ID với best hiện tại.
- Giữ khi delta và CI lower đều dương, hoặc delta ít nhất +2 điểm audio.
- Empty không giảm quá 2 mẫu; timeout không tăng quá 3 so với best audio hiện tại.
- Controller được lọc gold theo v4; audio cần delta ít nhất −1 khi gold CI lower >0.
- ASR-only giữ khi CER giảm, recall tên không giảm, P95 tăng tối đa 1 giây, trừ A1.
- Latency-only cần CI lower >−1 và timeout giảm ít nhất 3 hoặc P95 giảm ít nhất 2 giây.
- Latency-only vẫn giữ guard empty/timeout; M3 P95 chỉ cảnh báo, không suy tốc độ CUDA.
- Giữ gate legacy, v3 và v4; smoke/unit/parity không chứng minh chất lượng model.
- Mỗi thí nghiệm một yếu tố, cùng ID với control; code và test flag trước khi chạy.
- Không ghi đè output cũ; resume chỉ khi provenance giống hệt.
- Mac không rảnh nếu có job hợp lệ: M2, M3, M4, M5, M7 rồi M8; M6 theo bằng chứng.
- Queue giữ id, command, reason và conditions. M7 dừng nhánh sau 5 discard liên tiếp.
- CPU code/test/audit làm khi model chạy; source đang dùng phải bất biến.
- T009 ASR train đã được chấp nhận; không chạy lại vì vệ sinh log cũ.
- Mỗi model run đúng một journal row, tối đa một summary JSON; run.json giữ provenance.
- Không tạo plan, launch, reservation, receipt hoặc preflight riêng cho mỗi run.
- Giữ historical charges và mọi dòng journal cũ; held-out journal trỏ tới kết quả hoàn tất.
- BEST.json luôn mô tả best thật; prompt đổi thì render lại train vào output mới.
- Sau mỗi task/job: atomic state, HANDOFF, commit và push; kiểm kết quả Phiên 1.
- State chỉ có khóa v5 được chỉ định; lịch sử v4 giữ nguyên trong archive.
- HANDOFF tối đa 60 dòng, tiếng Việt có dấu cách, đúng mẫu v5 Phiên 2.
- Diagnostic tối đa 40 dòng; log chỉ tail 5; chi tiết mẫu chỉ lưu local gitignored.
- Không in raw transcript/trace, trừ đúng một mẫu train hoặc dev-A đang soi.
- Trước code commit: full unittest với LIFEMATE_DATA_ROOT, Ruff lint và format.
- Không commit data, audio, weights, raw, secret; journal aggregate là ngoại lệ.
- Đường dẫn trong code/docs/test phải tương đối; dữ liệu qua LIFEMATE_DATA_ROOT.
- Lỗi lặp 3 lần: ghi blocker, chuyển task khác, quay lại đúng một lần.
- Không có hạn ngày; tiếp tục khi còn giả thuyết có bằng chứng, dừng khi người dùng yêu cầu.

## Phiên 1 (CUDA) — chỉ trên codex/lifemate-cuda

- `research/lifemate/codex-mega-prompt-v5.1-phien1.md` ghi đè v5 ở các điểm được nêu; các luật v5 còn lại giữ nguyên.

- Nguồn chỉ thị hiện hành: `research/lifemate/codex-mega-prompt-v5-phien1.md`; mục này thay các luật sở hữu Phiên 2 ở trên khi có xung đột.
- Làm một mình trong worktree CUDA, không chạy inference hoặc train trên Mac.
- Chỉ đọc BEST, HANDOFF, experiments và state của Phiên 2. Ghi HANDOFF-cuda, experiments-cuda và cuda-state.
- Chỉ dùng acc1–acc5, CLI trong venv Kaggle riêng; credential local ngoài git. Dataset, kernel và output private; tải checkpoint ghim từ HF trong notebook.
- Không upload nhãn, final_state hoặc gold transcript dev/validation; phép đo gold bị chặn nếu cần upload chúng.
- Sau mỗi task/job: atomic state, HANDOFF-cuda tối đa 60 dòng, test + Ruff trước commit code, commit và push nhánh CUDA; không merge main.
- Người dùng đã xác nhận lại chat này là Phiên 1 ngày 03/11; chỉ thị Phiên 2 tự đính kèm không chuyển vai trò của chat này.
- Người dùng đã xoá lịch 15 phút ngày 03/11 lúc 20:32 VN. Không tạo lại lịch hoặc tự gửi nhắc định kỳ; tiếp tục công việc đang được cho phép.

- Yêu cầu mới nhất ngày 03/11: không mở tab ngoài hoặc điều khiển trình duyệt. Tiếp tục bằng CLI/API; sharing vẫn bỏ qua theo người dùng.

- Yêu cầu dừng mới nhất 2026-11-03T23:04:03+07:00: dừng hẳn Phiên 1 sau bàn giao và commit/push; không gửi job Kaggle mới, không huỷ job đang chạy. Chỉ tiếp tục khi người dùng yêu cầu mới.
