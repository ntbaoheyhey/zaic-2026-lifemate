# LifeMate v7 — Phiên B (Train): hoàn tất fine-tune LLM, giao model cho phiên A, rồi train vòng tiếp

> Soạn ngày 04/11/2026 02:20 VN từ commit `198f4af`. Người soạn không chạy model; kiểm mọi số trong repo trước khi dựa vào.
>
> Có 3 phiên Codex chạy song song: A (Mac, giữ khe model trên Mac), **B (bạn, Train)**, C (Deploy, Kaggle acc1/acc3).

---

## 0. Cách làm việc

Bạn là Codex, làm **một mình, trực tiếp, liên tục**. **Prompt này là yêu cầu tiếp tục mới của người dùng.**

**Mục tiêu: có adapter LLM fine-tune tốt nhất có thể, gộp sẵn ở dạng MLX 4-bit (để A đo trên Mac) và FP16 (để C đóng gói CUDA), càng sớm càng tốt.**

**Giữ phiên luôn chạy khi người dùng ngủ:**
- Không kết thúc lượt khi còn task chưa xong. Job Kaggle train nhiều giờ: dùng vòng `sleep 900` rồi `kernels status`, mỗi lần một dòng, làm việc CPU xen giữa.
- Tạo **đúng một** lịch "LifeMate v7 B — tiếp tục mỗi giờ" (đọc `AGENTS.md`, `HANDOFF-train.md`, `outputs/train-state.json`, rồi tiếp tục prompt này nếu không có lệnh dừng). Không tạo lịch khác. Người dùng nhắn "dừng" thì dừng lịch và dừng phiên, không huỷ job Kaggle đang chạy.
- Lỗi lặp 3 lần thì ghi blocker, sang task khác, quay lại đúng một lần. Không dừng để hỏi.

### 0.1. Worktree

```
git fetch origin
git worktree add .worktrees/train -b codex/lifemate-train origin/codex/lifemate-autopilot
```

Nếu đã tồn tại thì dùng tiếp. Thêm `.worktrees/` vào `.git/info/exclude`. Trong worktree, tạo symlink tương đối tới `outputs/`, `models/` và thư mục dữ liệu local của repo chính (ví dụ `ln -s ../../outputs outputs`), thêm chúng vào `.git/info/exclude`. Dùng venv của repo chính bằng đường dẫn tương đối. Mọi lệnh git chạy trong worktree, chỉ commit lên `codex/lifemate-train`. Không có PR riêng; phiên A sẽ merge nhánh này vào PR #7.

Mọi đường dẫn trong file là tương đối với gốc repo. Kaggle CLI chỉ chạy từ `~/.kaggle-venv/bin/kaggle`, chọn tài khoản bằng `KAGGLE_API_TOKEN` đọc từ `access_token` của đúng tài khoản trong `kaggle/accounts.local.json`.

---

## 1. Luật

### 1.1. Luật thi và dữ liệu

1. Dữ liệu train chỉ từ partition `train` gốc (1.081 mẫu). Không dùng dev-A, dev-B, validation, public để train hay chọn checkpoint (chọn checkpoint bằng loss trên heldout của train).
2. LLM < 5B, tổng với ASR < 6B. Đếm tensor thật sau khi gộp.
3. Chỉ base trong `configs/models.json`, đúng revision, kiểm hash sau khi tải.
4. Không hard-code tên app, tool, ID hay nội dung dev.

### 1.2. Không làm

- **Không chạy inference hay train trên Mac** (khe model Mac thuộc phiên A). Chỉ gộp/chuyển đổi model trên CPU với `nice -n 19`, và chỉ khi RAM còn trống đủ (kiểm `vm_stat`; nếu job MLX của A đang chạy thì giới hạn một tiến trình gộp tại một lúc).
- Chỉ dùng Kaggle **acc2, acc4, acc5**. Không đụng acc1, acc3 (của phiên C).
- Không ghi `BEST.json`, không ghi `outputs/autopilot-state.json`, không dùng dev-B, validation, public.
- Merge `main`, force-push, chi tiền, dataset/notebook public, nộp portal, helper/subagent/AI khác, điều khiển trình duyệt.
- Commit `access_token`, weights, adapter, dữ liệu.

### 1.3. Kaggle

- Mỗi tài khoản một job GPU tại một lúc. Không gửi job dài cho tài khoản còn < 3 giờ GPU. Ghi giờ đã dùng sau mỗi job trong `outputs/train-state.json`.
- Preflight bốn bố cục input trước mỗi push; notebook đổi thì smoke ngắn trước.
- Mọi notebook và dataset để **private**, chia sẻ với group Kaggle "Zalo AI Challenge 2026". CLI không làm được việc này nên sau mỗi lần push, ghi vào "Việc người dùng làm" trong HANDOFF-train một dòng: tài khoản, tên, link, "mở Share, thêm group Zalo AI Challenge 2026, quyền xem". Không chờ.
- Kết quả tải về `outputs/kaggle/<job>/results/`. Mỗi run Kaggle một dòng journal riêng của bạn: `research/lifemate/experiments-train.jsonl` (`"platform":"kaggle"`).

---

## 2. Danh sách task

### B0. Mở lại

1. Tạo hoặc kiểm worktree (mục 0.1). Lưu prompt này vào `research/lifemate/codex-v7-B.md`.
2. Đọc `research/lifemate/HANDOFF.md` (mục Kaggle, C), `outputs/autopilot-state.json` (phần `kaggle_jobs`), `outputs/BEST.json` (nếu A chưa ghi thì dùng `research/lifemate/BEST.json`).
3. Kiểm trạng thái hai job đang chạy: acc2 `v6-ft-fast-epoch-01` (cap 6.144, 1.044 ví dụ, ước tính 5,4 giờ) và acc4 `v6-ft-main-epoch-01` (cap 8.072, 2.450 ví dụ, ước tính 15,2 giờ, resume sang acc5). **Không push lại** job đang chạy hay đã xong. Ghi `outputs/train-state.json`.
4. Viết `research/lifemate/HANDOFF-train.md`, commit, push.

### B1. Hoàn tất hai job LLM

1. Theo dõi đến khi xong. Job hết phiên 12 giờ mà chưa hết epoch: resume từ checkpoint mới nhất đã kiểm hash, trên tài khoản còn giờ trong acc2/acc4/acc5, cùng GPU, dtype, version. Dùng `scripts/prepare_p2_llm_continuation.py`.
2. Job lỗi: đọc ≤ 40 dòng cuối log, sửa, preflight, resume từ checkpoint, không train lại từ đầu nếu checkpoint còn tốt.
3. Xong: chọn checkpoint có heldout loss thấp nhất, tải adapter về.

### B2. Gộp và giao model (CPU Mac, `nice`)

Với mỗi adapter xong (bản nhanh trước):
1. Gộp vào base gốc FP16/bf16 trên CPU bằng exporter đã có test (C6 của v6), kiểm gộp đúng từng lớp như đã làm với ASR.
2. Chuyển sang MLX 4-bit cùng cách lượng tử với model BEST. Kiểm hash, đếm tensor (LLM < 5B; cộng ASR fine-tune < 6B).
3. Ghi vào `outputs/handoff/models.json` (ghi atomic, giữ mục cũ):
```json
{"id": "llm-ft-fast-01", "kind": "llm", "base": "qwen3.5-4b", "train_run": "...", "heldout_loss": 0.0,
 "mlx_4bit": "models/...", "fp16_merged": "models/...", "sha256": {"...": "..."},
 "llm_parameters": 0, "ready_at": "<thời gian VN>", "evaluated_by_A": null}
```
4. Nhắn người dùng một dòng khi có model mới. Phiên A sẽ đo; bạn đọc kết quả của A trong `research/lifemate/experiments.jsonl` qua `git fetch` rồi `git show origin/codex/lifemate-autopilot:research/lifemate/experiments.jsonl`.

### B3. Vòng train tiếp (khi acc còn giờ, không chờ A đo xong)

Chạy song song trên tài khoản rảnh, mỗi biến thể một yếu tố, ưu tiên theo thứ tự:
1. **ASR vòng 2:** fine-tune tiếp ASR thêm một epoch từ checkpoint 396 (hoặc train lại 2 epoch nếu resume không hợp lệ), cùng dữ liệu 3.166 audio train, chọn bằng heldout 350 audio train. Gộp, chuyển MLX 8-bit, đo CER trên 152 dev-A **trên CPU** (làn CPU, `nice`, tối đa 4 luồng, không ghi thời gian làm số latency). Giao qua `models.json` với `"kind": "asr"` chỉ khi CER thấp hơn ASR fine-tune hiện tại (14,08%) và giữ tên không kém (15/26).
2. **LLM thêm ví dụ ASR:** dữ liệu LoRA hiện có rất ít ví dụ dùng transcript ASR (khoảng 197 so với khoảng 3.370 dùng transcript gold), trong khi bài chấm toàn audio. Render lại một bundle có tỷ lệ ví dụ ASR cao hơn (dùng transcript ASR T009 của audio train, giữ nguyên target), train run mới với cấu hình của job nào xong tốt hơn ở B1.
3. **LLM LR 5e-5** (chỉ khi B1 cho thấy overfit: heldout loss tăng sớm).
4. Nếu `outputs/BEST.json` có `"training_render_needed": true` (phiên A đổi prompt): render lại dữ liệu theo prompt mới và train lại, ưu tiên cao hơn mục 2–3.

Mỗi model mới làm lại B2. Dừng nhánh train khi 2 biến thể liên tiếp không được A giữ.

### B4. Hết việc

Khi không còn job chạy, không còn biến thể hợp lý, và quota còn lại < 3 giờ trên cả ba tài khoản: viết `research/lifemate/train-report-v7.md` ngắn (bảng run, loss, giờ GPU, model đã giao, kết quả A đo), nhắn tóm tắt ≤ 10 dòng, giữ lịch mỗi giờ để kiểm nếu A bật cờ `training_render_needed`. Quota reset 07/11 07:00 VN thì tiếp tục B3.

---

## 3. HANDOFF

Sau mỗi task hoặc job: ghi đè `research/lifemate/HANDOFF-train.md` (≤ 50 dòng, tiếng Việt có dấu cách bình thường, câu đầy đủ), cập nhật `outputs/train-state.json`, commit, push. Mẫu:

```
# HANDOFF v7 Phiên B (Train) — <thời gian VN>, commit <sha>
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, update hiện tại / tổng, dự kiến xong)
## Model đã giao cho A (id, đường dẫn, heldout loss, A đã đo chưa, kết quả)
## Đã xong
## Kế tiếp
## Giờ GPU (acc2, acc4, acc5)
## Việc người dùng làm (chia sẻ notebook vào group)
```

Sau khi context bị nén: `cd .worktrees/train`, đọc `AGENTS.md`, `HANDOFF-train.md`, `outputs/train-state.json`, kiểm job Kaggle, rồi làm tiếp.

## 4. Commit

Trước mỗi commit có code: `python -m unittest discover -s tests` (đặt `LIFEMATE_DATA_ROOT`), `ruff check .`, `ruff format --check .`. Đỏ thì không commit code. Gặp `index.lock` thì chờ vài giây rồi thử lại. Không ghi đường dẫn tuyệt đối.
