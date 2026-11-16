# LifeMate — Prompt v5, Phiên 1 (Kaggle/CUDA): từ cấu hình tốt nhất tới bundle chạy được

> Soạn ngày 03/11/2026 từ repo, nhánh `codex/lifemate-autopilot`, commit `517c8a9`: `HANDOFF.md`, `autopilot-report.md`, `kaggle/ACCOUNTS.md`, `kaggle/jobs/*`, `docs/submission-checklist.md`, `docs/deployment.md`, `public-submissions.md`. Người soạn không chạy model. Mọi chi tiết phải kiểm lại trong repo.
>
> Có một phiên Codex khác (Phiên 2, prompt `codex-mega-prompt-v5-phien2-mac.md`) giữ Mac để cải thiện điểm audio. Bạn là **Phiên 1**.

---

## 0. Cách làm việc

Bạn là Codex, làm **một mình, trực tiếp, liên tục**. Đây là toàn bộ chỉ thị cho phiên này. Không orchestrator, không worker, không subagent, không gọi AI khác, không checkpoint hay lịch định kỳ, không chờ người duyệt.

**Prompt này là yêu cầu tiếp tục mới của người dùng.**

Với mỗi task ở mục 3, làm trọn vòng:

```
đọc đúng phần cần → code + test → test + Ruff
→ soạn job Kaggle → upload + chạy (nếu có credential) → theo dõi → tải kết quả
→ chấm local + so cặp → tự quyết theo mục 2 → journal + HANDOFF → commit + push
→ trong lúc job Kaggle chạy: làm task CPU khác hoặc job Kaggle khác
```

Không dừng để hỏi. Việc bị cấm (mục 1.2) thì bỏ qua, ghi một dòng, đi tiếp. Lỗi lặp 3 lần thì ghi blocker, sang task khác, quay lại đúng một lần.

**Không có hạn ngày.** Chạy liên tục cho tới khi hết việc có bằng chứng ủng hộ hoặc người dùng nhắn "dừng".

**Mục tiêu cuối:** một Docker image và một job Kaggle tương đương, chạy offline trên GPU CUDA từ audio đầu vào ra `result/submission.jsonl` đúng định dạng BTC, watchdog 30 s mỗi mẫu, tổng tham số < 6B, với cấu hình tốt nhất **đã đo trên CUDA**. Có bundle đầu tiên thì không dừng: mỗi khi Phiên 2 đổi cấu hình tốt nhất hoặc có adapter mới, đánh giá trên CUDA và build bản mới.

### 0.1. Đường dẫn và worktree

Mọi đường dẫn là **tương đối với gốc repo**. Không ghi đường dẫn tuyệt đối vào code, docs, test, notebook hay commit.

Bạn làm trong **worktree riêng** để không đụng working tree của Phiên 2:

```
git fetch origin
git worktree add .worktrees/cuda -b codex/lifemate-cuda origin/codex/lifemate-autopilot
```

- Thêm `.worktrees/` vào `.git/info/exclude` (không commit).
- Trong `.worktrees/cuda`, tạo symlink tương đối tới `outputs/`, `models/` và thư mục dữ liệu local của repo chính (ví dụ `ln -s ../../outputs outputs`), và đảm bảo git không thấy các symlink này (thêm vào `.git/info/exclude`). Dùng venv của repo chính bằng đường dẫn tương đối.
- Nếu worktree đã tồn tại (phiên trước), chỉ kiểm và dùng tiếp.
- Mọi lệnh, commit, push của bạn chạy trong `.worktrees/cuda`, nhánh `codex/lifemate-cuda`. Không commit lên `codex/lifemate-autopilot`.

### 0.2. Phối hợp với Phiên 2

| Thứ | Chủ sở hữu | Bạn được làm gì |
|---|---|---|
| Khe chạy model trên Mac | Phiên 2 | **Không bao giờ** chạy inference hay train trên Mac. CPU nhẹ (đóng gói, test, chấm) thì được. Build Docker thì chạy với `nice` |
| `research/lifemate/experiments.jsonl`, `HANDOFF.md`, `outputs/autopilot-state.json`, `BEST.json` | Phiên 2 | Chỉ đọc |
| `research/lifemate/experiments-cuda.jsonl`, `HANDOFF-cuda.md`, `outputs/cuda-state.json`, `kaggle/` | Bạn | Ghi |
| Ngân sách dev-B | Phiên 2 | Không dùng |
| Ngân sách validation (0/2) | **Bạn** | Theo task K7 |

- Đọc best hiện tại: `git fetch origin` rồi `git show origin/codex/lifemate-autopilot:research/lifemate/BEST.json`. Khi best đổi, `git merge origin/codex/lifemate-autopilot` vào nhánh của bạn (merge, không rebase), chạy test, rồi đóng gói cấu hình mới.
- Mở draft PR riêng từ `codex/lifemate-cuda` vào `main`. Không merge.

### 0.3. Ít giấy tờ

Mỗi lượt chạy Kaggle: đúng một dòng journal CUDA và tối đa một summary JSON, ghi `"platform":"kaggle","account":"accN","gpu":"...","dtype":"..."`. Không file plan, receipt, reservation riêng.

---

## 1. Luật

### 1.1. Luật thi và dữ liệu (không đổi)

1. Input của agent không chứa `label`, `final_state` hay file trong `*_environment/`. Runtime ToolEnv được đọc environment như hiện tại.
2. Dữ liệu train chỉ từ partition `train` gốc. Không sửa `outputs/splits.json`.
3. Một ToolEnv mỗi mẫu, giữ mọi call đã thực thi. Không chạy nhiều phương án trên một mẫu rồi chọn. Không API ngoài lúc inference (Internet chỉ dùng ở bước cài đặt và tải checkpoint).
4. LLM < 5B, tổng mọi model lúc inference (gồm adapter) < 6B, kiểm bằng khai báo **và** đếm tensor thật trên CUDA.
5. Chỉ dùng model trong `configs/models.json`, checkpoint HF gốc đúng `base_model` + `base_revision`, kiểm hash sau khi tải.
6. Không hard-code tên app, tool, ID, argument hay nội dung dev. `tests/test_no_dev_leak.py` luôn xanh.
7. Public test: không dùng prediction hay điểm public để chỉnh từng mẫu hay tạo dữ liệu.

### 1.2. Việc không làm (bỏ qua, ghi lại, đi tiếp)

- Merge vào `main`, force-push, viết lại lịch sử git.
- Chi tiền (không bật gói trả phí nào trên Kaggle), thêm model hay dataset ngoài danh sách, nộp bài trên portal, upload lên Drive hay đổi quyền chia sẻ.
- Đặt dataset, notebook hay output Kaggle ở chế độ public.
- Đưa lên Kaggle: nhãn, `final_state`, gold transcript của dev/validation. Được đưa: dữ liệu train đã lọc, input + audio + environment của dev-A, public test và validation (input + audio + environment, không nhãn) như các gói hiện có.
- Commit `kaggle.json`, token, tên tài khoản hay email. Chỉ dùng nhãn `acc1`…`acc5`.
- Chạy model trên Mac, dùng helper, subagent, AI khác, `.codex-orchestrator*`.

### 1.3. Kỷ luật thí nghiệm (giữ)

- Mỗi thí nghiệm đổi **một** yếu tố, cùng tập ID với control, cùng GPU và dtype khi so cặp. Không ghi đè output cũ.
- Báo cáo tách **đã đo / suy luận / chưa biết**. Smoke, parity, kiểm metadata không phải bằng chứng chất lượng.

---

## 2. Luật chọn trên CUDA

1. **Điểm CUDA dev-A audio là thước đo chính** cho lựa chọn cuối (bài chấm toàn audio, chạy CUDA bf16). Giữ thay đổi khi trên 152 dev-A audio cùng ID, cùng GPU: (delta > 0 và cận dưới CI95 > 0) hoặc delta ≥ +2,0; `empty` không giảm quá 2 mẫu; timeout không tăng quá 3 so với cấu hình đang so.
2. **Latency:** mục tiêu trên GPU Kaggle P95 ≤ 25 s, timeout ≤ 2%, watchdog cứng 30 s. Kaggle T4 chậm hơn A30 của BTC; nếu đạt trên T4 thì ghi "đạt trên T4". Nếu trượt trên T4, ghi số đo, không suy ra A30 sẽ đạt hay không; chọn backend hoặc cấu hình nhanh hơn trong những cái đã đo và ghi đánh đổi điểm.
3. Ghi riêng cột "Mac MLX" và "CUDA" cho mọi cấu hình; không trộn.

---

## 3. Kaggle: 5 tài khoản

### 3.1. Credential

- Nhóm có **5 tài khoản** (`acc1`…`acc5`). Người dùng tạo `kaggle/accounts.local.json` dạng `{"acc1": "~/.kaggle-acc1", ..., "acc5": "~/.kaggle-acc5"}`. Giá trị là thư mục ngoài repo, có thể bắt đầu bằng `~` (tự mở rộng). Thêm `kaggle/accounts.local.json` vào `.gitignore` nếu chưa có (commit dòng ignore, không commit file).
- Mỗi thư mục chứa file `access_token`: token API Kaggle dạng mới (bắt đầu bằng `KGAT_`). **Kaggle CLI chỉ chạy từ venv riêng `~/.kaggle-venv`** (Python 3.12, người dùng đã tạo): gọi `~/.kaggle-venv/bin/kaggle`. Không dùng `python3` hệ thống (Python 3.9 của Xcode, bản kaggle cũ không đọc được token KGAT) và không cài kaggle vào venv của repo. Nếu `~/.kaggle-venv` thiếu hoặc kaggle trong đó quá cũ, tự cập nhật bằng `~/.kaggle-venv/bin/pip install -U kaggle six` (CLI cần thêm `six`) và ghi version. Chọn tài khoản cho mỗi lệnh bằng cách đặt biến `KAGGLE_API_TOKEN` đọc từ file của đúng tài khoản đó (không dùng `~/.kaggle` mặc định). Nếu bản CLI dùng cơ chế khác cho token mới, làm theo tài liệu và ghi cách đã dùng vào `kaggle/ACCOUNTS.md` (không ghi giá trị). Thư mục nào có `kaggle.json` kiểu cũ thì dùng `KAGGLE_CONFIG_DIR`.
- Các tài khoản đang là cộng tác viên của chung một notebook Kaggle. Không dựa vào notebook chung đó để chạy job: giờ GPU tính cho tài khoản bấm chạy, nên mỗi job được push thành kernel **private riêng của tài khoản được giao**, slug có tên job. Không sửa, không push đè notebook chung.
- Dataset: upload mỗi dataset một lần từ một tài khoản. Nếu kernel của tài khoản khác không đọc được dataset private đó, ghi vào "Việc người dùng làm" yêu cầu thêm các tài khoản còn lại làm cộng tác viên (quyền xem) của dataset trên giao diện Kaggle; trong lúc chờ, upload bản riêng cho tài khoản cần chạy ngay nếu dung lượng cho phép.
- Mỗi lệnh chỉ đặt biến cho đúng một tài khoản. Không in, không copy, không ghi log nội dung key. Nếu quyền file rộng hơn `600`, ghi cảnh báo trong HANDOFF-cuda, không tự đổi file ngoài repo.
- Ghi version Kaggle CLI. Kiểm mỗi tài khoản bằng một lệnh chỉ đọc, ví dụ `KAGGLE_API_TOKEN="$(cat <thư mục accN>/access_token)" ~/.kaggle-venv/bin/kaggle kernels list --mine --page-size 1`. Ghi vào `outputs/cuda-state.json` tài khoản nào dùng được.
- Tài khoản chưa có credential: soạn đủ job, ghi vào HANDOFF-cuda mục "Việc người dùng làm", rồi làm việc khác, không chờ.

### 3.2. Vận hành

- Mỗi job là thư mục `kaggle/jobs/<job-id>/`: notebook, `kernel-metadata.json` (private, GPU, Internet bật cho bước cài đặt), `dataset-metadata.json`, `upload-files.txt`, `README.md` ≤ 10 bước tiếng Việt. Dữ liệu lớn để trong `outputs/kaggle/<job-id>/` (gitignore). Điền owner vào bản metadata tạm ngoài git lúc push.
- Kiểm tài liệu và `--help` của CLI hiện hành để: tạo hay version dataset, push kernel, chọn GPU (T4 hay P100) nếu CLI hỗ trợ, xem trạng thái, tải output. Không đoán tên trường.
- Kiểm hạn mức hiện hành (giờ GPU mỗi tuần mỗi tài khoản, thời lượng tối đa một phiên, số phiên GPU đồng thời) và ghi vào `kaggle/ACCOUNTS.md`. Theo dõi giờ GPU đã dùng mỗi tài khoản trong `outputs/cuda-state.json`.
- Checkpoint model tải trong notebook từ Hugging Face đúng revision rồi kiểm hash (không upload trọng số từ Mac), trừ adapter và checkpoint ASR fine-tune do chính bạn tạo.
- Notebook in ngay đầu: loại GPU, số GPU, bf16 có hỗ trợ không, version CUDA/Torch/Transformers. Không có bf16 (T4, P100) thì dùng fp16, kiểm NaN/overflow trên 5 mẫu trước khi chạy cả bộ; lỗi thì thử fp32 cho phần lỗi và ghi lại.
- Theo dõi job bằng lệnh trạng thái, cách nhau tối thiểu 10 phút, chỉ in một dòng. Trong lúc chờ làm việc khác.
- Kết quả tải về `outputs/kaggle/<job-id>/results/`. Chấm local bằng scorer của repo, ghi journal CUDA.
- Phiên Kaggle bị ngắt: resume từ checkpoint đã lưu, được chuyển sang tài khoản khác nếu GPU, dtype và version giống nhau; ghi rõ.

### 3.3. Phân công ban đầu (sửa theo nhu cầu, ghi trong `ACCOUNTS.md`)

| Tài khoản | Việc |
|---|---|
| acc1 | K1 backend nhanh + parity, rồi K2 dev-A gold |
| acc2 | K3 LoRA LLM, LR 1e-4 |
| acc3 | K3 LoRA LLM, LR 5e-5 |
| acc4 | K2 dev-A audio, rồi K4 đánh giá adapter |
| acc5 | K5 fine-tune ASR, rồi K6 public submission CUDA và K8 chạy thử bundle cuối |

Không có tài khoản dự phòng riêng. Khi một tài khoản hết giờ GPU trong tuần, chuyển job của nó sang tài khoản còn nhiều giờ nhất (cùng GPU, dtype, version nếu là job train cần resume), ghi lại trong `ACCOUNTS.md`. Ưu tiên khi thiếu giờ: K2 > K3 (một LR) > K4 > K5 > K8 > K6 > K3 (LR thứ hai).

---

## 4. Danh sách task

### K0. Thiết lập (không tốn GPU)

1. Tạo hoặc kiểm worktree (mục 0.1). Đọc `HANDOFF.md`, `BEST.json` (nếu Phiên 2 chưa ghi, dùng C1+L3+E5 trong HANDOFF), `kaggle/ACCOUNTS.md`, `docs/deployment.md`, `docs/submission-checklist.md`, `docs/submission-format.md`.
2. Lưu prompt này vào `research/lifemate/codex-mega-prompt-v5-phien1.md`. Thêm vào `AGENTS.md` một mục ngắn "Phiên 1 (CUDA)" chỉ ở nhánh của bạn.
3. Kaggle CLI và credential theo mục 3.1.
4. Kiểm lại các job đã soạn (`kaggle/jobs/*`): job nào khớp best hiện tại, job nào lỗi thời (C1+L3 cũ). Đánh dấu lỗi thời trong `ACCOUNTS.md`, không xóa.
5. Viết `HANDOFF-cuda.md` (mẫu mục 5), test + Ruff, commit, push, mở draft PR vào `main`.

### K1. Backend CUDA nhanh + parity (acc1)

Image hiện dùng đường Torch chậm cho Qwen3.5 (thiếu kernel FLA và causal-conv1d). Profile v4 cho thấy thời gian chủ yếu là **prefill** (prompt P50 khoảng 4.300 token, nhiều lượt mỗi mẫu).
1. Đo trên 20 mẫu dev-A gold cùng ID, cùng cấu hình best, mỗi backend một lượt:
   - B0: Transformers + Torch hiện tại;
   - B1: B0 + kernel nhanh cho lớp linear-attention (flash-linear-attention, causal-conv1d, version ghim);
   - B2: vLLM (version ghim, chỉ khi bản đó hỗ trợ Qwen3.5 và Qwen3-ASR hoặc ASR chạy riêng bằng Transformers), bật prefix caching;
   - B3: tái dùng KV cache giữa các lượt trong cùng một mẫu cho backend nhanh nhất (nếu backend chưa tự làm). Cache không được mang thông tin giữa các mẫu, trừ phần prefix hệ thống giống hệt nhau.
2. Mỗi backend ghi: GPU, dtype, P50/P95 mỗi mẫu, thời gian prefill/decode, bộ nhớ đỉnh, lỗi.
3. Parity với Mac MLX trên 20 mẫu đó: tỷ lệ mẫu có chuỗi tool call giống hệt, tỷ lệ state hash giống. Không kỳ vọng giống hoàn toàn (4-bit so với bf16/fp16); ghi số.
4. Chọn backend: không crash, parity hợp lý, rồi nhanh nhất. Ghi `research/lifemate/cuda-backend-v5.json`. Code backend mới vào `src/lifemate/` với test CPU (dùng mock khi cần), cờ CLI chọn backend.

### K2. Số thật trên CUDA (acc1 gold, acc4 audio)

Với backend đã chọn, chạy best hiện tại trên đủ 152 dev-A **gold** và 152 dev-A **audio** (ASR Qwen3-ASR-0.6B bf16/fp16 theo GPU, live, tính trong 30 s). Chấm local, so với số Mac cùng cấu hình. Đây là mốc "CUDA truth" cho mọi so sánh sau. Ghi P50/P95, timeout, mẫu 0 call.

Nếu điểm CUDA khác Mac nhiều (|delta| ≥ 3 điểm), soi 5 mẫu khác nhau nhất (chỉ dev-A) để tìm nguyên nhân (template, dtype, giải mã, ASR), ghi lại; sửa nếu là lỗi port.

### K3. LoRA cho LLM (acc2, acc3)

Job đã soạn: `kaggle/jobs/t6k-lora-e5-main` (LR 1e-4) và `t6k-lora-e5-lr5e5` (LR 5e-5), bundle `outputs/e5-training-bundle-v4-01` (2.450 train + 91 heldout, cap 8.072), Transformers 5.13.0, PEFT 0.18.1, rank 16, alpha 32, dropout 0,05, 124 module trên 16 layer cuối.
1. Nếu BEST.json có `training_render_needed=true` và đường dẫn bundle mới, dùng bundle đó.
2. Kiểm bộ nhớ trên GPU được cấp: 4B fp16/bf16 + LoRA + chuỗi 8.072 token cần gradient checkpointing; nếu vẫn hết bộ nhớ, thử chia layer qua 2 GPU (T4×2), rồi mới tới QLoRA 4-bit. Adapter từ QLoRA phải được đánh giá trên base bf16/fp16 như lúc nộp (K4), ghi rõ.
3. Smoke 50 update: giây/update, bộ nhớ đỉnh, loss giảm không. Tính thời gian 1 epoch và số phiên Kaggle cần. Lưu checkpoint thường xuyên để resume qua phiên và qua tài khoản.
4. Train 1 epoch, eval heldout mỗi 100 update, dừng sớm khi eval loss không giảm 3 lần liên tiếp.

### K4. Đánh giá adapter (acc4)

Cùng backend, controller, flags, ASR với K2, chỉ thêm adapter. 152 dev-A gold rồi audio. Luật mục 2.1, so với K2. Kiểm thêm: `ask_plus_action` và `dev-A-rare` không giảm; tổng tham số có adapter < 5B/6B bằng đếm tensor thật. Không qua thì chỉnh tối đa 3 lần (LR, số layer, tỷ lệ ví dụ ASR), dùng các tài khoản song song. Vẫn không qua thì bản nộp không có adapter.

### K5. Fine-tune ASR (acc5)

ASR làm mất phần lớn slot tên (E8: 15/26). Dữ liệu: audio train có transcript gold (T009: 3.516 audio từ 1.080 nguồn).
1. Tìm cách fine-tune Qwen3-ASR-0.6B được hỗ trợ (script chính thức trong repo hay package của Qwen3-ASR nếu có, ghim version); không có thì viết trainer Transformers đơn giản: loss chỉ trên token transcript.
2. Tách 10% train theo nguồn (không theo clip) làm heldout. Chỉ số: CER, WER, recall slot tên/số trên heldout train, rồi trên dev-A (cùng `scripts/asr_eval.py` của Phiên 2 nếu đã có; chưa có thì viết bản tương đương).
3. Ưu tiên LoRA (nhỏ, dễ kiểm tổng tham số); full fine-tune chỉ khi LoRA không cải thiện. Giữ khi CER dev-A giảm và recall slot tên tăng, rồi chạy agent dev-A audio trên CUDA (luật mục 2.1, so với K2 hoặc K4).
4. Nếu Phiên 2 đã giữ ngữ cảnh ASR (A2) hay chuẩn hóa (A4), áp đúng như BEST.json.

### K6. Public submission từ pipeline CUDA (acc5, hoặc tài khoản còn giờ)

Khi có một cấu hình CUDA đã qua K2 (và K4/K5 nếu có) mà khác bản đã nộp:
1. Chạy đủ public test trên Kaggle bằng đúng entrypoint deployment (offline sau cài đặt, watchdog 30 s).
2. `scripts/make_submission.py` + `scripts/validate_submission.py` phải PASS. Viết `description.txt` tiếng Anh ≤ 800 ký tự và `description.vi.txt`, chỉ nêu điều đã đo.
3. Cập nhật `research/lifemate/public-submissions.md` ở nhánh của bạn (bảng, hash, ô điểm trống). Nhắn người dùng trong chat ≤ 10 dòng: đường dẫn tương đối, chọn "Public test data" và "small models (<6B)".
4. Tối đa 2 bản mới mỗi ngày, để dành lượt cho người dùng. Không tạo biến thể chỉ để thử leaderboard.

### K7. Validation (tối đa 2 lần, chỉ phiên này)

Khi có ít nhất một ứng viên có số CUDA dev-A audio:
1. Chọn tối đa 2 ứng viên (ví dụ tốt nhất có adapter và tốt nhất không adapter). Mỗi ứng viên chạy **một lần** validation audio trên CUDA. Ghi journal CUDA và `outputs/cuda-state.json` (`validation_uses`) **trước** khi chạy. Không chỉnh gì sau khi xem kết quả.
2. Chọn ứng viên cuối theo validation.

### K8. Bundle cuối (mục tiêu chính)

1. Docker image linux/amd64, base CUDA phù hợp A30, backend đã chọn ở K1, checkpoint ghim, adapter nếu có, chạy **offline**: đọc input theo `docs/submission-format.md` và mount của BTC, ghi `result/submission.jsonl`.
2. Watchdog cứng 30 s mỗi mẫu, giữ call đã thực thi khi hết giờ, không treo cả lượt.
3. Tự kiểm khi chạy: đếm tensor thật (< 5B LLM, < 6B tổng), in GPU, P50/P95, số timeout.
4. Kiểm trên Kaggle (acc5): notebook dùng cùng entrypoint, cùng version pip, chạy dev-A audio đủ 152 mẫu, đối chiếu điểm với K2/K4. Kiểm trên Mac: `docker run` CPU 2 mẫu chỉ để kiểm cấu trúc input/output.
5. `docker save` nén vào `outputs/release/<tên>/`, kèm SHA256, `README.md` tiếng Việt ≤ 10 bước (upload Drive, chia sẻ link, nộp checksum). Người dùng tự upload. Ghi rõ BTC chỉ nhận tối đa 2 lần nộp solution và chấm bản cuối.
6. Mỗi khi best đổi: bundle mới, không ghi đè bản cũ, ghi bản khuyến nghị trong `docs/submission-checklist.md`.

### K9. Báo cáo và vòng lặp

Ghi `research/lifemate/cuda-report.md` (tiếng Việt, câu đầy đủ): bảng mọi run Kaggle (gồm kết quả âm), backend, Mac so với CUDA, adapter, ASR fine-tune, latency, tham số, giờ GPU đã dùng mỗi tài khoản, validation, bundle khuyến nghị, việc người dùng cần làm theo thứ tự, rủi ro. Cập nhật mô tả draft PR. Gửi tóm tắt ≤ 15 dòng trong chat.

Sau đó lặp: `git fetch` kiểm BEST.json; best đổi thì K2 → K4 (nếu có adapter) → K6 → K8. Còn giờ GPU thì thử biến thể K3/K5 tiếp theo.

---

## 5. HANDOFF và context

- Sau mỗi task hoặc mỗi job Kaggle xong: ghi đè `research/lifemate/HANDOFF-cuda.md`, cập nhật `outputs/cuda-state.json`, commit, push.
- HANDOFF-cuda ≤ 60 dòng, **tiếng Việt có dấu cách bình thường, câu đầy đủ**, không viết dính chữ. Mẫu:

```
# HANDOFF Phiên 1 (CUDA) — <thời gian VN>, commit <sha>
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
## Best đang đóng gói (theo BEST.json, commit)
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
## Task đã xong (mỗi task một dòng, kèm số chính)
## Task kế tiếp
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
## Validation (y/2)
## Đã bỏ qua vì bị cấm
## Việc người dùng làm
```

- Sau khi context bị nén: `cd` vào `.worktrees/cuda`, đọc `AGENTS.md`, `HANDOFF-cuda.md`, `outputs/cuda-state.json`, BEST.json, kiểm job Kaggle đang chạy, rồi mới làm.
- Tiết kiệm context: script in ≤ 40 dòng, chi tiết ghi file. Log chỉ `tail -n 5`. Không in transcript, trace hay argument nguyên văn, trừ khi soi đúng một mẫu train hoặc dev-A.

## 6. Commit

- Trước mỗi commit có code: `python -m unittest discover -s tests` (đã đặt `LIFEMATE_DATA_ROOT`), `ruff check .`, `ruff format --check .`. Đỏ thì không commit code, chỉ commit HANDOFF-cuda ghi lỗi.
- Không commit dữ liệu, audio, weights, adapter, transcript, trace, prediction, Docker tarball, credential.
- Chỉ commit lên `codex/lifemate-cuda`. Commit message ngắn, nói việc đã làm và kết quả.
