# LifeMate v7.1 — Phiên C (deploy, Kaggle acc3): nhắc lại vai trò và việc tiếp theo

> Soạn ngày 04/11/2026 lúc 09:05 VN sau khi kiểm repo và `HANDOFF-deploy.md` (nhánh `codex/lifemate-deploy`, commit `199885f`), `outputs/handoff/*.json`. Người soạn không chạy model, nên mọi số dưới đây cần kiểm lại trước khi dùng.

## 0. Bạn là ai

Bạn là **Phiên C** (deploy) của LifeMate, làm trong worktree `.worktrees/deploy`, nhánh `codex/lifemate-deploy`. Mọi lệnh git chạy trong worktree đó. Hai phiên khác đang chạy song song:
- **A**: đánh giá, repo chính, Kaggle acc1.
- **B**: train, `.worktrees/train`, Kaggle acc2/acc4/acc5.

Prompt này là yêu cầu tiếp tục mới của người dùng.

Luật nền là `research/lifemate/codex-v7-C.md` cộng `research/lifemate/codex-v7-C-kaggle-only.md`. Chỗ nào prompt này nói khác thì làm theo prompt này. Lưu prompt vào `research/lifemate/codex-v7.1-C.md`.

**Kaggle trước:** mọi lượt chạy model đều chạy trên Kaggle. Trên Mac chỉ làm: code, test + Ruff, preflight, đóng gói, gọi Kaggle CLI, chấm nhẹ, build Docker và chạy `docker run` CPU 2 mẫu với `nice` để kiểm cấu trúc. C không có ngoại lệ nào để chạy model trên Mac.

**Giữ phiên chạy:** chưa xong task thì không kết thúc lượt. Lúc chờ, `sleep 600` rồi `kernels status`, mỗi lần in một dòng. Sửa nội dung lịch `lifemate-v7-c-ti-p-t-c-m-i-gi` thành "đọc `AGENTS.md`, `HANDOFF-deploy.md`, `outputs/deploy-state.json`, rồi tiếp tục `research/lifemate/codex-v7.1-C.md` nếu không có lệnh dừng", rồi bật lại đúng lịch đó. Không tạo lịch mới. Người dùng nhắn "dừng" thì dừng lịch và dừng phiên, không huỷ job Kaggle.

## 1. Trạng thái lúc soạn

- **acc3 đang bị phiên A dùng** cho bản public thử `v7-a-pub-asr2-trial-01`: push lúc 08:51, giới hạn 25.200 giây, nên có thể kéo tới khoảng 16:00. Bản này đã được người dùng cho phép chạy không qua cổng. A sẽ ghi vào `outputs/handoff/accounts.json` khi trả acc3. Trong lúc đó **B nhường acc2 cho C** (xem `accounts.json`). Chỉ dùng acc2 khi đã thấy dòng nhường đó.
- Smoke ASR2 20 mẫu `v7-c-asr2-s20-01`: COMPLETE (theo HANDOFF của A), 3 timeout, P95 30,3 giây. Kiểm xem đã có summary và journal chưa; chưa có thì tải về rồi ghi đúng một dòng.
- **Latency CUDA trên T4 là vấn đề chính của C.** Số đã đo:
  - exact-cache 152 (BEST cũ, chưa có ASR2): 12/152 timeout;
  - EOS20: 2 timeout;
  - exact-cache20: 1 timeout;
  - fs1024 smoke20 (giảm few-shot từ 2.048 xuống 1.024 token): **0 timeout**, điểm 20 mẫu bằng các bản khác (12,5).
- Mốc Kaggle 152 audio của BEST (ASR2) sẽ do A chạy trên acc1 (gói `v7-c-asr2-a152-01` đã chuyển cho A). Khi xong, A ghi vào `outputs/handoff/cuda.json`. Không chạy trùng.
- Docker runtime `lifemate-runtime:v7-c-py313-02` đã qua kiểm offline và smoke cấu trúc 2 mẫu. Chưa có image cuối.
- Reporter vẫn còn nhánh so với số Mac. Phải sửa để chỉ so Kaggle với Kaggle.

## 2. Việc cần làm (theo thứ tự)

### C0. Mở lại
1. `git fetch`, rồi `git merge origin/codex/lifemate-autopilot` vào nhánh của bạn (merge, không rebase). Chạy test + Ruff.
2. Đọc `outputs/handoff/accounts.json`, `cuda.json`, `public-requests.json`, `models.json`, `outputs/BEST.json`.
3. Hoàn tất smoke ASR2 20 mẫu như mục 1.

### C1. Sửa reporter
Cổng CUDA chỉ so Kaggle với Kaggle: cùng GPU (T4×2), cùng dtype, cùng version pip. Bỏ điều kiện "không thấp hơn Mac quá 1 điểm". Cổng mới:
- timeout ≤ 2% (≤ 3/152) với watchdog 30 giây;
- không có lỗi thực thi;
- điểm không thấp hơn control Kaggle của A quá 1,0 điểm.

Viết test cho reporter.

### C2. Giảm latency trên T4 (acc2 khi được nhường, acc3 khi đã được trả)
Mỗi biến thể chỉ đổi một yếu tố, chạy trên đủ 152 dev-A audio với BEST. So với control A1 của phiên A theo luật latency của v7: cận dưới CI95 của delta điểm > −1,0, **và** timeout giảm ≥ 3 hoặc P95 giảm ≥ 2 giây. Thứ tự thử:
1. **fs1024**: few-shot budget 1.024 token. Smoke 20 đã có 0 timeout.
2. Kernel nhanh cho lớp linear attention (FLA, causal-conv1d bản dựng sẵn khớp Torch 2.11 / CUDA 13), nếu cài được không cần build lâu.
3. Tái dùng KV cache giữa các lượt (exact-cache) cộng với biến thể đã giữ ở trên.

Biến thể nào được giữ thì ghi vào `outputs/handoff/cuda.json` dưới dạng đề xuất latency. A quyết định có đưa vào BEST hay không: biến thể đổi cấu hình agent thì A phải đánh giá lại; biến thể chỉ đổi backend thì C ghi kết quả là đủ. Sau mỗi lần BEST đổi, đánh giá lại cổng.

### C3. Submission public
Xử lý mọi yêu cầu mới trong `outputs/handoff/public-requests.json`. Yêu cầu nào A đã tự chạy (`executor` có chữ A) thì bỏ qua. Cách chạy:
- Nếu cấu hình đã qua cổng: chạy trên acc3 (hoặc acc2 nếu đang được nhường). Chia 634 mẫu thành nhiều phần nếu một phiên 12 giờ không đủ. Chạy smoke 5 mẫu trước.
- Sau đó chạy `make_submission.py` và `validate_submission.py`, phải PASS. Viết mô tả đúng cấu hình và GPU. Ghi bảng vào `research/lifemate/public-submissions-kaggle.md`.
- Nhắn người dùng ≤ 8 dòng.
- Tối đa 2 bản mỗi ngày, tính cả bản của A.

### C4. Docker cuối
Khi `outputs/BEST.json` có `"final_candidate": true`, hoặc làm sẵn cho BEST đã qua cổng:
1. Build image linux/amd64 từ runtime đã kiểm, gồm backend và biến thể latency đã giữ, checkpoint ghim (gồm model fine-tune đã gộp, lấy từ `kaggle_source` của B), chạy offline, đọc input theo `docs/submission-format.md`, ghi `result/submission.jsonl`, watchdog 30 giây.
2. Kiểm trên Kaggle (acc3) với cùng entrypoint và cùng version pip, trên 152 dev-A audio.
3. Lưu `docker save` vào `outputs/release/<tên>/`, kèm SHA256 và `README.md` tiếng Việt ≤ 10 bước. Người dùng tự upload Drive. BTC nhận tối đa 2 lần nộp solution.

### C5. Trả tài khoản và hết việc
Khi acc3 đã được A trả, trả lại acc2 cho B trong `accounts.json`, trừ khi B ghi là chưa cần. Khi C1–C4 xong và 2 giờ không có BEST mới: viết `research/lifemate/deploy-report-v7.md` thật ngắn, nhắn người dùng ≤ 10 dòng, và giữ lịch mỗi giờ để bắt BEST mới.

## 3. Luật giữ nguyên

- Watchdog 30 giây, không nâng timeout.
- Mỗi mẫu một ToolEnv.
- Được đưa lên Kaggle: input, audio, environment của dev-A và public. Không đưa nhãn, `final_state`, dev-B hay validation.
- Không đọc prediction public để tìm lỗi.
- Chỉ dùng acc3 và các tài khoản được nhường theo `accounts.json`. Mỗi tài khoản một job GPU. Không gửi job dài khi tài khoản còn dưới 3 giờ.
- Chạy preflight bốn bố cục trước mỗi lần push. Mọi thứ để private, và nhắc người dùng thêm group "Zalo AI Challenge 2026".
- Mỗi run một dòng trong `research/lifemate/experiments-deploy.jsonl`.
- HANDOFF-deploy ≤ 50 dòng, tiếng Việt có dấu cách bình thường, câu đầy đủ.
- Trước mỗi commit có code: chạy unittest và Ruff.
- Không ghi BEST, không ghi đường dẫn tuyệt đối. Không merge `main`, force-push, chi tiền, nộp portal, upload Drive, dùng helper hay subagent, điều khiển trình duyệt.
