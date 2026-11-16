# LifeMate — Prompt v5, Phiên 2 (Mac): kéo điểm audio lên

> Soạn ngày 03/11/2026 từ repo, nhánh `codex/lifemate-autopilot`, commit `517c8a9`: `HANDOFF.md`, `autopilot-report.md`, `experiments.jsonl` (99 dòng), `e5-audio-v4-summary.json`, `e7-c1-audio-summary-v4-01.json` (E8), `public-submissions.md`. Người soạn không chạy model. Số liệu phải kiểm lại trong repo trước khi dựa vào.
>
> Có một phiên Codex khác (Phiên 1, prompt `codex-mega-prompt-v5-phien1-kaggle.md`) lo Kaggle, CUDA, LoRA và bundle cuối. Bạn là **Phiên 2**.

---

## 0. Cách làm việc

Bạn là Codex, làm **một mình, trực tiếp, liên tục** trong repo này trên Mac M3 Pro 36 GB của nhóm. Đây là toàn bộ chỉ thị cho phiên này. Không orchestrator, không worker, không subagent, không gọi AI khác, không checkpoint hay lịch định kỳ, không chờ người duyệt.

**Prompt này là yêu cầu tiếp tục mới của người dùng.** Nó chấm dứt trạng thái `user_paused` của lần dừng ngày 03/11.

Với mỗi task ở mục 3, làm trọn vòng:

```
đọc đúng phần cần → code + test → test + Ruff
→ chạy (smoke rồi full nếu là job model) → chấm + so cặp
→ tự quyết giữ/bỏ theo mục 2 → journal + HANDOFF (+ BEST.json nếu đổi best)
→ commit + push → task kế tiếp
```

Không dừng để hỏi. Việc bị cấm (mục 1.2) thì bỏ qua, ghi một dòng, đi tiếp. Lỗi lặp 3 lần thì ghi blocker, sang task khác, quay lại đúng một lần.

**Không có hạn ngày.** Làm được càng nhiều càng tốt, cho tới khi hết ý tưởng có bằng chứng ủng hộ hoặc người dùng nhắn "dừng".

**Mục tiêu của phiên này:** tăng điểm **dev-A audio** của cấu hình tốt nhất (hiện 14,44, trong khi gold 31,81), và luôn để `research/lifemate/BEST.json` mô tả đúng cấu hình tốt nhất để Phiên 1 đóng gói lên CUDA.

### 0.1. Đường dẫn

Mọi đường dẫn là **tương đối với gốc repo**. Không ghi đường dẫn tuyệt đối vào code, docs, test hay commit. Dữ liệu qua `LIFEMATE_DATA_ROOT`, model qua `configs/models.json` và thư mục `models/` (gitignore). Gặp đường dẫn tuyệt đối trong file đang sửa thì thay bằng đường dẫn tương đối hoặc tên biến môi trường.

### 0.2. Ít giấy tờ

- Mỗi lượt chạy model: đúng **một** dòng `research/lifemate/experiments.jsonl` và tối đa **một** summary JSON. Không tạo file plan, launch, reservation, receipt, preflight riêng.
- `run.json` giữ provenance như hiện tại.
- `outputs/autopilot-state.json` đang phình hơn 100 khóa. Ở M0, chuyển các khóa lịch sử sang `outputs/autopilot-state-archive-v4.json` (giữ nguyên nội dung), state mới chỉ giữ: `rule_version`, `instruction_source`, `status`, `best`, `running_jobs`, `queue`, `dev_b_uses`, `validation_uses`, `p2_v5`, `last_update`, `next_step`. Sửa `scripts/autopilot_state.py` và test nếu cần.
- Mac không bao giờ rảnh khi còn job model hợp lệ trong hàng đợi. Việc CPU làm trong lúc job model chạy.

---

## 1. Luật

### 1.1. Luật thi và dữ liệu (không đổi)

1. Input của agent không chứa `label`, `final_state` hay file trong `*_environment/`.
2. Few-shot, trajectory, dữ liệu train **chỉ** từ partition `train` gốc. Không sửa `outputs/splits.json`.
3. Một ToolEnv mỗi mẫu, giữ mọi call đã thực thi. Không chạy nhiều phương án trên một mẫu rồi chọn. Không API ngoài lúc inference.
4. LLM < 5B, tổng mọi model lúc inference (gồm adapter) < 6B, kiểm bằng khai báo **và** đếm tensor thật.
5. Chỉ dùng model trong `configs/models.json`. Được tạo bản chuyển đổi (ví dụ MLX bf16) từ đúng `base_model` + `base_revision` đã có trong file đó; ghi rõ cách chuyển và hash.
6. Không hard-code tên app, tool, ID, argument hay nội dung dev vào prompt, controller hay ASR context. `tests/test_no_dev_leak.py` luôn xanh.
7. **Ngân sách:** dev-B đã dùng **2/6**, chỉ phiên này được dùng dev-B. **Validation (0/2) thuộc Phiên 1**, phiên này không chạy validation. Ghi journal trước mỗi lần dùng dev-B.
8. Public test: không dùng prediction hay điểm public để chỉnh từng mẫu hay tạo dữ liệu. Không phân tích prediction public để chọn thay đổi.

### 1.2. Việc không làm (bỏ qua, ghi lại, đi tiếp)

- Merge vào `main`, force-push, viết lại lịch sử git.
- Chi tiền, thêm model hay dataset ngoài danh sách, nộp bài trên portal.
- Chạy hai job model cùng lúc trên Mac.
- Dùng helper, subagent, AI khác, `.codex-orchestrator*`, `tools/codex-orchestrator`.
- Sửa file trong `.worktrees/` (đó là của Phiên 1) hay commit lên nhánh `codex/lifemate-cuda`.
- Chạy tiếp `pub-baseline-01` (người dùng đã dừng, không còn giá trị so sánh).

### 1.3. Kỷ luật thí nghiệm (giữ)

- Mỗi thí nghiệm đổi **một** yếu tố, cùng tập ID với control. Không ghi đè output cũ. `--resume` chỉ khi provenance giống hệt.
- Flag mới có code + test trước khi chạy. Không sửa source mà job đang chạy dùng.
- Báo cáo tách **đã đo / suy luận / chưa biết**. Smoke, unit test, gold replay, parity không phải bằng chứng chất lượng.

---

## 2. Luật chọn v5

### 2.1. Vì sao đổi

Đã đo: gold 31,81 nhưng audio 14,44 (45%), public (toàn audio) 18,86. E5 so với L3 trên gold +2,30 nhưng trên audio chỉ +0,01. Bài chấm thật là audio, nên chọn theo gold đã đẩy nhóm tối ưu nhầm chỗ. E8 cho thấy ASR mất 15/26 slot tên có trong transcript gold.

### 2.2. Luật mới

1. **Audio là thước đo chính.** Một thay đổi được **giữ** khi trên 152 dev-A **audio** cùng ID với cấu hình tốt nhất hiện tại:
   - (delta > 0 và cận dưới CI95 bootstrap theo cặp > 0) **hoặc** delta ≥ +2,0;
   - nhóm `empty` không giảm quá 2 mẫu;
   - timeout không tăng quá **+3** so với **cấu hình tốt nhất hiện tại** trên audio (không so với baseline nữa).
2. **Lọc nhanh trên gold được phép** cho thay đổi controller: chạy gold trước; nếu trượt luật v4 trên gold thì bỏ, không chạy audio. Nếu qua gold thì chạy audio và áp mục 2.2.1, riêng điều kiện điểm nới thành audio delta ≥ −1,0 khi gold qua với cận dưới CI95 > 0.
3. **Thay đổi chỉ ở ASR** được lọc bằng chỉ số ASR trước (mục M2), rồi mới chạy agent audio theo 2.2.1.
4. **Thay đổi chỉ nhằm latency** (L5…): giữ khi cận dưới CI95 của delta audio > −1,0 **và** timeout giảm ≥ 3 hoặc P95 giảm ≥ 2 s.
5. Latency trên M3 chỉ là cảnh báo. Latency thật và lựa chọn cuối do Phiên 1 quyết trên CUDA.
6. Thêm hàm `v5_*` + test vào `scripts/check_gates.py`. Giữ nguyên `legacy_*`, v3, v4 và mọi dòng journal cũ.

### 2.3. `research/lifemate/BEST.json`

File nhỏ, commit được, Phiên 1 đọc nó để đóng gói. Ghi lại mỗi khi best đổi:

```json
{"id": "...", "commit": "<sha có code của cấu hình>", "controller": "native",
 "flags": ["--block-repeated-calls", "..."], "fewshot_bank": "outputs/...",
 "asr": {"model_key": "qwen3-asr", "precision": "8bit", "context": "none", "postprocess": "none"},
 "llm": {"model_key": "qwen3.5-4b", "precision": "4bit-mlx", "adapter": null},
 "scores_mac": {"dev_a_gold": 31.81, "dev_a_audio": 14.44, "timeouts_audio": 8},
 "training_render_needed": false, "updated": "<thời gian VN>"}
```

`training_render_needed: true` khi thay đổi làm prompt train khác đi (ví dụ đổi system prompt, few-shot). Khi đó tự render lại bundle train (CPU, giống cách E5 đã làm) vào thư mục mới trong `outputs/` và ghi đường dẫn vào BEST.json.

---

## 3. Danh sách task

### 3.0. Hàng đợi job model trên Mac

Một job model tại một thời điểm. Khi Mac rảnh, chạy job **đầu tiên đủ điều kiện**:

1. M2 — các job ASR-only (nhanh, vài phút mỗi job)
2. M3 — agent audio với ASR thắng ở M2
3. M4 — L5 (gold rồi audio)
4. M5 — prompt chịu lỗi ASR (audio)
5. M7 — vòng controller (gold lọc, audio xác nhận)
6. M8 — dev-B audio xác nhận khi best đổi

Lưu hàng đợi trong `outputs/autopilot-state.json` (`queue`). Dùng `scripts/launch_job.py`/`scripts/detach_job.py`, ghi PID + thời điểm bắt đầu, có `--resume`.

---

### M0. Mở lại và dọn (không tốn model)

1. `git status`, nhánh `codex/lifemate-autopilot`, đồng bộ remote. Kiểm không có job model nào đang chạy (`scripts/job_status.py`).
2. Lưu prompt này vào `research/lifemate/codex-mega-prompt-v5-phien2.md`. Viết lại `AGENTS.md` (≤ 60 dòng, câu đầy đủ): nguồn chỉ thị cho phiên Mac là v5 phiên 2; tóm tắt mục 1, 2.2, 3.0, 4; ghi rõ Phiên 1 làm gì và các file của nó.
3. Đặt `user_paused=false`, `rule_version="v5"`, `pub-baseline-01` ghi `abandoned-by-user` (giữ output dở, không resume). Thu gọn state như mục 0.2.
4. Thêm luật v5 vào `scripts/check_gates.py` + test.
5. Ghi `research/lifemate/BEST.json` cho C1+L3+E5 hiện tại (số Mac đã đo).
6. Viết lại `HANDOFF.md` theo mẫu mục 4. Test + Ruff, commit, push. Cập nhật mô tả draft PR #7.

### M1. Chẩn đoán khoảng cách gold → audio (CPU, không chạy model)

Dùng output đã có của E5 gold (`E5-v4-dev-A-gold-01`) và E5 audio (`E5-v4-dev-A-audio-01`), cùng 152 ID.
1. Ghép cặp từng mẫu. Phân loại mỗi mẫu mất điểm trên audio so với gold vào **một** nhóm chính:
   - (a) ASR sai một thực thể mà tool call cần (tên, số, thời gian, tiền);
   - (b) audio không có call nào trong khi gold có;
   - (c) chỉ timeout trên audio;
   - (d) ASR sai ở lượt lịch sử (không phải lượt hiện tại);
   - (e) khác.
2. Đo CER và WER của ASR hiện tại trên mọi lượt dev-A so với transcript gold (`audio_text`), tách lượt hiện tại và lượt lịch sử. Đo recall theo loại slot (dùng lại `scripts/asr_slot_audit.py`).
3. Đo thời gian ASR mỗi mẫu: số lượt được phiên âm, có phiên âm lại lịch sử không, có cache không.
4. Ghi `research/lifemate/audio-gap-v5.json` và in ≤ 40 dòng. Thứ tự các task M2–M7 có thể đổi theo nhóm mất điểm lớn nhất; ghi lý do.

### M2. Vòng ASR nhanh (job ASR-only, không chạy agent)

Viết `scripts/asr_eval.py` (có test): chạy ASR trên mọi lượt dev-A, xuất transcript vào output riêng, tính CER, WER, recall slot theo loại (giống E8) và thời gian ASR P50/P95. Đây là bộ lọc rẻ: mỗi biến thể vài phút.

Control: cấu hình ASR hiện tại (Qwen3-ASR-0.6B MLX 8-bit). Thử lần lượt, mỗi lần một yếu tố:

| ID | Thay đổi | Ghi chú |
|---|---|---|
| A1 | Độ chính xác bf16 thay 8-bit | Chuyển từ `base_model`/`base_revision` đã có (mục 1.1.5). Bài chấm chạy bf16 trên CUDA, nên số bf16 gần thực tế hơn |
| A2 | Ngữ cảnh cho ASR | Kiểm API/template của Qwen3-ASR có nhận văn bản ngữ cảnh (context, hotword, system text) không. Ngữ cảnh **chỉ** lấy từ thứ agent được thấy: tên app trong `installed_apps`, tên và mô tả tool, giá trị enum trong spec, transcript các lượt trước. Không lấy gì từ environment, nhãn hay dev |
| A3 | Tham số giải mã | Ngôn ngữ cố định tiếng Việt, greedy so với beam nếu hỗ trợ, độ dài tối đa |
| A4 | E11: chuẩn hóa tất định sau ASR | Chỉ khi M1 cho thấy số, tiền, ngày giờ là nhóm mất đáng kể |
| A5 | Cache transcript lịch sử trong một mẫu | Chỉ là latency: không phiên âm lại cùng một file audio hai lần trong một mẫu |

Giữ một biến thể ASR khi CER giảm, recall slot tên không giảm, thời gian ASR P95 không tăng quá 1 s (trừ A1, ghi thời gian thật). Các biến thể giữ được kết hợp lại, kiểm lại một lần bằng `asr_eval.py`. Ghi mỗi job một dòng journal (`"kind":"asr-only"`).

Nếu fine-tune ASR (do Phiên 1 làm trên Kaggle, task K5) cho ra checkpoint hay adapter và có kết quả trong `outputs/kaggle/k5-*/results/`, chạy `asr_eval.py` với nó trên Mac nếu chạy được bằng MLX hoặc Torch CPU/MPS. Không chạy được thì ghi lại, Phiên 1 tự đánh giá trên CUDA.

### M3. Agent audio với ASR mới (job model)

Chạy cấu hình tốt nhất với ASR kết hợp tốt nhất từ M2 trên 152 dev-A audio. Áp luật 2.2.1. Giữ thì cập nhật BEST.json.

### M4. L5: dừng mềm theo thời gian (job model)

Patch đã soạn ở `outputs/l5-prepared-v4-01/` (ngưỡng 3 s đã đăng ký trước). Kiểm base hash, áp patch, test + Ruff, commit. Smoke 10, full gold rồi full audio. Luật 2.2.4.

### M5. Agent chịu lỗi ASR (job model)

Mục tiêu nhóm (a) và (b) ở M1. Mỗi biến thể một thí nghiệm riêng, audio là thước đo:

| ID | Thay đổi |
|---|---|
| E13 | Thêm vào system prompt một đoạn chung (không tên app hay thực thể cụ thể): lời người dùng đến từ nhận dạng giọng nói, có thể nghe nhầm tên, số; khi một tên hay giá trị không khớp, hãy dùng tool tìm kiếm hoặc liệt kê có sẵn để tìm mục gần nhất trước khi hành động |
| E14 | Khi tool trả lỗi "không tìm thấy" với một argument dạng tên, controller cho model thêm đúng một lượt nhắc tìm mục gần nhất (không tự sửa argument) |
| E15 | Với mẫu audio không có call nào sau lượt đầu (nhóm b), kiểm xem lý do là model hỏi lại hay trả lời trống; nếu do định dạng đầu ra hỏng, sửa parser. Chỉ làm nếu M1 cho thấy nhóm b lớn |

Test cho mỗi biến thể. Nếu đổi system prompt: `training_render_needed=true` trong BEST.json khi giữ.

### M6. Few-shot audio (job model)

E5 dùng trajectory với transcript gold. Thử E5a: thay câu người dùng trong ví dụ few-shot bằng transcript ASR của chính mẫu train đó (đã có từ T009, 3.516 audio train), để ví dụ giống input thật hơn. Chỉ dữ liệu train. Audio là thước đo.

### M7. Vòng controller (lấp chỗ trống)

Chọn giả thuyết từ M1 và taxonomy T3. Mỗi vòng: test, smoke 10, gold lọc, audio xác nhận (luật 2.2.2). Dừng nhánh khi 5 vòng liên tiếp bị bỏ. Không lặp lại ý tưởng đã bỏ (E9, E10, E6, L4, E2n, E3n, L1) trừ khi có lý do mới, ghi rõ.

### M8. Dev-B audio xác nhận

Khi best mới hơn C1+L3+E5 ít nhất +3 điểm audio trên dev-A: chạy dev-B audio cho best mới và C1+L3+E5 (một lần dùng mỗi cặp, ghi journal trước). Giữ khi cùng chiều. Không quá 6/6.

### M9. Báo cáo (sau mỗi lần best đổi, và khi hết việc)

Cập nhật `research/lifemate/autopilot-report.md` (tiếng Việt, câu đầy đủ): bảng thí nghiệm v5 gồm kết quả âm, kết quả ASR-only, cấu hình tốt nhất, điểm gold/audio, ngân sách. Đọc journal CUDA của Phiên 1 (`git fetch` rồi `git show origin/codex/lifemate-cuda:research/lifemate/experiments-cuda.jsonl`) và thêm một mục ngắn "Kết quả CUDA" nếu có, không sửa file của Phiên 1. Cập nhật mô tả draft PR #7. Gửi tóm tắt ≤ 15 dòng trong chat rồi quay lại M7.

---

## 4. HANDOFF và context

- Sau **mỗi task hoặc job model xong**: ghi đè `research/lifemate/HANDOFF.md`, cập nhật state, commit, push.
- HANDOFF ≤ 60 dòng, **tiếng Việt có dấu cách bình thường, câu đầy đủ**, không viết dính chữ (ví dụ viết "2.450 ví dụ", không viết "2450ví dụ"). Mẫu:

```
# HANDOFF Phiên 2 (Mac) — <thời gian VN>, commit <sha>
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
## Task đã xong (mỗi task một dòng, kèm số chính)
## Task kế tiếp và hàng đợi
## Ngân sách (dev-B x/6)
## Kết quả từ Phiên 1 đã đọc
## Đã bỏ qua vì bị cấm
## Việc người dùng làm
```

- Sau khi context bị nén: đọc `AGENTS.md`, `HANDOFF.md`, `outputs/autopilot-state.json`, `BEST.json`, kiểm job đang chạy, rồi mới làm.
- Tiết kiệm context: script in ≤ 40 dòng, chi tiết ghi file. Log chỉ `tail -n 5`. Không in transcript, trace hay argument nguyên văn, trừ khi đang soi đúng một mẫu train hoặc dev-A.

## 5. Commit

- Trước mỗi commit có code: `python -m unittest discover -s tests` (đã đặt `LIFEMATE_DATA_ROOT`), `ruff check .`, `ruff format --check .`. Đỏ thì không commit code, chỉ commit HANDOFF ghi lỗi.
- Không commit dữ liệu, audio, weights, transcript, trace thô, prediction public.
- Chỉ commit lên `codex/lifemate-autopilot`. Commit message ngắn, nói việc đã làm và kết quả.
