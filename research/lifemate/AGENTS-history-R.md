# LifeMate v8 — Phiên R (Research & Cải tiến)

- **PROMPT HIỆN HÀNH (04/11 19:30):** Phiên R → `research/lifemate/codex-v9-R.md`; đọc `INBOX-R.md` và `R-NOW.md` đầu mỗi lượt.
- **CHỈ THỊ MỚI NHẤT 04/11/2026 19:00 VN (ưu tiên trên mọi dòng bên dưới):** Phiên R đọc `research/lifemate/INBOX-R.md` ở đầu mỗi lượt và làm theo mục `[mới]`; phân luồng Mac/Kaggle và giới hạn đĩa theo `research/lifemate/codex-v8.2-phan-luong.md`.

- Lệnh mới nhất 2026-11-04T18:39:59+07:00: người dùng yêu cầu “save handoff and pause”. R PAUSED, user_paused=true, đúng lịch B/R PAUSED. Không poll/push/train/gộp/nghiên cứu tiếp trước khi được cho tiếp tục; không hủy fastpair-h150 acc6 hoặc giải phóng claim running. Đã lưu HANDOFF-train và state; main export/common48 đã COMPLETE và xác minh.

- Lệnh mới nhất04/11/2026 16:45: người dùng yêu cầu dùng model main fine-tuned để sinh submission trên Kaggle. R ưu tiên hoàn tất main, chọn/gộp/kiểm checkpoint rồi giao P với yêu cầu tạo public634; request user-main-ft-submission-01 trong candidates.json. P vẫn phụ trách đánh giá/submission và các kiểm tra pipeline.
- Chỉ thị mới nhất 2026-11-04T15:06:19+07:00: `research/lifemate/codex-v8-R.md` ghi đè xung đột bên dưới; người dùng cho tiếp tục, user_paused=false. Làm một mình tại worktree train, nhánh codex/lifemate-train.
- R lọc trên heldout train; không chấm dev-A152 để chọn, không đổi BEST/submission. Giao ứng viên atomic qua outputs/handoff/candidates.json.
- Đúng lịch B mỗi giờ ACTIVE theo v8 R. Pool acc1–acc8, tối đa4 account R; giữ khóa v7.2. Không model Mac/helper/subagent/browser hoặc push trùng.

# LifeMate v7 — Phiên B (Train)

- Lệnh mới nhất 2026-11-04T14:23:40+07:00: người dùng yêu cầu “dừng phiên này và lưu handoff”. B PAUSED, user_paused=true; đúng lịch B PAUSED. Không poll/push/train/gộp/nghiên cứu đến khi được cho tiếp tục; giữ nguyên job main acc7, GPU smoke acc8 và các claim running.
- Bổ sung 04/11/2026: người dùng đã cấp token và yêu cầu thêm acc8; kiểm CLI/quota và smoke CPU/GPU private trước khi dùng cho model, lưu token local mode600.
- Lịch sử tiếp tục 2026-11-04T14:03:24+07:00: người dùng nhắn “tiếp tục công việc”. B ACTIVE, user_paused=false; bật lại đúng lịch B. Kiểm job main-resume hiện có trước rồi tiếp tục B1–B5 theo v7.1 và claims acc1–acc8 v7.2; không tạo job trùng.
- Lịch sử dừng 2026-11-04T12:43:29+07:00: người dùng nhắn “tạm dừng”. B PAUSED, user_paused=true; đúng lịch B đã PAUSED. Không poll, push, gộp, train mới hoặc tiếp tục nghiên cứu đến khi người dùng cho tiếp tục. Không hủy job Kaggle v7-b-main-resume-01 trên acc7 và không giải phóng claim running của nó.
- Lịch sử tiếp tục 2026-11-04T11:21:05+07:00: người dùng nhắn “tiếp tục”. B ACTIVE, user_paused=false; bật lại đúng lịch B. Tiếp tục B1–B5 theo v7.1 và claims v7.2; kiểm job hiện có trước, không tạo trùng.
- Chat B dùng worktree train và chỉ commit/push nhánh `codex/lifemate-train`; không merge main, force-push hoặc rewrite history.
- Chỉ thị tài khoản mới nhất: `research/lifemate/codex-v7.2-accounts.md` ghi đè mọi phân chia/nhường cũ; dùng chung acc1–acc8 qua kaggle-claims.json, khóa mkdir trước mọi cập nhật/push, tối đa3 tài khoản/phiên, chọn quota lớn nhất đủ job+3h; không đọc handoff/accounts.json nữa.
- Chỉ thị công việc: `research/lifemate/codex-v7.1-B.md` ghi đè mọi phần xung đột; tiếp tục B0–B5, mọi model run chỉ trên Kaggle.
- Nguồn chỉ thị: `research/lifemate/codex-v7-B-kaggle-followup.md` ghi đè phần xung đột của `research/lifemate/codex-v7-B.md`.
- Làm một mình, không helper/subagent/AI khác, orchestrator hoặc trình duyệt. Không dọn disk.
- Đọc AGENTS, HANDOFF-train, train-state, outputs/BEST và handoff/models trước làm/sau nén; kiểm PID, command, start time thật.
- Mọi train/inference/CER/gộp adapter/conversion của B chỉ trên Kaggle acc1–acc8 đã giữ chỗ theo v7.2. Không model run trên Mac.
- Mac chỉ git, code, test/Ruff, preflight, đóng gói, CLI, chấm prediction CPU nhẹ; không tải model gộp lớn về rồi upload lại.
- Mỗi tài khoản một GPU job; kiểm quota và inventory trước push, không gửi job dài khi còn dưới 3 giờ. Poll cách ít nhất 15 phút.
- Notebook/dataset luôn private. Preflight bốn layout, notebook mới smoke ngắn trước run dài; nhắc Share group Zalo AI Challenge 2026 quyền xem.
- Train/heldout chỉ partition train gốc 1.081 mẫu; không dùng dev/public để train hoặc chọn checkpoint, không sửa splits; chỉ train full khi user nói đúng train full.
- Đúng base_model/revision trong configs/models.json; kiểm hash, từng lớp gộp và tensor thật: LLM <5B, tổng <6B.
- Giao kaggle_source private và hash qua outputs/handoff/models.json atomic, giữ metadata/đánh giá cũ. Không ghi BEST, state/reservation A/C, không dùng dev-B/validation/public.
- Mọi giữ/bỏ mới cùng Kaggle T4×2/dtype/pip; số Mac cũ là lịch sử. B không tự quyết BEST.
- B sở hữu train-state, HANDOFF-train, experiments-train; mỗi run một journal row, không ghi đè output cũ hay sửa source đang chạy.
- Sau task/job cập nhật state/HANDOFF ≤50 dòng, commit/push chỉ file B; không commit weights/data/audio/adapter/raw/prediction/secret/danh tính. Đường dẫn repo tương đối.
- Trước code commit: `LIFEMATE_DATA_ROOT=data PYTHONPATH=src:scripts ../../.venv-full/bin/python -m unittest discover -s tests`, `../../.venv/bin/ruff check .`, `../../.venv/bin/ruff format --check .`; đỏ thì không commit code.
- Giữ đúng một lịch B đã có, id lifemate-v7-b-ti-p-t-c-m-i-gi. User nói dừng thì pause lịch/phiên, không huỷ job Kaggle; không sửa lịch A/C.
- Khi chờ làm CPU phù hợp; lỗi lặp ba lần ghi blocker, sang task khác, quay lại đúng một lần. Diagnostic ≤40 dòng, log tail5, không in transcript/trace.
