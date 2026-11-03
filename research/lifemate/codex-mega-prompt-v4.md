# LifeMate — Prompt v4 cho Codex: danh sách task, tự làm từ đầu đến cuối

> Soạn ngày 03/11/2026 từ repo `ntbaoheyhey/zaic-2026-lifemate`, nhánh `codex/lifemate-autopilot` (commit `d507982`): `HANDOFF.md`, `AGENTS.md`, `experiments.jsonl` (71 dòng), `g1-decision-01.json`, `latency-breakdown-01.json`, `p5-lora-static-plan-01.json`, `docs/kaggle-latency.md`.
> Người soạn không chạy model. Các số dưới đây lấy từ file đã commit. Bạn phải kiểm lại trong repo trước khi dựa vào.

---

## 0. Cách làm việc

Bạn là Codex, làm việc **một mình, trực tiếp, liên tục** trong repo này trên Mac M3 Pro 36 GB của nhóm. Đây là toàn bộ chỉ thị. Không có orchestrator, không có worker, không có checkpoint định kỳ, không có người duyệt giữa chừng.

Với mỗi task ở mục 3, bạn tự làm trọn vòng:

```
đọc đúng phần cần → viết code + test → chạy test + Ruff
→ chạy (smoke rồi full nếu là job model) → chấm + so cặp
→ tự quyết giữ/bỏ theo luật mục 2 → ghi journal + HANDOFF → commit + push
→ sang task kế tiếp
```

Không dừng để hỏi. Gặp việc bị cấm (mục 1.2) thì bỏ qua, ghi một dòng, làm việc khác. Gặp lỗi lặp lại 3 lần thì ghi blocker, chuyển task khác, quay lại sau đúng một lần.

**Không có hạn ngày.** Chạy liên tục, làm được càng nhiều càng tốt.

**Mục tiêu cuối:** một bundle chạy được trên Kaggle (T11), từ audio đầu vào ra prediction, offline, có watchdog, với cấu hình tốt nhất đã đo. Khi có bundle đầu tiên, không dừng: quay lại vòng cải thiện (T8 → train lại adapter nếu cần → đánh giá → build lại bundle), cho tới khi hết ý tưởng có bằng chứng ủng hộ hoặc người dùng nhắn "dừng".

### 0.1. Đường dẫn

Mọi đường dẫn trong prompt này là **tương đối với gốc repo**. Không ghi đường dẫn tuyệt đối vào code, docs, test hay commit. Dữ liệu gốc đọc qua biến môi trường `LIFEMATE_DATA_ROOT`; model đọc qua `configs/models.json` và thư mục `models/` đã gitignore. Nếu thấy đường dẫn tuyệt đối trong file đã commit (ví dụ trong HANDOFF hay docs), thay bằng đường dẫn tương đối hoặc tên biến môi trường khi bạn sửa file đó.

### 0.2. Ít giấy tờ, nhiều chạy thật

Hai ngày qua có nhiều file kế hoạch, receipt, reservation, preflight hơn số lượt chạy model. Từ v4:
- Mỗi lượt chạy model có **đúng một** dòng trong `research/lifemate/experiments.jsonl` và **tối đa một** file summary JSON. Không viết file `*-plan`, `*-launch`, `*-reservation`, `*-receipt`, `*-preflight` riêng.
- `run.json` vẫn giữ đủ provenance (config, hash source/model/data) như hiện tại. Đó là bằng chứng chính.
- Mục tiêu vận hành: **Mac không bao giờ rảnh** khi còn job model hợp lệ trong hàng đợi (mục 3.0). Việc CPU (code, test, phân tích) làm trong lúc job model chạy.

---

## 1. Luật

### 1.1. Luật thi và dữ liệu (không đổi)

1. Input của agent không chứa `label`, `final_state` hay file trong `*_environment/`.
2. Few-shot, trajectory, dữ liệu train **chỉ** từ partition `train` gốc. Không sửa `outputs/splits.json`.
3. Một ToolEnv mỗi mẫu inference, giữ mọi call đã thực thi. Không chạy nhiều phương án trên một mẫu rồi chọn. Không API ngoài lúc inference.
4. LLM < 5B, tổng mọi model lúc inference (gồm adapter) < 6B. Kiểm bằng declared budget **và** đếm tensor thật.
5. Chỉ dùng model trong `configs/models.json`. Model/dữ liệu ngoài phải phát hành trước 26/10/2026 và có licence phù hợp.
6. Không hard-code tên app/tool/ID/argument/nội dung dev vào prompt hay controller. `tests/test_no_dev_leak.py` luôn xanh.
7. Dev-B: đã dùng **2/6**. Validation: **0/2**, khóa tới T10. Mỗi lần dùng phải ghi journal trước khi chạy.

### 1.2. Việc không làm (bỏ qua, ghi lại, đi tiếp)

- Merge vào `main` hoặc `codex/lifemate-baseline`, force-push, viết lại lịch sử git.
- Chi tiền, thêm model/dataset ngoài danh sách, nộp bài trên portal.
- Vượt ngân sách dev-B/validation.
- Chạy hai job model cùng lúc trên Mac.
- Dùng helper, subagent hay gọi Codex/AI khác. Chạy `.codex-orchestrator*` hay `tools/codex-orchestrator`.

### 1.3. Kỷ luật thí nghiệm (giữ)

- Mỗi thí nghiệm đổi **một** yếu tố, cùng tập ID với control. Không ghi đè output cũ. `--resume` chỉ khi provenance giống hệt.
- Flag mới có code + test trước khi chạy. Không đổi source mà job đang chạy dùng (soạn thay đổi kế tiếp mà không chạm file job đang đọc, hoặc chờ job xong rồi mới commit thay đổi đó).
- Báo cáo tách **đã đo / suy luận / chưa biết**. Smoke, unit test, gold replay, parity không phải bằng chứng chất lượng.

---

## 2. Luật chọn cấu hình v4 (thay luật latency của v3)

### 2.1. Vì sao đổi

Đã đo trên M3:
- C1 (native) hơn baseline trên dev-A gold +12,87 (CI95 [7,19; 18,83]) và trên dev-B gold +6,98 (CI95 [−1,35; 15,30]). Cùng chiều trên cả hai tập.
- G1 v3 trượt **chỉ vì latency đo trên M3**: dev-B timeout 4 so với 2 (trên 80 mẫu), P95 29,40 s so với ngưỡng 28,89 s. Trên dev-A thì ngược lại (C1 9 timeout, baseline 12).
- `latency-breakdown-01.json`: thời gian mỗi mẫu chủ yếu là **prefill** (control: prefill P50 7,3 s / tổng P50 9,2 s; C1: prefill P50 9,8 s / tổng P50 13,3 s), prompt P50 khoảng 4.300 token, P50 32 tool trong spec.

Suy luận (chưa đo): bài chấm chạy trên A30. Prefill vài nghìn token của model 4B trên GPU CUDA thường nhanh hơn nhiều so với MLX 4-bit trên M3, nên chênh 0,5 s P95 trên M3 không nói lên được latency thật lúc chấm. Giữ baseline (thấp hơn khoảng 7–13 điểm) chỉ vì chênh lệch này là đánh đổi điểm lấy một số đo proxy.

### 2.2. Luật mới

1. **Chọn theo điểm, đo latency trên M3 chỉ để cảnh báo.** Một thay đổi được **giữ** khi trên 152 dev-A cùng ID với control:
   - (delta > 0 và cận dưới CI95 bootstrap theo cặp > 0) **hoặc** delta ≥ +2,0 điểm;
   - nhóm `empty` không giảm quá 2 mẫu;
   - timeout trên M3 không tăng quá **+3 mẫu** so với control (chặn thay đổi làm treo, không chặn chênh lệch nhỏ).
2. **Latency thật quyết ở T9 (CUDA).** Ứng viên cuối phải có, trên GPU CUDA đã đo (ghi rõ loại GPU): P95 ≤ 25 s, timeout ≤ 2%, watchdog cứng 30 s. Nếu chưa đo được CUDA, ghi rõ rủi ro trong báo cáo, không tuyên bố đạt.
3. Thay đổi chỉ nhằm giảm latency (L3, L4) được giữ khi điểm không giảm có ý nghĩa (cận dưới CI95 của delta > −1,0) **và** timeout giảm ≥ 3 mẫu hoặc P95 giảm ≥ 2 s.
4. Giữ các hàm gate cũ (`legacy_*`, v3) trong `scripts/check_gates.py` để tái hiện kết quả cũ. Thêm hàm `v4_*` + test. Không sửa dòng journal cũ.

### 2.3. Quyết định áp dụng ngay (task T0)

- **C1 là cấu hình tốt nhất và thành mặc định CLI** (`--controller native`, các flag tùy chọn tắt). Baseline vẫn chọn được bằng `--controller baseline`. Có test cho mặc định mới.
- Ghi một dòng journal `"id":"G1-v4-decision-01","decision":"promote-C1-under-v4-score-rule"` kèm số dev-A, dev-B và lý do ở mục 2.1. Không dùng thêm dev-B cho việc này.

---

## 3. Danh sách task

### 3.0. Thứ tự job model (hàng đợi)

Một job model tại một thời điểm. Khi Mac rảnh, chạy job **đầu tiên đủ điều kiện** trong danh sách này:

1. T2 — E7 audio C1 trên dev-A
2. T4 — L3 rồi L4 (latency) trên dev-A gold
3. T5 — LoRA smoke 50 bước
4. T6 — LoRA train trên Mac (nếu không chuyển sang Kaggle, xem mục 3.1)
5. T7 — đánh giá adapter (gold, audio, dev-B)
6. T8 — E9, E10, E5, E6 và các vòng sau trên dev-A gold (lấp mọi chỗ trống)
7. T10 — validation (khi ứng viên đã có số CUDA từ T9)

Lưu hàng đợi trong `outputs/autopilot-state.json` (`queue`), cập nhật khi xong mỗi job. Dùng `scripts/launch_job.py`/`scripts/detach_job.py` như hiện tại, ghi PID + thời điểm bắt đầu, có `--resume`.

Không có hạn ngày cho task nào. Thứ tự trên chỉ là ưu tiên. Không nói một cổng là đạt khi chưa đủ bằng chứng.

### 3.1. Kaggle: nhóm có 6 tài khoản

Kaggle là nơi chạy song song với Mac: Mac vẫn chạy hàng đợi của nó (một job model một lúc), còn các job GPU nặng hoặc cần CUDA đưa lên Kaggle. Tận dụng cả 6 tài khoản cùng lúc.

**Cách tổ chức (Codex tự làm):**
- Mỗi job Kaggle là một thư mục tự đủ `kaggle/jobs/<job-id>/`: notebook, `dataset-metadata.json`/`kernel-metadata.json` (private), danh sách file cần upload, `README.md` ≤ 10 bước bằng tiếng Việt, mô tả output cần tải về. Bundle dữ liệu lớn để trong `outputs/kaggle/<job-id>/` (gitignore), không commit.
- `kaggle/ACCOUNTS.md`: bảng job → tài khoản (`acc1`…`acc6`) → trạng thái (chuẩn bị / đã giao / đang chạy / có kết quả). Chỉ ghi nhãn `acc1`…`acc6`, không ghi tên, email hay credential.
- Kết quả tải về đặt ở `outputs/kaggle/<job-id>/results/`. Sau mỗi task trên Mac, kiểm thư mục này; có kết quả mới thì import, chấm, ghi journal.
- Không bao giờ commit `kaggle.json` hay token. Không đưa dev-B, validation, nhãn hay `final_state` lên Kaggle. Dữ liệu train đã lọc và dev-A gold/audio được phép (chỉ để train/đo). Mọi dataset và notebook để **private**.

**Ai bấm chạy:**
- Nếu máy có `kaggle` CLI và credential cho tài khoản nào (mỗi tài khoản một thư mục cấu hình riêng ngoài repo, chọn bằng biến `KAGGLE_CONFIG_DIR`): Codex tự upload, chạy, theo dõi, tải kết quả cho các tài khoản đó.
- Tài khoản chưa có credential: Codex chuẩn bị đủ job, ghi vào HANDOFF mục "Việc người dùng làm" (job nào, tài khoản nào, README ở đâu), rồi **tiếp tục việc khác**, không chờ.

**Phân công gợi ý (chỉnh theo nhu cầu thật, ghi trong `ACCOUNTS.md`):**

| Tài khoản | Job |
|---|---|
| acc1 | T9: latency CUDA + parity của cấu hình tốt nhất hiện tại |
| acc2 | T6-K: LoRA chính trên checkpoint HF gốc (Transformers + PEFT), adapter dùng được cho CUDA |
| acc3 | T6-K biến thể: LR hoặc số layer khác, chạy song song với acc2 |
| acc4 | Đánh giá adapter trên dev-A (gold rồi audio) bằng backend Transformers |
| acc5 | Chạy thử bundle cuối từ đầu đến cuối (audio → prediction, offline, watchdog) |
| acc6 | Dự phòng: chạy tiếp khi tài khoản khác hết quota, hoặc thêm một biến thể train |

**Lưu ý kỹ thuật:**
- Kiểm loại GPU được cấp (T4, P100, 2×T4…) và hỗ trợ bf16 trước khi train. Không có bf16 thì dùng fp16 hoặc QLoRA, ghi rõ.
- Phiên Kaggle có giới hạn thời gian, mỗi tài khoản có quota GPU theo tuần (kiểm giới hạn hiện hành, không đoán). Lưu checkpoint adapter thường xuyên, resume được kể cả khi chuyển sang tài khoản khác.
- Kết quả từ Kaggle dùng cùng luật mục 2.2, cùng journal như run trên Mac, ghi rõ `"platform":"kaggle","gpu":"..."`.


---

### T0. Dọn chỉ thị và áp luật v4 (không tốn model)

1. Kiểm `git status`, nhánh `codex/lifemate-autopilot`, đồng bộ với remote. Kiểm không có job model nào đang chạy (`scripts/job_status.py`).
2. Lưu prompt này vào `research/lifemate/codex-mega-prompt-v4.md`.
3. **Viết lại `AGENTS.md`** (≤ 60 dòng, câu đầy đủ, dễ đọc): nguồn chỉ thị duy nhất là v4; tóm tắt mục 1, mục 2.2, hàng đợi mục 3.0, quy tắc HANDOFF mục 4. Xóa mọi nhắc tới orchestrator, GOAL, worker, RUN.txt, automation 30 phút. Không xóa thư mục `.codex-orchestrator*` hay `tools/codex-orchestrator`, chỉ ghi "không dùng".
4. Nếu automation 30 phút còn tồn tại thì tắt. Không tạo lịch hay heartbeat mới.
5. Thêm luật v4 vào `scripts/check_gates.py` + test (mục 2.2). Áp quyết định mục 2.3: đổi mặc định CLI sang native + test.
6. Chạy lại cổng v4 trên các run đã có (E1, E2n, E3n, L1) bằng metrics sẵn có, không chạy model. Ghi `research/lifemate/v4-regate.json`. Lưu ý: E3n (29,91, delta +0,82, CI [0; 1,84]) có thể vẫn bị bỏ theo v4; tuân theo kết quả.
7. Viết lại `research/lifemate/HANDOFF.md` theo mẫu mục 4.
8. Test toàn bộ + Ruff, commit, push. Cập nhật mô tả draft PR #7.

### T1. Chốt G3 (dữ liệu training, CPU)

HANDOFF ghi G3 còn thiếu bước cuối. Dữ liệu đã có: bundle `outputs/p4-g3-bundle-01` (train 3.567 ví dụ, heldout 187), cap 8.072 token, loss exclusive-end có test.
1. Kiểm hash bundle còn khớp. Không tạo lại ASR hay export nếu provenance còn khớp.
2. Kiểm render khớp **cấu hình tốt nhất sau T0** (C1, flags tắt). Nếu khác, render lại (CPU).
3. Ghi `research/lifemate/p4-g3.json`: số ví dụ giữ/bỏ theo nguồn gold/ASR, thống kê token, kết quả leakage audit, overlap metadata với dev/validation. Đánh dấu G3 đạt nếu mọi kiểm tra qua.
4. Journal, HANDOFF, commit.

### T2. G2: audio trên dev-A (job model)

Control audio (baseline) đã chạy xong đủ 152 mẫu (`outputs/g2-control-dev-a-audio-01.*`) nhưng **chưa chấm**.
1. Chấm control audio. Không chạy lại.
2. **E7:** C1 với audio live trên cùng 152 ID, cùng cấu hình ASR (Qwen3-ASR-0.6B 8-bit), thời gian ASR tính trong 30 s. Lệnh có sẵn trong `research/lifemate/g2-audio-plan-01.json`, đổi controller theo v4 nếu cần.
3. **E8:** `scripts/asr_slot_audit.py` trên dev-A: tỷ lệ slot `asr-lost` và `gold-absent` theo loại slot (số, tiền, ngày giờ, tên).
4. **E11 (chỉ khi E8 cho thấy số/tiền/ngày là nhóm mất lớn nhất):** chuẩn hóa tất định sau ASR (số chữ tiếng Việt → chữ số, đơn vị tiền, ngày giờ). Không model phụ. Test bằng câu tự viết. Chạy audio dev-A, so với E7 theo luật 2.2.
5. **G2 đạt** khi: cấu hình tốt nhất hơn control audio theo luật 2.2.1; ghi tỷ lệ điểm audio/gold (mục tiêu ≥ 60%, thấp hơn thì ghi ASR là nút thắt).

### T3. Phân tích lỗi C1 (CPU, làm trong lúc T2 chạy)

Chạy `scripts/diagnose_runs.py` trên C1 dev-A gold và E7 audio. Ghi top 5 nhóm lỗi theo số điểm mất, kèm số mẫu. Đây là đầu vào chọn thứ tự T8. Không đọc dev-B hay validation.

### T4. Latency L3, L4 (job model, dev-A gold, mỗi cái so riêng với C1)

1. **L3 — chặn lặp:** khi model gọi lại đúng call (tên + argument) đã thực thi trong mẫu, không thực thi, trả `ok:false` kèm lý do ngắn. Đếm số lần kích hoạt.
2. **L4 — dừng mềm theo thời gian:** khi thời gian còn lại của mẫu < X giây (chọn X từ phân bố thời gian một lượt trong trace C1, ghi cách chọn), nhắc model kết thúc ngay bằng câu trả lời không gọi tool. Không xóa call đã thực thi.
3. Mỗi cái: test, smoke 10, full 152, luật 2.2.3. Nếu cả hai được giữ, chạy thêm một lượt kết hợp L3+L4 so với cái tốt hơn.

### T5. LoRA smoke (job model)

Điều kiện: T1 xong. Trainer đã có (`scripts/completion_trainer.py`, `completion_loss.py`, `training_checkpoint.py`), kế hoạch tĩnh `p5-lora-static-plan-01.json`: rank 16, scale 2,0 (alpha 32 / rank 16), dropout 0,05, 124 module trên 16 layer cuối, 16.232.448 tham số adapter.
1. Viết phần runner thật còn thiếu nếu có, kèm test.
2. Base: thử **bf16** trước (adapter dùng được trên CUDA). Nếu hết bộ nhớ, dùng 4-bit để lấy tín hiệu, ghi rõ adapter đó không dùng trực tiếp cho bản nộp và phải train lại bf16 (trên Kaggle hoặc Mac) trước khi nộp.
3. 50 bước: đo giây/bước, token/s, bộ nhớ đỉnh, loss có giảm không. Ghi số thật.
4. Tính thời gian 1 epoch. Nếu quá dài so với lợi ích (ví dụ > 10 giờ), chuyển phần train chính sang Kaggle (T6-K) và để Mac tiếp tục hàng đợi inference, ghi lý do.

### T6. LoRA train (Mac, hoặc T6-K trên Kaggle)

- 1 epoch, LR 1e-4, warmup 5%, cosine, batch 1, grad accum 8, max seq 8.072, loss chỉ trên completion.
- Eval loss trên heldout và lưu adapter mỗi 100 bước. Resume được. Dừng sớm khi eval loss không giảm 3 lần liên tiếp.
- Trong lúc train trên Mac: chỉ làm việc CPU (chuẩn bị job Kaggle, T3, code cho T8). Không chạy inference song song trên Mac.
- Song song, chuẩn bị **T6-K** (mục 3.1) để có adapter train trên checkpoint HF gốc, dùng được cho bundle CUDA. Nếu adapter Mac là 4-bit thì T6-K là bắt buộc trước khi đưa adapter vào bundle.

### T7. G4: đánh giá adapter (job model)

Cùng controller và flags với cấu hình tốt nhất, chỉ thay model bằng base + adapter.
1. Dev-A gold, rồi dev-A audio. So với cấu hình tốt nhất không fine-tune theo luật 2.2.1.
2. Kiểm thêm: `ask_plus_action` không giảm; `dev-A-rare` không giảm (chống học thuộc tool train); tổng tham số có adapter < 5B/6B (đếm tensor thật).
3. Nếu qua cả hai: xác nhận **dev-B audio** (lần dùng 3/6) cho cặp không-fine-tune và fine-tune, cùng chiều và ≥ +3 điểm.
4. Không qua: chỉnh tối đa 3 lần (LR, số layer, tỷ lệ ví dụ ASR), mỗi lần train lại (dùng nhiều tài khoản Kaggle để thử song song nếu có). Vẫn không qua thì giữ bản không fine-tune.

### T8. Vòng cải thiện controller (job model, lấp chỗ trống)

Code E9, E10 đã có và có test (bị bỏ qua trước đây do plateau v3). Plateau v3 không còn áp dụng ở v4. Chạy theo thứ tự, ưu tiên theo T3 nếu T3 chỉ ra khác:

| ID | Thay đổi | Lý do |
|---|---|---|
| E9 | Sửa quy tắc ask (ask đặt cuối, chỉ khi thiếu argument `required` không suy ra được) | `meta` recall 0/21, `ask_only` 0 điểm |
| E10 | Chuẩn hóa argument tất định theo schema (ép kiểu, khớp enum) | Lỗi argument |
| E5 | 2–3 trajectory few-shot **từ train**, chọn theo app trùng `installed_apps`, giới hạn token | Thiếu ví dụ |
| E6 | Qwen3-4B-Instruct-2507 với controller native (xác minh template trước) | Model khác trong danh sách |

Mỗi vòng: test, smoke 10, full 152 dev-A gold, luật 2.2.1. Cái được giữ thành cấu hình tốt nhất mới. Sau đó chọn vòng tiếp từ taxonomy. Không giới hạn số vòng: còn nhóm lỗi lớn và còn giả thuyết hợp lý thì còn chạy. Chỉ dừng nhánh này khi 5 vòng liên tiếp bị bỏ. **Nếu một vòng được giữ sau khi đã train adapter:** render lại dữ liệu theo cấu hình mới và train lại (ưu tiên trên Kaggle), rồi đánh giá lại theo T7.

### T9. CUDA latency và parity

Bundle `outputs/cuda-latency-c1-06` và `docs/kaggle-latency.md` đã có cho C1.
1. Nếu cấu hình tốt nhất đã đổi (L3/L4, E9…, adapter), tạo bundle mới, không ghi đè bundle cũ.
2. Đóng gói thành job `kaggle/jobs/t9-latency-<cấu hình>/` theo mục 3.1 (tài khoản acc1). Đo: loại GPU, P50/P95, timeout, bộ nhớ đỉnh, parity 10 mẫu với MLX. Có credential thì tự chạy, không thì giao người dùng và làm việc khác.
3. Kết quả CUDA (nếu có) quyết định đạt/không theo luật 2.2.2. Không đạt thì chọn cấu hình nhanh hơn trong các cấu hình đã đo (ví dụ có L3/L4, không few-shot) và ghi đánh đổi điểm.
4. Đo lại mỗi khi cấu hình tốt nhất đổi.

### T10. Validation (khi ứng viên đã có số CUDA)

1. Chọn tối đa 2 ứng viên (ví dụ tốt nhất có fine-tune và tốt nhất không fine-tune). Mỗi ứng viên chạy **một lần** validation audio. Ghi journal trước khi chạy. Không chỉnh gì sau khi xem kết quả.
2. Chọn ứng viên cuối theo validation, kiểm không kém trên dev-B nếu đã có số dev-B.

### T11. Bundle Kaggle cuối (mục tiêu chính)

Một job `kaggle/jobs/final-<cấu hình>/` mà người dùng chỉ cần upload và bấm chạy:
- Chạy offline sau bước cài đặt: ASR + LLM (+ adapter) từ checkpoint HF gốc đúng revision trong `configs/models.json`, nhận thư mục audio/đầu vào theo định dạng đề, ghi prediction theo định dạng nộp.
- Watchdog cứng 30 s mỗi mẫu: hết giờ thì ghi kết quả đã có, không treo cả lượt.
- Tự kiểm khi chạy: đếm tensor thật < 5B (LLM) / < 6B (tổng), in loại GPU, P50/P95, số timeout.
- README tiếng Việt ≤ 10 bước. Chạy thử trọn vẹn trên một tài khoản (acc5) với dev-A audio trước khi coi là xong.
- `docs/submission-checklist.md`: Docker theo hướng dẫn BTC nếu có, scorer chính thức nếu có, luật portal. Việc chỉ người dùng làm được (nộp portal, tải file BTC) ghi rõ.
- Mỗi khi cấu hình tốt nhất đổi, build bundle mới (không ghi đè bản cũ) và ghi bản nào là bản khuyến nghị.

### T12. Báo cáo cuối

Ghi đè `research/lifemate/autopilot-report.md` (tiếng Việt, dễ đọc, câu đầy đủ):
1. Bảng mọi thí nghiệm từ journal, gồm kết quả âm.
2. Luật v4 và kết quả chạy lại cổng.
3. Cấu hình cuối: controller, flags, model, adapter, tổng tham số, latency M3 và CUDA, bộ nhớ.
4. Điểm dev-A gold/audio, dev-B, validation. Số lần dùng dev-B và validation.
5. Việc người dùng cần làm để nộp, theo thứ tự.
6. Rủi ro và giả thuyết chưa kiểm chứng.

Cập nhật mô tả draft PR #7. Không merge. Gửi tóm tắt ≤ 15 dòng trong chat. Sau đó quay lại T8 và tiếp tục cải thiện (mục 0); cập nhật báo cáo mỗi khi có bundle mới.

---

## 4. HANDOFF và context

Codex có thể nén context bất cứ lúc nào. Để phiên sau làm tiếp được:

- Sau **mỗi task hoặc mỗi job model xong**, ghi đè `research/lifemate/HANDOFF.md`, cập nhật `outputs/autopilot-state.json` (qua `scripts/autopilot_state.py`), commit, push.
- HANDOFF ≤ 80 dòng, **tiếng Việt có dấu cách bình thường, câu đầy đủ**, không viết dính chữ. Mẫu:

```
# HANDOFF — <thời gian VN>, commit <sha>
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
## Cấu hình tốt nhất (controller, flags, model, adapter; điểm dev-A gold/audio)
## Task đã xong (mỗi task một dòng, kèm kết quả chính)
## Task kế tiếp và hàng đợi job
## Ngân sách (dev-B x/6, validation y/2)
## Job Kaggle (job, tài khoản, trạng thái)
## Đã bỏ qua vì bị cấm (mục 1.2)
## Việc người dùng làm sau
```

- Sau khi context được nén, việc đầu tiên: đọc `AGENTS.md`, `HANDOFF.md`, `outputs/autopilot-state.json`, rồi kiểm job đang chạy trước khi làm gì khác.
- Tiết kiệm context: script chẩn đoán in ≤ 40 dòng, chi tiết ghi file. Log chỉ `tail -n 5`. Không in transcript, trace hay argument nguyên văn, trừ khi đang soi đúng một mẫu train hoặc dev-A.
- Không cần tự cấu hình cơ chế nén. Dùng cơ chế sẵn có của Codex.

## 5. Commit

- Trước mỗi commit có code: `python -m unittest discover -s tests` (với `LIFEMATE_DATA_ROOT` đã đặt) và `ruff check .` + `ruff format --check .`. Đỏ thì không commit code, chỉ commit HANDOFF ghi lỗi.
- Không commit dữ liệu, audio, weights, transcript, trace thô. Chỉ `research/lifemate/experiments.jsonl` là ngoại lệ đã có.
- Commit message ngắn, tiếng Anh hoặc tiếng Việt, nói việc đã làm và kết quả.
