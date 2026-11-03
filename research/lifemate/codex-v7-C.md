# LifeMate v7 — Phiên C (Deploy): cổng CUDA, submission trên Kaggle, Docker cuối

> Soạn ngày 04/11/2026 02:20 VN từ commit `198f4af`. Người soạn không chạy model; kiểm mọi số trong repo trước khi dựa vào.
>
> Có 3 phiên Codex chạy song song: A (Mac, giữ khe model trên Mac), B (Train, Kaggle acc2/acc4/acc5), **C (bạn, Deploy)**.

---

## 0. Cách làm việc

Bạn là Codex, làm **một mình, trực tiếp, liên tục**. **Prompt này là yêu cầu tiếp tục mới của người dùng.**

**Mục tiêu: pipeline CUDA chạy đúng và đủ nhanh cho cấu hình tốt nhất, để (1) tạo submission public trên Kaggle thay cho Mac, và (2) có Docker cuối cho A30 của BTC.**

**Giữ phiên luôn chạy khi người dùng ngủ:**
- Không kết thúc lượt khi còn task chưa xong. Chờ job Kaggle thì dùng vòng `sleep 600` rồi `kernels status`, mỗi lần một dòng, làm việc CPU xen giữa.
- Tạo **đúng một** lịch "LifeMate v7 C — tiếp tục mỗi giờ" (đọc `AGENTS.md`, `HANDOFF-deploy.md`, `outputs/deploy-state.json`, rồi tiếp tục prompt này nếu không có lệnh dừng). Không tạo lịch khác. Người dùng nhắn "dừng" thì dừng lịch và dừng phiên, không huỷ job Kaggle đang chạy.
- Lỗi lặp 3 lần thì ghi blocker, sang task khác, quay lại đúng một lần. Không dừng để hỏi.

### 0.1. Worktree

```
git fetch origin
git worktree add .worktrees/deploy -b codex/lifemate-deploy origin/codex/lifemate-autopilot
```

Nếu đã tồn tại thì dùng tiếp. Thêm `.worktrees/` vào `.git/info/exclude`. Trong worktree, tạo symlink tương đối tới `outputs/`, `models/` và thư mục dữ liệu local của repo chính, thêm chúng vào `.git/info/exclude`. Dùng venv của repo chính bằng đường dẫn tương đối. Chỉ commit lên `codex/lifemate-deploy`. Phiên A sẽ merge nhánh này vào PR #7. Lưu ý: phiên A sẽ commit trước các file Kaggle submission còn dở (`scripts/kaggle_submission_*.py`, `scripts/prepare_kaggle_submission.py`, `tests/test_kaggle_submission.py`, `kaggle/jobs/v6-cuda-eos-s20-01/`); `git fetch` rồi `git merge origin/codex/lifemate-autopilot` để lấy chúng trước khi làm.

Mọi đường dẫn trong file là tương đối với gốc repo. Kaggle CLI chỉ chạy từ `~/.kaggle-venv/bin/kaggle`, chọn tài khoản bằng `KAGGLE_API_TOKEN` từ `access_token` của đúng tài khoản trong `kaggle/accounts.local.json`.

---

## 1. Luật

### 1.1. Luật thi và dữ liệu

1. Input của agent không chứa `label`, `final_state` hay file trong `*_environment/`. Một ToolEnv mỗi mẫu, giữ mọi call đã thực thi. Không chạy nhiều phương án trên một mẫu rồi chọn.
2. Offline lúc inference (Internet chỉ ở bước cài đặt và tải checkpoint ghim).
3. Watchdog cứng **30 s mỗi mẫu**, gồm cả ASR. Không nâng timeout.
4. LLM < 5B, tổng < 6B, đếm tensor thật trên CUDA.
5. Được đưa lên Kaggle (private): input + audio + environment của dev-A và public test, transcript gold dev-A cho chế độ gold. **Không** đưa nhãn, `final_state`, dev-B hay validation.
6. Public: không đọc prediction public để tìm lỗi, không dùng điểm public để chỉnh từng mẫu.

### 1.2. Không làm

- **Không chạy model trên Mac** (khe Mac thuộc phiên A). Build Docker và kiểm `docker run` CPU 2 mẫu thì được, với `nice -n 19`, và không trong lúc phiên A đang chạy job public 634 mẫu (kiểm `outputs/autopilot-state.json`).
- Chỉ dùng Kaggle **acc1, acc3**. Không đụng acc2, acc4, acc5 (của phiên B). Nếu cả acc1 và acc3 hết giờ, ghi lại và chờ quota reset (07/11 07:00 VN), không mượn tài khoản của B.
- Không ghi `BEST.json`, không dùng dev-B, validation.
- Merge `main`, force-push, chi tiền, dataset/notebook public, nộp portal, upload Drive, helper/subagent/AI khác, điều khiển trình duyệt.

### 1.3. Kaggle

- Mỗi tài khoản một job GPU tại một lúc. Preflight bốn bố cục input trước mỗi push; notebook đổi thì smoke ngắn trước.
- Mọi notebook và dataset để **private**, chia sẻ với group Kaggle "Zalo AI Challenge 2026": sau mỗi lần push, ghi một dòng vào "Việc người dùng làm" trong HANDOFF-deploy (tài khoản, tên, link, "mở Share, thêm group Zalo AI Challenge 2026, quyền xem"). Không chờ.
- Kết quả tải về `outputs/kaggle/<job>/results/`, chấm local. Mỗi run một dòng `research/lifemate/experiments-deploy.jsonl` (`"platform":"kaggle","gpu":"...","dtype":"..."`).

---

## 2. Cổng CUDA

Một cấu hình **qua cổng CUDA** khi trên Kaggle (ghi GPU), với đúng cấu hình trong `outputs/BEST.json` (bản FP16 đã gộp nếu có fine-tune), trên đủ **152 dev-A audio**:
- timeout ≤ 2% (≤ 3/152) với watchdog 30 s;
- điểm audio không thấp hơn điểm Mac của cùng cấu hình quá 1,0 điểm;
- không có mẫu nào lỗi thực thi.

Ghi kết quả vào `outputs/handoff/cuda.json` (ghi atomic, giữ mục cũ): cấu hình, GPU, điểm, timeout, P50/P95, bộ nhớ đỉnh, qua/không.

---

## 3. Danh sách task

### C0. Mở lại

Tạo worktree (mục 0.1), merge nhánh A để có file dở. Lưu prompt vào `research/lifemate/codex-v7-C.md`. Đọc HANDOFF v6 mục D, `kaggle/jobs/v6-cuda-eos-s20-01/`. Viết `research/lifemate/HANDOFF-deploy.md` và `outputs/deploy-state.json`. Commit, push.

### C1. Smoke 20 mẫu (acc3)

Job `v6-cuda-eos-s20-01` đã soạn và qua preflight, dùng cùng dataset và source snapshot với EOS2 (0/2 timeout, P95 16,8 s). Push, theo dõi, chấm. Trước đó cache20 cũ có 9/20 timeout và 20/20 mẫu không call; EOS20 phải cho thấy cả hai lỗi đã hết. Không qua thì đọc log, sửa, preflight, chạy lại; mỗi lần sửa một yếu tố.

### C2. Đủ 152 dev-A audio (acc1) cho BEST hiện tại

Qua C1 thì chạy đủ 152 audio cho cấu hình trong `outputs/BEST.json`. Áp cổng mục 2. Nếu trượt vì timeout: thử lần lượt (mỗi lần một yếu tố, ghi đánh đổi điểm) tái dùng KV cache giữa các lượt, giảm `--fewshot-token-budget`, giảm `--max-tokens`; không nâng timeout. Nếu trượt vì điểm thấp hơn Mac quá 1 điểm: soi 5 mẫu dev-A khác nhất để tìm lỗi port (template, EOS, dtype FP16, ASR), sửa.

### C3. Submission public trên Kaggle

Khi một cấu hình qua cổng CUDA và khác bản public gần nhất (đọc `research/lifemate/public-submissions.md` qua `git show origin/codex/lifemate-autopilot:...`): tạo submission public trên Kaggle bằng các script `scripts/prepare_kaggle_submission.py`, `scripts/kaggle_submission_job.py`, `scripts/kaggle_submission_entrypoint.py` (sửa và hoàn thiện test nếu cần).
- Dataset private chứa input + audio + environment của public test, source snapshot đóng băng, model FP16 kèm hash.
- Chia 634 mẫu thành 2 phần (acc1, acc3), mỗi phần xong trong một phiên 12 giờ; smoke 5 mẫu trước.
- Gộp, `make_submission.py`, `validate_submission.py` PASS, `description.txt` tiếng Anh ≤ 800 ký tự và `description.vi.txt` nêu đúng cấu hình và GPU, `summary.json` có `"platform":"kaggle","gpu":"..."`.
- Ghi vào `outputs/handoff/cuda.json` mục `"public_submission"` để phiên A không tạo trùng. Không sửa `public-submissions.md` của A; ghi bảng riêng `research/lifemate/public-submissions-kaggle.md`.
- Nhắn người dùng ≤ 8 dòng: đường dẫn, cấu hình, GPU, số timeout và số mẫu 0 call so với `pub-l5-01` (5 và 149), nhắc chọn "Public test data" và "small models (<6B)".
- Tối đa 2 bản mỗi ngày, cộng cả bản của A.

### C4. Theo BEST mới

Mỗi khi `outputs/BEST.json` đổi (ví dụ thêm ASR hoặc LLM fine-tune): đóng gói bản FP16 tương ứng (từ `outputs/handoff/models.json` của phiên B), chạy lại C2 rồi C3.

### C5. Docker cuối

Khi `outputs/BEST.json` có `"final_candidate": true` (A chốt sau validation), hoặc khi chưa có thì làm sẵn cho BEST đã qua cổng CUDA:
1. Image linux/amd64, base CUDA hợp với A30, đúng backend và phiên bản pip đã qua cổng, checkpoint ghim, chạy offline, đọc input theo `docs/submission-format.md`, ghi `result/submission.jsonl`, watchdog 30 s, tự đếm tensor và in GPU, P50/P95, timeout.
2. Kiểm trên Kaggle (acc1 hoặc acc3) bằng cùng entrypoint, cùng version pip, đủ 152 dev-A audio; kiểm trên Mac `docker run` CPU 2 mẫu (chỉ cấu trúc).
3. `docker save` nén vào `outputs/release/<tên>/`, kèm SHA256 và `README.md` tiếng Việt ≤ 10 bước. Người dùng tự upload Drive và nộp; BTC nhận tối đa 2 lần nộp solution, chấm bản cuối.
4. Cập nhật `docs/submission-checklist.md` ở nhánh của bạn: bản khuyến nghị, hash, việc người dùng làm.

### C6. Hết việc

Khi C1–C5 xong và không có BEST mới trong 2 giờ: viết `research/lifemate/deploy-report-v7.md` ngắn (bảng run CUDA, cổng, submission, Docker, giờ GPU), nhắn tóm tắt ≤ 10 dòng, giữ lịch mỗi giờ để bắt BEST mới (C4).

---

## 4. HANDOFF

Sau mỗi task hoặc job: ghi đè `research/lifemate/HANDOFF-deploy.md` (≤ 50 dòng, tiếng Việt có dấu cách bình thường, câu đầy đủ), cập nhật `outputs/deploy-state.json`, commit, push. Mẫu:

```
# HANDOFF v7 Phiên C (Deploy) — <thời gian VN>, commit <sha>
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
## Submission public trên Kaggle
## Docker
## Đã xong / Kế tiếp
## Giờ GPU (acc1, acc3)
## Việc người dùng làm
```

Sau khi context bị nén: `cd .worktrees/deploy`, đọc `AGENTS.md`, `HANDOFF-deploy.md`, `outputs/deploy-state.json`, `outputs/BEST.json`, kiểm job Kaggle, rồi làm tiếp.

## 5. Commit

Trước mỗi commit có code: `python -m unittest discover -s tests` (đặt `LIFEMATE_DATA_ROOT`), `ruff check .`, `ruff format --check .`. Đỏ thì không commit code. Gặp `index.lock` thì chờ vài giây rồi thử lại. Không ghi đường dẫn tuyệt đối. Không commit weights, dữ liệu, prediction, Docker tarball, credential.
