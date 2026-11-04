# LifeMate v7 — Phiên B (Train)

- Chat B dùng worktree train và chỉ commit/push nhánh `codex/lifemate-train`; không merge main, force-push hoặc rewrite history.
- Chỉ thị mới nhất: `research/lifemate/codex-v7.1-B.md` ghi đè mọi phần xung đột; tiếp tục B0–B5, nhường acc2 cho C theo accounts.json, mọi model run chỉ trên Kaggle.
- Nguồn chỉ thị: `research/lifemate/codex-v7-B-kaggle-followup.md` ghi đè phần xung đột của `research/lifemate/codex-v7-B.md`.
- Làm một mình, không helper/subagent/AI khác, orchestrator hoặc trình duyệt. Không dọn disk.
- Đọc AGENTS, HANDOFF-train, train-state, outputs/BEST và handoff/models trước làm/sau nén; kiểm PID, command, start time thật.
- Mọi train/inference/CER/gộp adapter/conversion của B chỉ trên Kaggle acc2/acc4/acc5. Không model run trên Mac.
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
