# Prompt cho Codex CLI: dựng lại orchestrator v2 để LifeMate tự chạy tiếp (02/11/2026, tối)

> Cách dùng (Codex app): mở thư mục `/Users/bao/Documents/ChatGPT/zaic` làm workspace, tạo một chat mới, chọn
> quyền **Full access** (hoặc chấp nhận khi app hỏi quyền mạng và ghi file), rồi dán toàn bộ file này.
> Codex chỉ **chuẩn bị**: kiểm repo, viết GOAL/seed v2, init và test bằng codex giả. Nó **không tự khởi chạy**
> orchestrator, vì agent không được gọi agent khác, và tiến trình khởi từ chat app có thể chết khi chat kết thúc.
> Lệnh khởi chạy do người dùng chạy trong Terminal ở bước cuối.
>
> Ghi chú cho Codex khi chạy trong app: nếu sandbox chặn mạng (`git fetch/pull` lỗi) hoặc chặn ghi
> `.git/info/exclude`, đừng tìm cách lách. Ghi đúng lệnh cần chạy vào phần tóm tắt cuối để người dùng tự chạy
> trong Terminal, rồi làm tiếp các bước không cần mạng. Mọi lệnh chạy lâu (test đầy đủ) thì ghi log ra file và chỉ
> đọc đuôi log. Không mở job model nào trong phiên này.

---

Bạn là Codex trong repo `/Users/bao/Documents/ChatGPT/zaic` (LifeMate, Zalo AI Challenge 2026, freeze 16/11/2026).
Nhiệm vụ: dựng **orchestrator v2** để các phiên `codex exec` mới tiếp tục phát triển dự án tự động đến freeze.
Làm trực tiếp trong phiên này, không dùng subagent/helper, không khởi chạy orchestrator.

## 1. Nhánh và script (trạng thái git mới nhất, 02/11 23:37 VN)

Người dùng vừa chạy `git fetch --prune`, `git rebase origin/main` và `git push -u origin codex/lifemate-autopilot`. Kết quả:
- Trên GitHub, `codex/lifemate-baseline` và `codex/lifemate-autopilot` cũ **đã bị xoá**. Có vẻ PR #6 đã được merge
  vào `main` (orchestrator nằm trong `main` ở `tools/codex-orchestrator/`, commit `d15adc6`). Xác minh bằng
  `gh pr view 6 --json state,mergedAt,baseRefName` (nếu có `gh`) và `git log --oneline -5 origin/main`.
- `codex/lifemate-autopilot` local đã được rebase lên `origin/main` và push lại thành **nhánh mới** (đang
  track `origin/codex/lifemate-autopilot`).

Việc của bạn:
1. `git status`, `git branch -vv`, `git log --oneline origin/main..HEAD` (commit nào chưa có trên main). Không
   `reset/clean/stash` làm mất WIP. Không force-push.
2. Từ giờ: **nhánh làm việc là `codex/lifemate-autopilot`, PR đích là `main`**. Không còn nhánh baseline. Không merge
   vào `main`. Khi đã có commit mới, mở **một draft PR mới** `codex/lifemate-autopilot → main` (`gh pr create --draft`,
   nếu `gh` có sẵn; không có thì ghi lệnh để người dùng tự chạy). PR #6 chỉ còn là lịch sử.
3. Sửa `AGENTS.md` và `research/lifemate/HANDOFF.md` cho đúng nhánh/PR mới: thay mọi chỗ ghi
   `codex/lifemate-baseline` hoặc "PR #6" bằng `main` và draft PR mới. Chạy test + Ruff, commit, push.
4. Script orchestrator giờ nằm ngay trong cây làm việc ở `tools/codex-orchestrator/`. Kiểm
   `grep -n "at capacity" tools/codex-orchestrator/*.py`: phải có bản sửa lỗi capacity. Nếu không có, dùng
   `.codex-orchestrator/src/orch-lifemate.py`. Thư mục này không được git theo dõi nên rebase không đụng tới; nếu nó
   mất thì ghi lại.
5. Copy script vào `.codex-orchestrator-v2/src/orch-lifemate.py`, kèm `test/` (codex giả + `run-tests.sh`). Thêm
   `/.codex-orchestrator-v2/` vào `.git/info/exclude`. **Giữ nguyên `.codex-orchestrator/`** (lịch sử lượt 1).
   Không sửa script trong `tools/` nếu không cần. Nếu có sửa thì sửa trong repo, có test, commit trên nhánh làm việc.

## 2. Kiểm trạng thái thật trước khi viết GOAL (chỉ in số tổng hợp, ≤40 dòng mỗi lệnh)

Đọc `research/lifemate/HANDOFF.md`, `outputs/autopilot-state.json`, đuôi `research/lifemate/experiments.jsonl`,
`.codex-orchestrator/queue.json` và các file `.codex-orchestrator/handoffs/T0*.md`. Xác minh và ghi lại:

- **Job nền:** còn job model nào chạy không (PID + command + start time). Lượt 1 đã khởi job **G2 baseline dev-A
  live-audio control** (T011, supervisor 70042). Nếu job còn sống thì để nó chạy. Nếu đã chết giữa chừng thì ghi
  số mẫu đã xong và việc có resume được với cùng provenance không.
- **Kết quả lượt 1:** E2n, E3n, E9, E10 đã chấm (discard/skip, C1 vẫn best), trainer LoRA xong (T012), bundle CUDA
  + watchdog 30 s xong (T014), ASR toàn bộ train xong (T009: 1080 nguồn/3516 audio).
- **G1:** orchestrator ghi PASS, nhưng theo báo cáo sau đó G1 **trượt guard latency**: C1 hơn baseline +6,98 trên
  dev-B, nhưng P95 29,4 s so với 28,9 s. Tính lại từ metrics đã có, không chạy lại model:
  `scripts/check_gates.py` theo v3 (timeouts ≤ control, P95 ≤ control + 1,0 s) và đúng tiêu chí v3 §7.3. Ghi kết
  luận thật vào `research/lifemate/g1-recheck.json`. Không sửa dòng journal cũ, chỉ append.
- **G3 (T017):** đang làm dở thì dừng. Ghi phần nào đã có (slot audit, biến thể ASR, leakage, token, render) và
  phần nào còn thiếu.
- Bộ đếm hiện tại: dev-B x/6, validation y/2, P2 rounds, consecutive discards. Đọc từ state, không đoán.
- Test + Ruff trên HEAD: `LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests`,
  `.venv/bin/ruff check .`, `.venv/bin/ruff format --check .`.

## 3. Viết `.codex-orchestrator-v2/src/GOAL.md` (mega prompt)

Dùng cấu trúc của `.codex-orchestrator/GOAL.md` (lượt 1) và cập nhật theo số thật ở bước 2:

- **§0 Ủy quyền:** người dùng yêu cầu chạy tiếp tự động ngày 02/11 (tối). Mỗi vai là một `codex exec` mới do
  orchestrator gọi, và việc này hợp lệ; bản thân Worker không gọi agent khác. Không có điểm dừng hỏi người.
  Thứ tự chỉ thị: GOAL v2 > `codex-cli-resume-prompt.md` > v3 > v2.1. Nhánh/PR: theo mục 1 của prompt này (PR đích là `main`, PR #6 cũ đã đóng/merge).
- **§0 Quyết định người dùng đã chốt:** (a) ASR train của T009 được chấp nhận. Lần in transcript thô trước đây là
  lỗi vệ sinh log, không phải vi phạm luật thi. Không chạy lại ASR, không chặn task nào vì lý do đó; từ nay chỉ in
  số tổng hợp. (b) Giữ toàn bộ guardrail ở mục 3 của GOAL lượt 1. Người dùng đã rút lại ý "bỏ hết giới hạn".
- **§1 Trạng thái đã kiểm:** bảng kết quả (G0, C1, E2/E3, L1, E2n, E3n, E9, E10, G1 dev-B và kết luận recheck),
  việc đã xong, việc dở, ngân sách, worktree.
- **§2 Tiêu chí hoàn thành (đánh số, có hạn VN, kiểm được):**
  1. G1 chốt đúng luật: nếu recheck xác nhận chỉ trượt latency thì ghi rủi ro, giữ C1 làm best làm việc, và mở
     track L ngay (L3 chặn lặp call, L4 dừng mềm theo thời gian; mỗi cái một yếu tố, 152 dev-A, so với C1). Không
     chạy lại dev-B cho cùng cấu hình. Chỉ đổi mặc định CLI khi một cấu hình qua G1 thật.
  2. G3 xong (`research/lifemate/p4-g3.json`) từ ASR đã có — hạn 06/11.
  3. G2 audio: E7 + control audio + E8 (+E11 nếu cần) và quyết định G2 — hạn 06/11.
  4. P5/G4: LoRA smoke, train đêm, đánh giá, G4 — hạn 10/11. Tối đa 3 lần chỉnh, nếu không qua thì giữ bản không
     fine-tune.
  5. Track L CUDA: bundle theo best cuối, watchdog, hướng dẫn Kaggle cho người dùng — hạn 12/11.
  6. G5 từ 13/11: tối đa 2 ứng viên, mỗi ứng viên một lần validation audio; đếm tensor thật.
  7. Bundle nộp, checklist, báo cáo cuối, mô tả draft PR mới vào `main` — hạn 15/11 23:59. Không nộp bài, không merge.
  8. Kỷ luật luôn luôn: test + Ruff xanh trên HEAD đã push, journal mọi run, HANDOFF ≤150 dòng.
- **§3 Guardrail:** chép nguyên mục 3 của GOAL lượt 1 (luật thi, held-out 6/2, không tiền, không model mới, chỉ
  nhánh `codex/lifemate-autopilot`, không merge vào `main`, không force-push, một job model mỗi lúc, cổng 8700–8799, không đụng
  `/Users/bao/taskbar-hero`).
- **§4 Cách làm:** task < 2 h; job dài chạy nền → `WAITING`; follow-up phải có `goal_link`.
  **Mới:** acceptance criteria của một thí nghiệm là "đã chạy, đã chấm, quyết định keep/discard đã ghi". Kết quả
  âm (discard) vẫn là PASS. Verifier chỉ FAIL khi bằng chứng thiếu hoặc sai, không FAIL vì điểm thấp.

## 4. Viết `.codex-orchestrator-v2/src/seed.json` (10–16 task, theo đúng thứ tự)

Mỗi task có `title`, `detail`, `acceptance_criteria[]` (kiểm được bằng file/commit), `depends_on[]` (tiêu đề),
`priority`, `goal_link`. Gợi ý thứ tự, sửa theo trạng thái thật ở bước 2:
1. RESUME-v2: kiểm job, state `running`, HANDOFF/AGENTS ghi ủy quyền v2, quyết định T009 và nhánh/PR mới, test + Ruff, commit, push, mở draft PR mới vào `main`.
2. G1 recheck và quyết định (chỉ CPU, từ metrics có sẵn).
3. G2: hoàn tất/resume control audio, rồi E7 trên C1 (cùng id), E8, quyết định G2.
4. G3: hoàn tất phần còn thiếu của T017.
5. L3 chặn lặp call: code + test (CPU), rồi run 152 dev-A và quyết định.
6. L4 dừng mềm theo thời gian: code + test, rồi run và quyết định.
7. P5: LoRA smoke 50 bước (phụ thuộc G3).
8. P5: train LoRA đêm (detached), rồi đánh giá dev-A gold + audio, G4.
9. Track L CUDA: rebuild bundle theo best cuối + docs Kaggle (phụ thuộc quyết định G2/G4).
10. G5: chọn ứng viên + validation (`"not_before": "2026-11-13T00:00:00+07:00"`).
11. Bundle cuối + checklist + báo cáo + mô tả draft PR vào `main` (phụ thuộc G5).
Không thêm task trùng việc đã PASS ở lượt 1.

## 5. Init, test, in lệnh chạy (không tự chạy)

```
cd /Users/bao/Documents/ChatGPT/zaic/.codex-orchestrator-v2/src
REPO=/Users/bao/Documents/ChatGPT/zaic ORCH_HOME=/Users/bao/Documents/ChatGPT/zaic/.codex-orchestrator-v2 python3 orch-lifemate.py init --seed seed.json
bash test/run-tests.sh        # phải ra "N passed, 0 failed"; nếu FAIL thì sửa trước khi bàn giao
REPO=/Users/bao/Documents/ChatGPT/zaic ORCH_HOME=/Users/bao/Documents/ChatGPT/zaic/.codex-orchestrator-v2 python3 orch-lifemate.py status
```
Kiểm `git status` không có file nào của `.codex-orchestrator-v2/`. Commit + push các thay đổi trong repo nếu có
(HANDOFF, g1-recheck.json), **không** commit thư mục orchestrator.

Viết `.codex-orchestrator-v2/src/RUN.txt` 5 dòng, mọi lệnh đều có cả `REPO=` và `ORCH_HOME=`:
```
1 status:  REPO=… ORCH_HOME=… python3 …/orch-lifemate.py status
2 start:   cd …/src && REPO=… ORCH_HOME=… CODEX_FLAGS='--dangerously-bypass-approvals-and-sandbox' STOP_AT=2026-11-16T00:00:00+07:00 nohup python3 orch-lifemate.py run >> ../orch.out 2>&1 &
3 inbox:   echo "- [ ] việc" >> …/.codex-orchestrator-v2/inbox.md
4 log:     tail -n 20 …/.codex-orchestrator-v2/logs/orchestrator.log
5 stop:    touch …/.codex-orchestrator-v2/STOP   (khẩn: pkill -f orch-lifemate.py; pkill -f "codex exec.*-C /Users/bao/Documents/ChatGPT/zaic")
```
Kết thúc phiên bằng tóm tắt ≤15 dòng bằng tiếng Việt: trạng thái thật đã kiểm (nhánh/PR, G1, G2 job, G3), số task
trong seed, kết quả test, và **dòng lệnh 2 của RUN.txt** để người dùng tự khởi chạy.
