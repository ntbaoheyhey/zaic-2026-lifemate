# LifeMate — Prompt v6 cho Codex (Mac): một phiên duy nhất, đưa fine-tune vào bản nộp

> Soạn ngày 03/11/2026 lúc khoảng 22:20 VN, từ repo: nhánh `codex/lifemate-autopilot` (commit `dc875d8`, còn 8 file sửa chưa commit và 2 file mới), nhánh `codex/lifemate-cuda` (commit `f5a7b20`). Đã đọc `HANDOFF.md`, `HANDOFF-cuda.md`, `BEST.json`, `experiments.jsonl`, `p2-asr-finetune-v5-summary.json`, `p2-llm-efficient-smoke-v5-summary.json`, `outputs/autopilot-state.json`. Người soạn không chạy model. Kiểm lại mọi số trong repo trước khi dựa vào.

---

## 0. Cách làm việc

Bạn là Codex, làm **một mình, trực tiếp, liên tục** trong repo này trên Mac M3 Pro 36 GB của nhóm. Từ v6 **chỉ còn một phiên**: bạn vừa giữ khe chạy model trên Mac, vừa điều khiển Kaggle. Không orchestrator, không worker, không subagent, không gọi AI khác, không tạo lịch hay heartbeat mới, không điều khiển trình duyệt.

**Prompt này là yêu cầu tiếp tục mới của người dùng.** Nó thay cho mọi `next_step` kiểu "chờ người dùng" trong state.

Với mỗi task ở mục 3, làm trọn vòng:

```
đọc đúng phần cần → code + test → test + Ruff
→ chạy (smoke rồi full) trên Mac hoặc Kaggle → chấm + so cặp
→ tự quyết theo mục 2 → journal + HANDOFF (+ BEST.json nếu đổi best) → commit + push
→ task kế tiếp
```

Không dừng để hỏi. Việc bị cấm (mục 1.2) thì bỏ qua, ghi một dòng, đi tiếp. Lỗi lặp 3 lần thì ghi blocker, sang task khác, quay lại đúng một lần.

**Không có hạn ngày do prompt đặt.** Mốc của BTC (solution freeze 16/11 theo ghi chú cũ) thì kiểm lại trong `docs/submission-checklist.md`. Ưu tiên việc nào làm điểm audio thật tăng sớm nhất.

**Mục tiêu:** đưa ASR fine-tune và LLM fine-tune vào cấu hình tốt nhất nếu chúng thật sự giúp điểm audio, rồi có bundle chạy được trên CUDA cho bản nộp cuối.

### 0.1. Đường dẫn

Mọi đường dẫn là **tương đối với gốc repo**. Không ghi đường dẫn tuyệt đối vào code, docs, test, notebook hay commit. Dữ liệu qua `LIFEMATE_DATA_ROOT`, model qua `configs/models.json` và `models/` (gitignore). Kaggle CLI chỉ chạy từ `~/.kaggle-venv/bin/kaggle`, chọn tài khoản bằng `KAGGLE_API_TOKEN` đọc từ file `access_token` của đúng tài khoản trong `kaggle/accounts.local.json`.

### 0.2. Ít giấy tờ

- Mỗi lượt chạy (Mac hoặc Kaggle): đúng **một** dòng `research/lifemate/experiments.jsonl` và tối đa **một** summary JSON. Không file plan, launch, reservation, receipt riêng.
- HANDOFF ≤ 60 dòng. Script in ≤ 40 dòng. Log chỉ `tail -n 5`.
- Mac không bao giờ rảnh khi còn job model hợp lệ. Trong lúc job Kaggle chạy thì Mac chạy job của Mac.

---

## 1. Luật

### 1.1. Luật thi và dữ liệu (không đổi)

1. Input của agent không chứa `label`, `final_state` hay file trong `*_environment/`.
2. Dữ liệu train, few-shot, fine-tune **chỉ** từ partition `train` gốc (1.081 mẫu). Không sửa `outputs/splits.json`.
3. Một ToolEnv mỗi mẫu, giữ mọi call đã thực thi. Không chạy nhiều phương án trên một mẫu rồi chọn. Không API ngoài lúc inference.
4. LLM < 5B, tổng mọi model lúc inference < 6B, kiểm bằng khai báo **và** đếm tensor thật. Adapter đã gộp vào trọng số thì không thêm tham số, nhưng vẫn phải đếm lại.
5. Chỉ dùng model trong `configs/models.json` và bản fine-tune/chuyển đổi từ đúng `base_model` + `base_revision` đó, ghi hash. Ngoại lệ B2 chỉ cho đo ASR nghiên cứu độc lập, không cho tích hợp hay fine-tune ứng viên mới.
6. Không hard-code tên app, tool, ID, argument hay nội dung dev. `tests/test_no_dev_leak.py` luôn xanh.
7. Ngân sách: dev-B **2/6**, validation **0/2**. Từ v6 cả hai đều do phiên này quản lý. Ghi journal và state **trước** mỗi lần dùng.
8. Public test: không dùng prediction hay điểm public để chỉnh từng mẫu hay tạo dữ liệu.

### 1.2. Việc không làm (bỏ qua, ghi lại, đi tiếp)

- Merge vào `main`, force-push, viết lại lịch sử git.
- Chi tiền, thêm model hay dataset ngoài danh sách (chỉ ngoại lệ model để đo nghiên cứu độc lập đúng B2, không ngoại lệ dataset), nộp bài trên portal, upload Drive, đặt dataset hay notebook Kaggle ở chế độ public.
- Đưa lên Kaggle nhãn, `final_state`, hay dữ liệu dev-B/validation ngoài input + audio + environment.
- Chạy hai job model cùng lúc trên Mac. Chạy hai job GPU cùng lúc trên một tài khoản Kaggle.
- Bắt đầu job model mới trên Mac khi `outputs/autopilot-state.json` có bất kỳ `reservations` nào đang `active` (phiên tạo submission hoặc phiên nghiên cứu model, mục 3.0).
- Dùng helper, subagent, AI khác, `.codex-orchestrator*`, điều khiển trình duyệt, tạo lịch mới.
- Commit `kaggle.json`, `access_token`, tên tài khoản hay email.

### 1.3. Kỷ luật thí nghiệm (giữ)

- Mỗi thí nghiệm đổi **một** yếu tố, cùng 152 ID dev-A với control. Không ghi đè output cũ. `--resume` chỉ khi provenance giống hệt.
- Flag mới có code + test trước khi chạy. Không sửa source mà job đang chạy dùng.
- Báo cáo tách **đã đo / suy luận / chưa biết**. Smoke, loss train, parity không phải bằng chứng chất lượng.

---

## 2. Luật chọn (giữ v5, nói rõ cho fine-tune)

1. **Audio dev-A trên Mac là thước đo chính** cho mọi so sánh chất lượng (để mọi số cùng một nền). Giữ khi trên 152 dev-A audio cùng ID với BEST hiện tại: (delta > 0 và cận dưới CI95 > 0) hoặc delta ≥ +2,0; `empty` không giảm quá 2 mẫu; timeout không tăng quá 3.
2. Thay đổi chỉ ở ASR: lọc trước bằng `scripts/asr_eval.py` (CER, recall slot, P95 thời gian ASR), qua lọc mới chạy agent audio.
3. Adapter LLM: chạy gold trước (luật v4 trên gold), qua thì chạy audio theo mục 2.1. Kiểm thêm `ask_plus_action` và `dev-A-rare` không giảm.
4. Thay đổi chỉ nhằm latency: cận dưới CI95 của delta audio > −1,0 **và** timeout giảm ≥ 3 hoặc P95 giảm ≥ 2 s.
5. Latency CUDA quyết ở task D (mục 3). Số M3 chỉ là cảnh báo.

---

## 3. Danh sách task

### 3.0. Hàng đợi và phối hợp với phiên submission

- Hàng đợi Mac lưu ở `outputs/autopilot-state.json` (`queue`). Kaggle lưu ở `kaggle_jobs` trong cùng file: tài khoản, slug, thời điểm gửi, trạng thái, giờ GPU đã dùng.
- Người dùng có thể mở **một chat Codex khác để tạo file submission public** (prompt `codex-prompt-submission-v6.md`). Phiên đó sẽ ghi `reservations: [{"id": "...", "kind": "public-submission", "status": "active"}]` vào state khi cần dùng Mac. Phiên nghiên cứu model (`codex-prompt-model-research-v6.md`) cũng dùng cùng cơ chế với `kind: "model-research"`. Khi thấy bất kỳ reservation `active` nào: **không** bắt đầu job model mới trên Mac (job đang chạy thì chạy tiếp tới xong), chỉ làm việc CPU và Kaggle. Khi reservation chuyển `released`, chạy tiếp hàng đợi.
- Không sửa `outputs/submissions/`, `research/lifemate/public-submissions.md` hay reservation của phiên kia. Khi commit, chỉ `git add` đúng file của mình; nếu gặp `index.lock` thì chờ vài giây rồi thử lại.

### A. Mở lại và dọn (không tốn model)

1. `git status`. Có 8 file sửa và 2 file mới chưa commit (`scripts/cuda_audio.py`, `scripts/prepare_p2_llm_continuation.py`, `scripts/prepare_p2_llm_recovery.py`, `scripts/submission_entrypoint.py`, `scripts/submission_runtime.py`, `src/lifemate/asr.py`, `src/lifemate/backends.py`, notebook `p2-ft-llm-fla-cap8072-s5-v5-01`, `scripts/materialize_cuda_package.py`, `src/lifemate/cuda_attention.py`). Đọc diff, chạy test + Ruff. Xanh thì commit với message nói rõ đây là việc dở của phiên trước. Đỏ thì sửa cho xanh rồi commit; không sửa được trong 3 lần thì `git stash` kèm ghi chú trong HANDOFF.
2. **Gộp hai phiên thành một:** `git fetch origin`, rồi `git merge origin/codex/lifemate-cuda` vào `codex/lifemate-autopilot` (merge, không rebase). Giữ nguyên `experiments-cuda.jsonl` và `HANDOFF-cuda.md` làm lịch sử, không ghi thêm vào đó; từ giờ mọi dòng journal mới vào `experiments.jsonl` với `"platform":"kaggle"` khi chạy trên Kaggle. Không xóa worktree `.worktrees/cuda`, chỉ ghi "không dùng nữa" trong `AGENTS.md`. Draft PR #8 giữ nguyên, ghi một dòng trong mô tả rằng việc đã chuyển sang PR #7.
3. Kiểm trạng thái mọi job Kaggle còn ghi trong state của cả hai phiên (đặc biệt acc3 `p2-ft-llm-fla-s5-v5-01`, gửi 22:01). Tải kết quả đã xong về `outputs/kaggle/<job>/results/`, ghi journal nếu chưa có.
4. Lưu prompt này vào `research/lifemate/codex-mega-prompt-v6.md`. Viết lại `AGENTS.md` (≤ 60 dòng): nguồn chỉ thị duy nhất là v6, tóm tắt mục 1, 2, 3.0 và mẫu HANDOFF. Viết lại HANDOFF. Test + Ruff, commit, push.

### B. Đánh giá ASR fine-tune (Mac, làm ngay sau A)

ASR đã fine-tune xong một epoch trên 3.166 audio train (heldout loss 0,739 → 0,516), bản gộp FP16 ở `models/p2-asr-ft-396-fp16-v5-02`. **Chưa đo chất lượng.**
1. Chuyển sang MLX theo đúng cách đã làm với A1 (bf16) và thêm bản 8-bit cùng mức lượng tử với control. Kiểm hash, số tensor, tổng tham số.
2. `scripts/asr_eval.py` trên 152 dev-A: CER, WER, recall slot theo loại, P95 thời gian ASR. So với control 8-bit (CER 20,67%, tên/chuỗi 11/26) và A1 bf16 (CER 20,62%).
3. Qua lọc (CER giảm, recall tên không giảm, P95 ASR không tăng quá 1 s) thì chạy agent audio 152 dev-A với BEST hiện tại, chỉ đổi ASR. Luật mục 2.1. Giữ thì cập nhật BEST.json (`asr.model_key` trỏ bản fine-tune, ghi hash).
4. Không qua: ghi kết quả. Thử tối đa một bản khác (ví dụ bản bf16 nếu 8-bit làm mất chất lượng), rồi chuyển sang việc khác.

### B2. Đo CER ứng viên ASR khác (Mac, sau B, khi Mac rảnh)

Báo cáo `research/lifemate/model-research-v6.md` đề xuất giữ bộ hiện tại nhưng đáng thử PhoWhisper-medium, Whisper large-v3-turbo và Gipformer; phần dư thật khoảng 402–678 triệu tham số.
1. Chỉ đo ứng viên qua đủ điều kiện trong báo cáo (phát hành trước 26/10/2026, licence phù hợp, vừa ngân sách khi giữ LLM hiện tại theo cách đếm thận trọng).
2. Tải vào `outputs/model-research/<tên>/` (gitignore), ghi repo, revision, hash. Không thêm vào `configs/models.json`, không dùng trong pipeline nộp.
3. `scripts/asr_eval.py` (hoặc adapter nhỏ có test) trên 152 dev-A: CER, WER, recall slot tên/số, P95 thời gian. So với control 8-bit và với ASR fine-tune ở B. Mỗi ứng viên một dòng journal `"kind":"model-research-asr"`.
4. Nếu một ứng viên **chưa fine-tune** đã có CER thấp hơn ASR fine-tune ở B ít nhất 2 điểm phần trăm và recall tên cao hơn: ghi đề xuất vào "Việc người dùng làm" (cần người dùng cho phép thêm vào `configs/models.json`, sau đó mới fine-tune và chạy agent audio). Không tự đổi.
5. Không chạy được trên Mac thì ghi lý do, bỏ qua. Không đẩy lên Kaggle chỉ để đo ứng viên.

### C. Fine-tune LLM trên Kaggle (song song với B)

Đã đo: QLoRA NF4 trên 2×T4, FP16, cap 6.144 token, khoảng **240 giây mỗi update** (8 ví dụ), bộ nhớ đỉnh 6,6 và 5,8 GiB. Cap 6.144 chỉ giữ 1.044/2.450 ví dụ; cap 8.072 giữ đủ 2.450. Đang so runtime FLA trên acc3.
1. Chọn runtime theo số đo (FLA nếu nhanh hơn và loss hữu hạn, không thì runtime hiện tại).
2. Chọn cap: tính tổng giờ GPU cho một epoch = số update × giây/update đo ở cap đó. Nếu cap 8.072 cần ≤ 30 giờ GPU (chia nhiều phiên 12 giờ, resume qua tài khoản cùng GPU/dtype/version), dùng cap 8.072. Không thì dùng cap 6.144. Ghi phép tính vào journal.
3. Chạy một epoch, lưu checkpoint thường xuyên (ít nhất mỗi 25 update), eval heldout mỗi 50 update, dừng sớm khi eval loss không giảm 3 lần liên tiếp. Dùng `scripts/prepare_p2_llm_continuation.py` để resume đúng hash. Theo dõi `kernels status` cách ≥ 10 phút, mỗi lần một dòng.
4. Trước mỗi lần push: preflight bốn bố cục input; mỗi tài khoản một job GPU; tài khoản còn < 3 giờ thì không gửi job dài.
5. Có checkpoint tốt nhất thì sang C6 dưới đây, không chờ hết mọi biến thể.
6. **Đưa adapter về Mac để đánh giá:** gộp adapter vào base gốc (bf16 hoặc FP16, trên CPU, kiểm gộp đúng từng lớp như đã làm với ASR), rồi lượng tử sang MLX 4-bit giống model BEST. Kiểm tổng tham số. Chạy dev-A gold rồi audio với BEST, chỉ đổi model. Luật mục 2.3.
7. Nếu adapter không qua: chỉnh tối đa 2 lần (LR 5e-5, hoặc tăng tỷ lệ ví dụ ASR trong dữ liệu), mỗi lần một run mới. Vẫn không qua thì bản nộp không có adapter LLM.

### D. CUDA cho bản nộp cuối (Kaggle, khi có tài khoản rảnh)

Bài chấm chạy trên A30. Đã đo trên T4: smoke K1 P95 30,3 s và 2/2 timeout, nghĩa là đường CUDA hiện tại **chưa** dùng được.
1. Làm cho backend CUDA nhanh chạy được: FLA 0.6.0 cho lớp linear attention (đã có code ở nhánh cuda), convolution, tái dùng KV cache giữa các lượt trong một mẫu. Smoke 2 mẫu, rồi 20 mẫu dev-A audio.
2. Khi smoke 20 mẫu ổn: chạy đủ 152 dev-A audio trên T4 với BEST (kể cả ASR/LLM fine-tune nếu đã giữ, dùng bản gộp FP16). Ghi điểm, P50/P95, timeout, bộ nhớ, và so với số Mac.
3. Nếu T4 vẫn trượt latency (P95 > 25 s hoặc timeout > 2%): ghi rõ, thử giảm `--max-tokens`, `--fewshot-token-budget` hoặc `--max-steps` theo đúng luật latency mục 2.4 (so trên Mac trước, rồi đo lại trên T4). Không tuyên bố A30 sẽ đạt.
4. Tổng tham số đếm tensor thật trên CUDA.

### E. Prompt và controller (chỉ khi Mac rảnh trong lúc chờ Kaggle)

Đã soạn, có test, chưa chạy: E13 (prompt chịu lỗi ASR), E5a (few-shot dùng transcript ASR), R1 audio (đã trượt gold, bỏ). Thứ tự: E5a, rồi E13.
- Chạy trên model **không adapter**, audio dev-A, luật mục 2.1.
- Lưu ý: E13 đổi prompt nên adapter đã train sẽ lệch prompt. Nếu E13 được giữ **và** adapter cũng được giữ, chạy thêm một lượt kết hợp (adapter + E13) trên audio. Giữ tổ hợp tốt nhất. Chỉ train lại adapter với prompt mới khi còn ≥ 30 giờ GPU và còn thời gian trước mốc BTC.
- E5a chỉ đổi nội dung few-shot nên adapter vẫn dùng được; vẫn phải đo tổ hợp như trên nếu cả hai được giữ.
- Không lặp lại ý tưởng đã bỏ (E9, E10, E6, L4, E2n, E3n, L1, A2, R1) nếu không có lý do mới.

### F. Dev-B và validation

1. Khi BEST mới hơn C1+L3+E5 ít nhất +3 điểm audio trên dev-A (ví dụ nhờ fine-tune): chạy dev-B audio cho BEST mới và C1+L3+E5 (một lần dùng cho cặp). Giữ khi cùng chiều.
2. Khi đã có ứng viên cuối (sau B, C, D): chạy validation audio trên Mac, tối đa 2 ứng viên (ví dụ có fine-tune và không fine-tune), mỗi ứng viên **một lần**. Ghi journal trước. Không chỉnh gì sau khi xem kết quả. Chọn bản nộp theo validation.

### G. Bundle cuối

1. Docker image linux/amd64, base CUDA hợp với A30, backend từ task D, checkpoint ghim (bản gộp fine-tune nếu được giữ), chạy offline, đọc input theo `docs/submission-format.md`, ghi `result/submission.jsonl`. Watchdog cứng 30 s mỗi mẫu, giữ call đã thực thi khi hết giờ.
2. Kiểm trên Kaggle bằng cùng entrypoint và cùng version pip với 152 dev-A audio; kiểm trên Mac bằng `docker run` CPU 2 mẫu (chỉ cấu trúc).
3. `docker save` nén vào `outputs/release/<tên>/`, kèm SHA256 và `README.md` tiếng Việt ≤ 10 bước. Người dùng tự upload Drive và nộp. BTC chỉ nhận tối đa 2 lần nộp solution, chấm bản cuối.
4. Bước tùy chọn "train full" (đủ 1.545 mẫu) chỉ làm khi người dùng nhắn đúng cụm "train full", theo mục K10 trong `research/lifemate/codex-mega-prompt-v5.1-phien1.md`.

### H. Báo cáo

Sau mỗi lần BEST đổi và khi hết việc: cập nhật `research/lifemate/autopilot-report.md` (tiếng Việt, câu đầy đủ): bảng thí nghiệm gồm kết quả âm, ASR/LLM fine-tune, Mac so với CUDA, giờ GPU từng tài khoản, ngân sách, bản khuyến nghị nộp, việc người dùng cần làm. Cập nhật mô tả draft PR #7. Gửi tóm tắt ≤ 15 dòng trong chat, rồi quay lại việc còn lại.

---

## 4. HANDOFF và context

- Sau mỗi task hoặc job xong: ghi đè `research/lifemate/HANDOFF.md`, cập nhật state, commit, push.
- HANDOFF ≤ 60 dòng, **tiếng Việt có dấu cách bình thường, câu đầy đủ**, không viết dính chữ. Mẫu:

```
# HANDOFF v6 — <thời gian VN>, commit <sha>
## Đang làm (job Mac: PID, log, dự kiến xong; job Kaggle: tài khoản, slug, gửi lúc)
## BEST (tóm BEST.json; điểm dev-A gold/audio; ASR và LLM fine-tune có/không)
## Đã xong (mỗi task một dòng, kèm số chính)
## Kế tiếp (hàng đợi Mac, hàng đợi Kaggle)
## Kaggle (acc1–acc5: giờ GPU đã dùng, job)
## Ngân sách (dev-B x/6, validation y/2)
## Reservation của phiên submission (nếu có)
## Đã bỏ qua vì bị cấm
## Việc người dùng làm
```

- Sau khi context bị nén: đọc `AGENTS.md`, `HANDOFF.md`, `outputs/autopilot-state.json`, `BEST.json`, kiểm job Mac và Kaggle đang chạy, rồi mới làm.
- Không in transcript, trace hay argument nguyên văn, trừ khi đang soi đúng một mẫu train hoặc dev-A.

## 5. Commit

- Trước mỗi commit có code: `python -m unittest discover -s tests` (đã đặt `LIFEMATE_DATA_ROOT`), `ruff check .`, `ruff format --check .`. Đỏ thì không commit code, chỉ commit HANDOFF ghi lỗi.
- Không commit dữ liệu, audio, weights, adapter, transcript, trace, prediction, Docker tarball, credential.
- Chỉ commit lên `codex/lifemate-autopilot`. Commit message ngắn, nói việc đã làm và kết quả.

## 6. Bổ sung người dùng: hai pipeline fine-tune và FT1

- Ưu tiên C ngay; không chờ reservation Mac. Trong lúc chờ Mac, chỉ Kaggle, CPU và làn CPU đo ASR được người dùng cho phép riêng.
- Acc2 chạy pipeline nhanh cap 6.144 (1.044 ví dụ); acc4 chạy pipeline chính cap 8.072 (2.450 ví dụ), resume sang acc5 khi hết phiên. Cùng LR 1e-4, cùng FLA nếu số đo nhanh hơn và loss hữu hạn. Tính giờ từ số đo thật của từng cap.
- Mỗi tài khoản một GPU job; còn dưới 3 giờ không gửi job dài. Preflight bốn bố cục trước push, notebook đổi phải smoke ngắn trước full. Checkpoint ít nhất mỗi 25 update, eval heldout mỗi 50 update, dừng sau ba lần eval không cải thiện; resume giữ GPU, dtype, version và hash.
- ASR đã train một epoch ở `models/p2-asr-ft-396-fp16-v5-02`: không train lại. Đo CER, WER, recall tên trên CPU ngay. Latency CPU không thay cho gate latency MLX.
- Adapter nhanh xong: gộp base gốc trên CPU, kiểm từng lớp; MLX 4-bit khớp BEST, đếm tensor LLM <5B và LLM + ASR fine-tune <6B. Ghi FT1 = BEST + hai model fine-tune vào state, chưa đổi BEST.
- Khi Mac rảnh, cùng 152 dev-A: BEST + chỉ ASR fine-tune audio; BEST + chỉ LLM fine-tune gold rồi audio; FT1 audio. Chọn theo mục 2 và đóng gói FP16 tổ hợp được giữ cho D ngay.
- Mọi notebook/dataset Kaggle private. Sau mỗi push, ghi việc chia sẻ group Zalo AI Challenge 2026 quyền xem vào HANDOFF; nhắn tài khoản, tên, link cho người dùng mở Share. Không browser, không chờ chia sẻ xong mới chạy; danh tính/link chỉ giữ ngoài Git hoặc trong chat.
- Báo chat tối đa tám dòng khi hai job chạy (kèm ETA), có adapter đầu tiên hoặc có điểm FT1.

## 7. Bổ sung người dùng: tự tạo submission khi BEST đổi

- Khi BEST mới đã qua luật chọn và khác bản public gần nhất, tự tạo submission, tối đa hai file mới mỗi ngày. Không nộp portal; không sửa reservation/output của phiên khác đang chạy.
- Mặc định Kaggle chỉ sau cổng CUDA: đúng cấu hình, FP16 đã gộp, đúng GPU sẽ chạy public, đủ 152 dev-A audio, timeout ≤3/152 với watchdog 30 giây gồm ASR, điểm không thấp hơn Mac quá 1 điểm. Chưa qua thì Mac theo `research/lifemate/codex-prompt-submission-v6.md`: reservation, source snapshot, smoke 5 rồi full.
- Kaggle: dataset private input/audio/environment public không nhãn; snapshot source và hash model FP16. Chia 634 mẫu theo thứ tự ID thành tối đa ba phần, mỗi phần trên tài khoản rảnh còn ≥4 giờ, hoàn tất trong 12 giờ. Smoke 5 trước full, một ToolEnv mỗi mẫu, giữ actual calls, không tăng watchdog. Tải kết quả về `outputs/kaggle/<job>/results/`, gộp và kiểm mỗi ID đúng một lần. Nhắn link để người dùng chia sẻ group quyền xem.
- `make_submission.py` và `validate_submission.py` phải PASS; description tiếng Anh ≤800 ký tự, bản Việt nêu đúng LoRA trên train gốc, đã gộp, tổng tham số và GPU. Summary thêm platform/gpu; cập nhật public-submissions và một journal row cho bản mới thuộc phiên này; không commit prediction.
- Báo ≤8 dòng: đường dẫn submission/description, cấu hình, nền/GPU, timeout và 0-call so pub-c1-01 (37/149), nhắc Public test data và small models (<6B), nhắc gửi điểm public.
- Không đọc prediction public để tìm lỗi hoặc tuning từng mẫu; điểm public chỉ so cấu hình tổng thể.
