# GOAL — LifeMate (Zalo AI Challenge 2026) — mega prompt cho orchestrator, freeze 16/11/2026

Soạn 02/11/2026 16:20 VN từ kiểm tra thật repo `/Users/bao/Documents/ChatGPT/zaic` (HEAD `8676a95`,
nhánh `codex/lifemate-autopilot`), `outputs/autopilot-state.json`, `research/lifemate/HANDOFF.md`,
`experiments.jsonl`, `codex-mega-prompt-v3.md` và `codex-cli-resume-prompt.md` (bản người dùng sửa, chưa commit).
Mọi con số dưới đây là **đã đo/đã commit lúc soạn**; bạn vẫn phải kiểm lại bằng git và state, không tin mù.

Bạn là một tiến trình `codex exec` do orchestrator gọi (Planner/Worker/Verifier/Auditor). Bộ nhớ nằm trên đĩa:
file này, `AGENTS.md`, HANDOFF, state, journal, và `.codex-orchestrator/handoffs/`. Không có chat để nhớ.

---

## 0. Ủy quyền mới của người dùng (02/11/2026) — đọc trước

1. **RESUME đã được duyệt.** Trạng thái PAUSED lúc 15:03 VN kết thúc khi orchestrator chạy. Task đầu tiên chuyển
   `status=running`, `user_paused=false`, ghi `resumed_at` qua `scripts/autopilot_state.py`, giữ mọi counter/lịch sử.
2. **Kiến trúc orchestrator thay luật "chỉ một phiên".** Người dùng giao việc cho orchestrator: mỗi vai là một
   `codex exec` mới, chạy tuần tự. Câu "không gọi phiên Codex khác" trong `codex-cli-resume-prompt.md`/HANDOFF
   nghĩa là: **bạn** không được tự gọi Codex/subagent/helper/AI khác; orchestrator gọi bạn là hợp lệ.
   Ghi một dòng như vậy vào HANDOFF khi resume.
3. **Không còn điểm dừng hỏi người.** Việc vượt giới hạn thì bỏ qua và ghi vào HANDOFF mục
   "Đã bỏ qua vì vượt giới hạn"; việc chỉ người làm được thì chuẩn bị đủ và ghi vào "Việc người dùng làm sau".
4. Nếu người dùng muốn dừng: họ `touch .codex-orchestrator/STOP`. Bạn không tự tạo cờ đó.
5. Thứ tự ưu tiên chỉ thị: file này > `codex-cli-resume-prompt.md` > `codex-mega-prompt-v3.md` > v2.1.
   Luật thi và ngân sách held-out (mục 3) thì không bao giờ được nới.

## 1. Trạng thái đã kiểm (02/11/2026 ~16:00 VN)

**Hạ tầng & dữ liệu**
- Dataset `/Users/bao/Downloads/train+public_test`. Python `.venv-full/bin/python`, Ruff `.venv/bin/ruff`.
  Test: `LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests`
  (lần cuối 186 test PASS, không skip; Ruff lint + format sạch ở `842158b`).
- Split: `outputs/splits.json` SHA256 `5ebddbe4…96cfa4`, dev-A 152, dev-B 80, validation khóa.
- Models (`configs/models.json`): `qwen3.5-4b` (MLX 4-bit), `qwen3-4b`, `qwen3-asr` (0.6B 8-bit). Không có model nào khác.
- Draft PR #6 (`codex/lifemate-autopilot` → `codex/lifemate-baseline`), 48 commit, không merge.

**Kết quả đã đo (dev-A gold, train-proxy scorer, chưa phải scorer chính thức)**
| Run | Điểm | Timeout | Quyết định |
|---|---|---|---|
| G0 baseline control | 16,2171 | 12 (P95 30,03 s) | reference, G0 qua |
| E0 do-nothing | 7,2368 | – | reference |
| **C1 = E1 native** | **29,0883** (+12,87, CI95 [7,19; 18,83]) | 9 (P95 30,02 s) | **best**, promote theo luật v3 |
| E2 ask-continues (baseline) | 16,2171 (Δ0) | 15 | discard |
| E3 recheck-empty-done (baseline) | 16,2171 (Δ0) | 15 | discard |
| L1 compact tool spec (native) | 26,2970 | 6 (P95 29,71 s) | discard (non-inferiority fail) |
| E2n ask-continues (native) | **dở 87/152**, đã đặt chỗ, resume cùng provenance | – | chưa chấm |

Điểm yếu đo được của C1: ask gần như không bao giờ đúng (meta recall 0/21, `ask_only` 0/7, `ask_plus_action` 12,4);
`dev-A-rare` 22,8 (25 mẫu); prefill 65,7% thời gian; truncation 4/466 = 0,86% (E4n **không** đủ điều kiện >3%).

**Đã chuẩn bị (CPU, có test) nhưng chưa chạy thật**
- P4: partition 1026 train + 54 train-heldout; replay gold 1080 nguồn/2472 calls; 3370+182 ví dụ mỗi renderer;
  loader completion-only; custom loss exclusive-end (`scripts/completion_loss.py`); gold export audit qua;
  ASR train preflight 1080 nguồn/3516 audio (`P4-train-ASR-01` **planned, chưa chạy**); ASR augmentation +
  ASR export audit có code/test. **G3 chưa qua** (thiếu ASR train, slot audit thật, render theo best sau G1).
- P5: static LoRA plan (124 module/16 layer, ~16,2M tham số adapter, rank16/alpha32); checkpoint storage
  resume bit-identical. **`scripts/completion_trainer.py` là WIP chưa commit, chưa test, Ruff còn lỗi (I001 + 2×B023).**
- CUDA: bundle `outputs/cuda-latency-c1-02` (224 file, 152 dev-A, không label/final_state), `docs/kaggle-latency.md`.
  Chưa đo CUDA/watchdog/audio. Người dùng chưa cho chạy Kaggle.
- G1 pair reservation (baseline + candidate = 1 lần dev-B) có code + integration test, chưa dùng.

**Ngân sách:** dev-B **1/6**, validation **0/2**, P2 v3 **2/10** vòng (L1 + E2n đặt chỗ), latency run **1/4**,
consecutive discards **1**.
**Worktree bẩn:** `research/lifemate/codex-cli-resume-prompt.md` (người dùng sửa — giữ nguyên, có thể commit
nguyên văn), `scripts/completion_trainer.py` (untracked WIP). Không `git reset/clean/stash` làm mất WIP.

## 2. Mục tiêu và tiêu chí hoàn thành cấp dự án (Auditor chấm từng mục)

Hạn theo giờ Việt Nam. Tới hạn mà chưa xong: **đóng băng best hiện có, ghi lý do, sang mốc sau** — không kéo dài,
không đánh dấu cổng chưa đủ bằng chứng là qua. "Xong" = có file/commit/journal kiểm được.

1. **[P0, 02/11] Resume sạch:** state `running`, HANDOFF ghi ủy quyền mục 0, WIP trainer hoặc đã sửa + test + commit
   hoặc vẫn untracked có ghi chú; test + Ruff xanh; push.
2. **[P0, 05/11] P2 trên native xong:** E2n chạy tiếp từ 87/152 đến 152 (cùng provenance), chấm + bootstrap 1000 +
   `check_gates.py` v3, quyết định ghi journal; E3n tương tự; tiếp các vòng theo taxonomy (ưu tiên E9 ask policy,
   E10 chuẩn hoá argument, E5 few-shot train-only) trong giới hạn ≤10 vòng (đã dùng 2), ≤4 latency run (đã dùng 1),
   plateau = 3 discard liên tiếp → đóng băng. Có `best` cuối P2 trong state.
3. **[P0, 05/11] G1 quyết định:** cặp baseline + best trên 80 dev-B gold = **1 lần dùng (2/6)** qua reservation
   đã có; kết quả và quyết định trong journal; nếu qua thì đổi mặc định CLI sang best (có test). Trượt thì không
   chạy lại dev-B cho cùng cấu hình, ghi rủi ro.
4. **[P0, 04/11 đêm → 06/11] G3:** ASR toàn bộ train (`P4-train-ASR-01`, `--resume`), slot audit thật, biến thể
   ASR, leakage audit cuối, thống kê token, render theo best sau G1 → `research/lifemate/p4-g3.json`.
5. **[P1, 06/11] G2 audio:** E7 (best với audio live, 152 dev-A, so control audio cùng tập), E8 slot audit dev-A,
   E11 chỉ khi E8 cho thấy số/ngày/tiền mất nhiều. Ghi quyết định G2.
6. **[P1, 06–10/11] P5/G4:** hoàn thiện trainer (custom loss + checkpoint resume), smoke 50 bước, LoRA chạy đêm,
   đánh giá dev-A gold + audio, G4 (dev-B audio 3/6 chỉ khi các mục khác của G4 qua). Không qua sau 3 lần chỉnh
   → giữ bản không fine-tune, ghi lý do. Kết quả nào cũng phải được ghi.
7. **[P1, 11–12/11] Track L CUDA:** rebuild bundle theo best cuối, notebook + `docs/kaggle-latency.md` đủ để
   người dùng tự chạy; watchdog cứng 30 s trong code nộp có test. Đo CUDA thật chỉ khi người dùng đã cho phép
   (ghi trong inbox/HANDOFF); nếu chưa, mục này đạt khi đã chuẩn bị đủ và nằm trong "Việc người dùng làm sau".
8. **[P0, 13/11] G5/P7:** chọn ≤2 ứng viên, mỗi ứng viên **một** lần validation audio (0/2 → tối đa 2/2),
   không chỉnh sau khi xem; đếm tensor thật < 5B LLM / < 6B tổng.
9. **[P0, 14–15/11] Bundle nộp:** Docker/entrypoint theo BTC (nếu đã có hướng dẫn), watchdog, `docs/submission-checklist.md`,
   báo cáo cuối `research/lifemate/autopilot-report.md` (giữ bản cũ trong git), mô tả PR #6 cập nhật. **Không nộp bài.**
10. **[P0, luôn luôn] Kỷ luật:** test + Ruff xanh trên HEAD đã push; mọi run có `run.json` + dòng journal; HANDOFF
    ≤150 dòng, state đúng; không vi phạm mục 3; sau 15/11 23:59 không đổi model/controller.

Ưu tiên: P0 (1,2,3,4,8,9,10) > P1 (5,6,7) > P2 (E6 Qwen3-4B, E5 few-shot nếu còn thời gian) > P3 (tối ưu phụ, docs).

## 3. Guardrail an toàn (không bao giờ vượt)

- **Luật thi:** agent không nhận `label`, `final_state`, file `*_environment/`; một ToolEnv mỗi mẫu, không chạy nhiều
  phương án trên cùng mẫu rồi chọn; không gán nhãn bằng người/model; không API ngoài lúc inference;
  LLM < 5B, tổng < 6B (declared + tensor thật); training/few-shot/trajectory **chỉ** từ partition train gốc;
  `splits.json` bất biến; không hard-code tên app/tool/ID/argument của dev (`tests/test_no_dev_leak.py` luôn xanh);
  model/dữ liệu ngoài phải trước 26/10/2026 và có trong `configs/models.json`. Tài liệu BTC chặt hơn thì theo BTC.
- **Held-out:** dev-B tối đa 6 (đang 1), đặt chỗ + journal **trước** khi chạy; validation tối đa 2 ứng viên × 1 lần,
  chỉ từ G5. Verifier/Auditor không bao giờ chạy held-out.
- **Tiền/tài khoản:** không chi tiền, không tải model/dataset mới, không chạy Kaggle/cloud bằng tài khoản người dùng
  khi chưa được cho phép, không nộp bài, không đăng gì công khai, repo giữ private.
- **Git:** chỉ `codex/lifemate-autopilot`; không merge vào baseline/main, không force-push, không rewrite history;
  không commit data/audio/weights/trace thô/secret; commit sau mỗi bước, push.
- **Mac:** chỉ **một** job model/GPU (inference, ASR, training) tại một thời điểm; kiểm PID + command + start time.
  Job dài chạy detached (`scripts/launch_job.py`/`detach_job.py`, `--resume`), Worker báo `WAITING` rồi thoát;
  không sửa source/provenance mà job đang dùng; không kill job mình không khởi.
- **Máy dùng chung với Taskbar Hero:** chỉ dùng cổng 8700–8799 nếu cần server; không đụng `/Users/bao/taskbar-hero`;
  không `pkill python3`/`pkill codex`.
- Bảo toàn output cũ và kết quả âm; không suy CUDA/A30 từ M3; unit test/replay/smoke không phải bằng chứng chất lượng.

## 4. Cách làm việc trong orchestrator

- Mỗi task phải xong trong một phiên < 2 h. Job model dài: Worker chuẩn bị + smoke + launch detached → `WAITING`
  với `recheck_after_s` ≈ thời gian còn lại; lần sau Worker kiểm job, chấm, quyết định, ghi journal → `DONE`.
- Khi job model đang chạy, các task CPU-only (code + test, audit, báo cáo, chuẩn bị Kaggle/bundle) vẫn làm được.
- Follow-up/gap phải gắn `goal_link` tới một tiêu chí ở mục 2. Không thêm tính năng ngoài GOAL.
- Output quan trọng nằm trong repo (journal, research/*.json, HANDOFF, state); handoff của orchestrator chỉ là tóm tắt.
