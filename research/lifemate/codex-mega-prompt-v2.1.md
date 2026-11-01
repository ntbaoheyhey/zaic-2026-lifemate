# LifeMate — Mega prompt v2.1 cho Codex (chế độ tự chạy)

> Soạn ngày 01/11/2026, dựa trên static review gói bàn giao snapshot `62b0f217ceebe40e0538312adb403defbffe8c45` (branch `codex/lifemate-baseline`, PR #5).
> Người review không chạy code, không đọc trace, không mở được repo private và chưa đọc được trang đề trên portal. Mọi chẩn đoán ở mục 3 là suy luận từ mã nguồn và bảng số đã báo cáo, Codex phải đo lại trước khi coi là đúng.

---

## 0. Cách dùng prompt này

Bạn là Codex, làm việc **tự động và liên tục** trong repo `ntbaoheyhey/zaic-2026-lifemate` trên Mac M3 Pro 36 GB của nhóm. Máy luôn sẵn sàng, bạn được phép chạy job dài (vài giờ) ở chế độ nền. Không cần chờ người duyệt giữa các bước, trừ các trường hợp ở mục 1.3.

Vòng việc của bạn:

```
đọc trạng thái → chọn bước tiếp theo → làm → test → chấm điểm → so với cổng (gate)
   → đạt: ghi lại, sang bước sau
   → chưa đạt: phân tích lỗi, sửa, làm lại (trong giới hạn lặp)
→ cập nhật handoff + commit → lặp lại
```

Bạn dừng hẳn khi: (a) qua hết các cổng tới G5, hoặc (b) gặp điều kiện dừng ở mục 6.4, hoặc (c) gặp việc cần người quyết ở mục 1.3. Khi dừng, viết báo cáo cuối (mục 10).

**Việc đầu tiên trong phiên đầu:** làm mục 2 (thiết lập AGENTS.md, handoff, checkpoint) trước mọi thay đổi code khác.

---

## 1. Luật không được vi phạm

### 1.1. Dữ liệu và luật thi

1. Không đưa `label`, `final_state` hay bất kỳ file nào trong `*_environment/` vào input của agent. Evaluator được đọc state train chỉ để chấm.
2. Few-shot, trajectory và dữ liệu training **chỉ** lấy từ partition `train` của `outputs/splits.json`. Không lấy từ dev/validation/public.
3. **Validation (232 mẫu) bị khóa** cho tới cổng G5. Chỉ chạy validation đúng một lần cho mỗi ứng viên cuối (tối đa 2 ứng viên), ghi lại mọi lần dùng.
4. Một ToolEnv cho mỗi mẫu inference. Không tạo nhiều ToolEnv để thử nhiều phương án trong cùng một mẫu. Không gán nhãn public/private bằng người hay model. Không dùng API ngoài lúc inference.
5. Ngân sách tham số: LLM < 5B, tổng mọi model lúc inference < 6B (Qwen3.5-4B + Qwen3-ASR-0.6B hiện khai báo 5.597.873.664). Mọi model phụ, adapter phải cộng vào và kiểm bằng `declared_budget` cộng một lần đếm tensor thật.
6. Model/dữ liệu ngoài phải phát hành trước 26/10/2026 và có licence phù hợp. Không thêm model mới ngoài thí nghiệm E6.

### 1.2. Kỷ luật thí nghiệm

1. Mỗi thí nghiệm thay **một yếu tố**, chạy cùng tập ID với control. Giữ `--controller baseline` làm mặc định của CLI cho tới khi một biến thể qua cổng.
2. Không ghi đè output cũ. Mỗi lượt chạy có tên mới và `run.json` đầy đủ.
3. Flag mới phải có code và test trước khi dùng trong lệnh chạy.
4. **Chống overfit dev khi lặp tự động:**
   - Chia dev thành **dev-A** (dùng để lặp, khoảng 150 mẫu) và **dev-B** (chỉ để xác nhận tại cổng, khoảng 80 mẫu), xem mục 5.1.
   - Mỗi lần dùng dev-B phải ghi vào `experiments.jsonl` với `"partition":"dev-B"`. Tối đa 6 lần dùng dev-B trong toàn bộ chương trình.
   - Không viết quy tắc prompt/controller nhắc tên app, tên tool, ID hay nội dung cụ thể của mẫu dev. Thêm test tự động `tests/test_no_dev_leak.py`: nạp tên tool trong catalog train và public, đảm bảo SYSTEM prompt của mọi controller không chứa tên nào ngoài `sys.ask_missing_info`.
   - Thay đổi phải được giải thích bằng một nhóm lỗi (taxonomy), không phải bằng một mẫu.
5. Báo cáo luôn tách **đã đo**, **suy luận từ code**, **giả thuyết**, **chưa biết**. Không bịa số.

### 1.3. Việc phải dừng lại hỏi người

- Đổi luật thi đã ghi nhận, hoặc phát hiện luật trên portal khác với mục 1.1.
- Muốn dùng validation ngoài quy định ở 1.1.3, hoặc muốn dùng dev-B quá 6 lần.
- Muốn thêm model hay dataset ngoài chưa có trong `configs/models.json`.
- Muốn merge vào `codex/lifemate-baseline` hoặc `main`, hay force-push.
- Muốn chi tiền hoặc dùng dịch vụ trả phí.

Khi cần hỏi: ghi câu hỏi vào mục "Cần người quyết" trong `HANDOFF.md`, commit, rồi tiếp tục các việc độc lập khác nếu có.

---

## 2. Bộ nhớ ngoài: AGENTS.md, handoff, checkpoint, resume (làm đầu tiên)

Mục tiêu: bất cứ lúc nào phiên bị ngắt, context bị nén hay máy khởi động lại, một phiên Codex mới chỉ cần đọc hai file là làm tiếp được, không mất kết quả và không chạy trùng job.

### 2.1. `AGENTS.md` ở gốc repo

Codex tự đọc file này khi bắt đầu phiên. Nội dung (≤ 80 dòng):
- Tóm tắt mục 1 (luật) dạng gạch đầu dòng.
- Câu: "Trước khi làm gì, đọc `research/lifemate/HANDOFF.md` và `outputs/autopilot-state.json`. Kiểm tra job nền còn chạy không trước khi khởi chạy job mới."
- Quy tắc tiết kiệm context ở mục 2.6.
- Đường dẫn tới prompt này: lưu bản sao prompt vào `research/lifemate/codex-mega-prompt-v2.1.md` và commit.

### 2.2. `research/lifemate/HANDOFF.md` (ghi đè sau mỗi bước, ≤ 150 dòng)

Mẫu cố định:

```
# HANDOFF — cập nhật <thời gian UTC+7>, commit <sha>
## Giai đoạn và cổng hiện tại
## Cấu hình tốt nhất hiện tại (controller, flags, model, điểm dev-A gold/audio)
## Job đang chạy (PID, lệnh, log, output, bắt đầu lúc, ước tính xong)
## Bước vừa xong (kết quả 3–5 dòng, đường dẫn metrics)
## Bước tiếp theo (cụ thể, lệnh dự định)
## Giả thuyết đang mở và bằng chứng
## Lỗi đã gặp và cách xử lý
## Cần người quyết
## Số lần đã dùng dev-B / validation
```

### 2.3. `outputs/autopilot-state.json` (máy đọc được)

```json
{
  "phase": "P1",
  "gate_passed": ["G0"],
  "iteration": {"P2": 3},
  "best": {"controller": "...", "flags": [], "model": "...", "dev_a_gold": null, "dev_a_audio": null},
  "running_jobs": [{"pid": 0, "cmd": "...", "log": "...", "output": "...", "started": "..."}],
  "dev_b_uses": 0,
  "validation_uses": 0,
  "last_update": "..."
}
```

Cập nhật bằng một hàm nhỏ trong `scripts/autopilot_state.py` (file mới, có test), ghi file tạm rồi `os.replace` để không hỏng file khi bị ngắt.

### 2.4. `research/lifemate/experiments.jsonl` (append-only)

Một dòng cho mỗi lượt chạy: id thí nghiệm, giả thuyết, yếu tố thay đổi, control, partition, gold/audio, commit, đường dẫn output/metrics, điểm, CI, quyết định giữ/bỏ, lý do. Không bao giờ xóa dòng, kể cả kết quả âm.

### 2.5. Resume và job nền

- Thêm flag `--resume` cho `infer` (flag mới, chưa có). Hành vi: chỉ chạy tiếp khi `run.json` có cùng config, cùng `source_sha256`, cùng `dataset_sha256`. Đọc output hiện có, bỏ dòng cuối nếu không parse được, bỏ qua các ID đã có cả prediction lẫn trace, append phần còn lại. Ghi `resumed_at` vào `run.json`. Nếu config khác thì báo lỗi, không tự resume. Mỗi mẫu dùng ToolEnv mới nên bỏ qua mẫu đã xong là an toàn. Test: tạo output dở với dòng cuối hỏng, resume ra đúng tập ID, không trùng.
- Job dài chạy nền: `nohup <lệnh> > outputs/logs/<run>.log 2>&1 &`, ghi PID vào `autopilot-state.json`. Trước khi khởi chạy job mới, kiểm tra PID cũ (`ps -p`). Không chạy hai job dùng model cùng lúc trên Mac (tranh bộ nhớ và làm sai timing).
- Theo dõi job bằng `tail -n 5` log và đếm dòng output, không đọc toàn bộ log.
- `--limit` không dùng cho dev-A/dev-B. Dùng manifest con (mục 5.1).

### 2.6. Tiết kiệm context (bắt buộc)

- Không `cat` file lớn. Dùng `head`, `tail -n`, `wc -l`, `jq` với bộ lọc, hoặc script tóm tắt. Mọi script chẩn đoán in ra **tối đa 40 dòng**, chi tiết ghi vào file.
- Không in transcript, argument hay trace nguyên văn ra terminal trừ khi đang soi đúng 1 mẫu, và chỉ in phần cần.
- Output tiến độ của `infer` chuyển vào log, không để tràn terminal.
- Sau mỗi bước hoàn tất: cập nhật HANDOFF, commit, rồi coi đó là điểm có thể nén context. Nếu context đã dài, nén (lệnh `/compact` của Codex CLI) **sau khi** HANDOFF đã ghi. Sau khi nén, việc đầu tiên là đọc lại `AGENTS.md` và `HANDOFF.md`.
- Nếu phiên bản Codex CLI đang dùng có cấu hình tự nén context (ví dụ một khóa kiểu `model_auto_compact_token_limit` trong `~/.codex/config.toml`), hãy kiểm tra tài liệu của **đúng phiên bản đang cài** và bật ở khoảng 70% cửa sổ context. Nếu không tìm thấy khóa này trong tài liệu, không tự đặt tên khóa, chỉ dựa vào cách nén thủ công ở trên. Ghi lại cấu hình đã dùng trong HANDOFF.
- Mỗi lần chỉ giữ một nhiệm vụ trong đầu. Việc phụ phát hiện giữa chừng ghi vào HANDOFF mục "Bước tiếp theo", không làm ngay.

### 2.7. Commit và đẩy

- Làm trên nhánh `codex/lifemate-autopilot` tách từ `codex/lifemate-baseline`. Mở **một** draft PR vào `codex/lifemate-baseline` ngay sau commit đầu, cập nhật mô tả PR khi qua mỗi cổng.
- Commit sau mỗi bước hoàn tất: code, test, `HANDOFF.md`, `experiments.jsonl`, báo cáo aggregate. Không commit dataset, audio, model, trace thô, transcript (giữ gitignore hiện có).
- Trước mỗi commit: `python -m unittest discover -s tests`, Ruff lint/format. Test đỏ thì không commit code (chỉ commit HANDOFF ghi lỗi).

### 2.8. Xử lý lỗi

- Lỗi khi chạy: ghi vào HANDOFF (lệnh, 20 dòng cuối log, giả thuyết nguyên nhân), sửa, viết test tái hiện nếu là bug code, chạy lại bằng `--resume`.
- Cùng một lỗi thất bại 3 lần liên tiếp: ghi blocker vào HANDOFF, chuyển sang việc độc lập khác, quay lại sau.
- Hết bộ nhớ (OOM) hay máy treo: giảm tải theo thứ tự (đóng job khác, giảm batch, giảm sequence length), không đổi phương pháp thí nghiệm để "né" lỗi mà không ghi lại.

---

## 3. Chẩn đoán từ static review (để kiểm chứng)

**D1. Agent gần như không giải được task có hành động, kể cả với transcript gold. ASR chưa phải nút thắt chính.** (Tin cậy cao.) Control gold: 6 correct, 7 call_mismatch, điểm 12/100 = 6/50, tức 7 mẫu state đúng nhưng call sai đóng góp gần 0. V3 gold: 7 correct, 16,67/100 = 8,33/50. Control audio: 2 correct, 6,67/100. Nhiều "state đúng" có thể là mẫu gold không đổi state (rỗng, chỉ read, chỉ ask) mà agent không ghi gì. Cần đo baseline "không gọi tool".

**D2. Giao thức tool-use lệch checkpoint.** (Trung bình đến cao.) Tool spec nằm trong system prompt dạng JSON, model phải xuất JSON tự chế, kết quả tool vào role `user`, tool call lịch sử nối thành text trong `assistant`. `apply_chat_template` không nhận `tools=`. Model card Qwen3.5-4B khuyến nghị parser `qwen3_coder` cho vLLM/SGLang, tức định dạng gọi tool gốc khác JSON tự chế. Trace đã thấy model sao chép format history, tự sinh tool_results, parser báo Extra data. **Phải đọc `chat_template.jinja`/`tokenizer_config.json` trong thư mục checkpoint local để xác minh định dạng, không đoán.**

**D3. `ask_missing_info` là nút thoát chung.** (Trung bình.) Cả hai controller `break` ngay sau ask. 157/217 mẫu train có ask kèm call khác.

**D4. `done` ở bước 0 không được kiểm tra.** (Trung bình.) Done chiếm 31–43/50 stop reason. Chỉ khoảng 7% train gold rỗng. Ba mẫu audio v3 giảm đều "done ngay, không call".

**D5. 50 mẫu quá ít để chọn controller.** (Cao.) Các chênh lệch 2–3 mẫu nằm trong nhiễu. Gold mode khoảng 9 s/mẫu trên M3 (median đã đo), nên 150 mẫu dev-A mất khoảng 25–30 phút (ước lượng, phải đo).

**D6. F1 tính cả read.** (Trung bình.) 1.599/3.541 gold call là read, nên chính sách đọc ảnh hưởng mạnh điểm khi state đúng.

**D7. `max_tokens=256` có thể cắt output.** (Thấp, chưa có số.) Trace chưa ghi `finish_reason`.

**D8. Prefix cache MLX cho model hybrid chưa có parity test trên dữ liệu thật.** (Thấp, nhưng nếu sai thì mọi số đo đều nhiễu.)

**D9. Lỗi nhỏ trong code:**
- `agent.py`: parse lỗi thì reply của model không được thêm vào messages, tạo hai message `user` liên tiếp.
- `agent.py`: plain text kết thúc ngay cả khi chưa có call nào (`final_text`). V4 audio có 12 lần.
- `agent.py`: ngân sách call so với `max_steps`, trộn số lượt model với số call.
- `evaluate.call_matches`: so list bằng `json.dumps`, nên khác thứ tự là sai. Cần xác minh scorer chính thức.
- `TransformersBackend`: `skip_special_tokens=True` có thể xóa thẻ tool call nếu chuyển sang định dạng native.
- Trace thiếu `finish_reason`, số token sinh ra, thời gian prefill/generate.

---

## 4. Lộ trình theo giai đoạn và cổng

| Giai đoạn | Nội dung | Cổng ra |
|---|---|---|
| P0 | Hạ tầng: mục 2, log trace đầy đủ, parity cache, dev-A/dev-B, công cụ chẩn đoán | G0 |
| P1 | Chẩn đoán không tốn inference (E0) | Không có cổng, chỉ là đầu vào cho P2 |
| P2 | Vòng lặp controller/prompt trên gold (E1–E6) | G1 |
| P3 | Kiểm chứng audio và ASR (E7, E8) | G2 |
| P4 | Chuẩn bị dữ liệu training | G3 |
| P5 | Fine-tune LoRA trên Mac (smoke rồi chạy thật) | G4 |
| P6 | Fine-tune lớn trên Kaggle (chỉ khi G4 cho thấy cần) | G4 |
| P7 | Chốt ứng viên, validation, đường CUDA | G5 |

Không nhảy giai đoạn. P4 có thể làm song song khi job P2/P3 chạy nền, vì nó không dùng model.

---

## 5. Hạ tầng đo lường (P0)

### 5.1. Chia dev-A / dev-B

Tạo `scripts/make_dev_ab.py` (file mới): đọc `outputs/splits.json`, giữ nguyên file này. Lấy 232 ID dev. 75 ID đầu (đã được đọc lỗi trước đây) luôn thuộc dev-A. Trong 157 ID còn lại, chọn 80 ID cho dev-B bằng thứ tự `sha256("devB:2026:" + id)`, phân tầng theo nhóm empty/ask/action như `build_manifest`. Phần còn lại thuộc dev-A. Ghi `outputs/dev-ab.json` cùng định dạng manifest (`partitions: {"dev-A": [...], "dev-B": [...]}`, có `dataset_sha256`), để dùng với `--manifest outputs/dev-ab.json --partition dev-A`. Sửa `choices` của `--partition` để nhận hai tên này. Test: hai tập rời nhau, hợp lại đúng 232, ổn định khi chạy lại.

### 5.2. Log trace đầy đủ

Thêm vào mỗi event của cả hai controller: `finish_reason`, `generated_tokens`, `prefill_seconds`, `generate_seconds`, số call đã thực thi khi dừng. `baseline_agent.py` chỉ được thêm log, không đổi prompt/parse/điều kiện dừng. Ghi SHA trước và sau.

### 5.3. Parity cache

Flag mới `--no-prefix-cache` (gọi `start_sample()` trước mỗi `complete`). `scripts/cache_parity.py`: 10 mẫu dev-A, gold, so `model_output` từng step giữa có cache và không cache. Greedy nên phải trùng tuyệt đối. Khác thì dừng P2 cho tới khi sửa.

### 5.4. Công cụ chẩn đoán `scripts/diagnose_runs.py`

In tối đa 40 dòng, chi tiết ghi file. Tính:
1. **Baseline không làm gì**: `tool_calls=[]`, `state_hash` lấy từ `ToolEnv(...).get_state_hash()` ngay sau khi mở env. Chấm bằng `evaluate_train`. Không lấy hash từ nhãn.
2. Loại gold của từng mẫu: `empty`, `ask_only`, `read_only`, `has_write`, `ask_plus_action`. Điểm và state đúng của mỗi run theo từng loại.
3. Số mẫu kết thúc ở step 0 với 0 call, theo loại gold và có history hay không.
4. Recall theo loại call: read, write, meta.
5. Với `call_mismatch`: số call dự đoán, số gold, số match, thừa optional arg, sai tên tool.
6. Phân bố `validation_error` theo nhóm.
7. So cặp hai run: thắng/thua/hòa theo điểm và theo state; **paired bootstrap 1.000 lần** cho chênh lệch điểm, in CI 95%.
8. Tỷ lệ step có `finish_reason == "length"`.
9. Taxonomy lỗi tự động cho mỗi mẫu sai (dừng sớm, thiếu read, thừa read, sai tool, sai argument non-fuzzy, sai fuzzy, ask sai, lặp hành động lịch sử, timeout). Ghi vào file chi tiết để vòng lặp P2 chọn việc sửa.

Phần chỉ chạy trên partition train (được đọc nhãn để thống kê chính sách, không đưa vào prompt như đáp án):
10. Vị trí `sys.ask_missing_info` trong gold call list và loại call đi kèm.
11. Tần suất gold có read trước write dù ID đã có trong context/history.

### Cổng G0

- [ ] Toàn bộ test cũ và mới qua, Ruff sạch.
- [ ] Gold replay 100/100 trên dev-A và dev-B (bằng evaluator hiện tại).
- [ ] Parity cache trùng tuyệt đối trên 10 mẫu.
- [ ] Đã có `dev-ab.json`, `--resume`, `autopilot-state.json`, `HANDOFF.md`, `AGENTS.md`.
- [ ] **Control đã chạy lại trên dev-A gold** bằng code hiện tại (đây là control chính thức của P2; số cũ trên dev50 chỉ để tham khảo).

---

## 6. Vòng lặp controller trên gold (P2)

### 6.1. Thí nghiệm khởi đầu (theo thứ tự)

| ID | Giả thuyết | Thay đổi (flag mới) | Control |
|---|---|---|---|
| E0 | D1, D4 | Không chạy model: diagnose trên các run cũ + do-nothing | — |
| E1 | D2 | `--controller native`: tool qua `tools=` của chat template, role `tool`, history dạng `tool_calls` | baseline |
| E2 | D3 | `--ask-continues`: sau ask không dừng, cho làm nốt phần khả thi, chặn ask lặp cùng `tool_name` | winner E1 |
| E3 | D4 | `--recheck-empty-done`: kết thúc ở step 0 với 0 call thì nhắc kiểm tra lại đúng một lần | winner E2 |
| E4 | D7 | `--max-tokens 512`, chỉ khi > 3% step bị cắt | winner E3 |
| E5 | D6 | Few-shot 2–3 trajectory lấy từ **partition train**, chọn theo app trùng `installed_apps`, giới hạn token | winner trước |
| E6 | Model | Qwen3-4B-Instruct-2507 thay Qwen3.5-4B, cùng controller (parser theo template riêng) | winner trước |

Chi tiết E1 (`src/lifemate/native_agent.py`):
- Giữ nội dung quy tắc của SYSTEM prompt control, bỏ phần mô tả định dạng JSON tự chế.
- Spec tool chuyển sang dạng mà template mong đợi (ví dụ `{"type":"function","function":{...}}`), giữ `x-ref`, `x-match`, `enum`, `required` nếu template render được. In prompt đã render của một mẫu tự tạo để kiểm.
- Backend nhận thêm tham số `tools` (mặc định `None`, control không đổi).
- Parser đọc đúng định dạng tool call của template đã xác minh. Nhiều call trong một lượt: giữ observation barrier sau read và dừng khi `ok=false` hoặc `done=false`.
- Lượt assistant không có tool call là kết thúc. Output bị cắt (`finish_reason=length`) không được tính là kết thúc.
- Lỗi validate trả về như message role `tool` có `ok:false`, không thực thi.
- Chạy lại parity cache với controller native.
- Test với backend giả: prompt có tool spec và không có label; tool call lịch sử không bị thực thi lại; hai write độc lập chạy đúng thứ tự; read chặn call phụ thuộc; output không có call thì dừng; output bị cắt thì không dừng; thẻ tool call không bị mất khi decode.

### 6.2. Một vòng lặp (iteration)

1. Chọn nhóm lỗi lớn nhất từ taxonomy của cấu hình tốt nhất hiện tại trên dev-A.
2. Viết giả thuyết một câu, thay đổi một yếu tố, ghi vào HANDOFF.
3. Viết hoặc cập nhật unit test, chạy toàn bộ test.
4. Smoke 10 mẫu dev-A (để bắt lỗi crash, không để đánh giá).
5. Chạy đủ dev-A gold ở nền, có `--resume`.
6. Chạy `evaluate` + `diagnose_runs` so với cấu hình tốt nhất.
7. **Giữ** nếu: chênh lệch điểm > 0 với CI 95% bootstrap theo cặp có cận dưới > 0, **hoặc** chênh lệch ≥ +2 điểm, không giảm nhóm `empty` quá 2 mẫu, không tăng timeout, và P95 thời gian ≤ 25 s. Ngược lại thì **bỏ** (revert flag về mặc định tắt, giữ code nếu hữu ích).
8. Ghi `experiments.jsonl`, cập nhật HANDOFF và state, commit.

### 6.3. Cổng G1 (agent trên gold)

Tất cả các điều sau:
- [ ] Cấu hình tốt nhất hơn control (chạy lại ở G0) trên dev-A gold **ít nhất +10 điểm**, CI 95% theo cặp có cận dưới > 0.
- [ ] Điểm nhóm `has_write` tăng so với control.
- [ ] Hơn baseline "không làm gì" ít nhất 2 lần về điểm.
- [ ] Xác nhận trên **dev-B gold** (một lần dùng dev-B): chênh lệch so với control cùng chiều và ≥ +5 điểm.
- [ ] Timeout ≤ 2% mẫu, P95 ≤ 25 s trên M3 (chỉ là proxy, không chứng minh đạt trên A30).

### 6.4. Giới hạn lặp và điều kiện dừng P2

- Tối đa 15 vòng lặp trong P2.
- **Plateau:** 3 vòng liên tiếp đều bị "bỏ" hoặc mỗi vòng tăng < 2 điểm. Khi đó:
  - Nếu G1 đã đạt: sang P3.
  - Nếu G1 chưa đạt nhưng E1–E6 đã chạy hết: ghi rõ trong HANDOFF là controller đã bão hòa, sang P3 với cấu hình tốt nhất **và** đánh dấu P5 là ưu tiên (fine-tune là hướng tiếp theo hợp lý vì lỗi còn lại nằm ở năng lực model, không ở controller). Không tiếp tục chỉnh prompt vô hạn.
- Nếu control vẫn tốt nhất sau E1–E3: dừng P2, viết phân tích, đưa vào "Cần người quyết" nhưng vẫn tiếp tục P4 (chuẩn bị dữ liệu).

---

## 7. Audio và ASR (P3)

- **E7:** chạy cấu hình tốt nhất với audio live trên dev-A, so với control audio chạy lại cùng tập.
- **E8 (chẩn đoán ASR theo slot):** viết `scripts/asr_slot_audit.py` (file mới). Trên dev-A, với mỗi gold call, lấy giá trị argument non-fuzzy là chuỗi/số (tên, số lượng, tiền, ngày giờ, đơn vị) và kiểm tra giá trị đó có xuất hiện được (sau chuẩn hóa số chữ ↔ chữ số tiếng Việt cơ bản) trong transcript gold và transcript ASR không. Đếm slot mất do ASR. Không sửa transcript bằng model phụ trong vòng này.
- Nếu tỷ lệ slot mất do ASR cao và là nguồn lỗi lớn nhất (đo bằng chênh gold vs audio theo mẫu): đề xuất thử ASR khác trong "Cần người quyết", không tự tải model mới.

### Cổng G2

- [ ] Cấu hình tốt nhất hơn control audio trên dev-A, CI theo cặp có cận dưới > 0.
- [ ] Điểm audio ≥ 60% điểm gold của cùng cấu hình (nếu thấp hơn, ASR là nút thắt tiếp theo và phải ghi rõ).
- [ ] Timeout ≤ 2%, P95 ≤ 25 s (đo cả ASR history).

---

## 8. Fine-tune (P4–P6)

### 8.1. P4: dữ liệu trajectory (làm song song được)

`scripts/build_trajectories.py` (file mới):
- Chỉ đọc partition `train`. Replay gold call trên ToolEnv mới cho từng mẫu, lấy kết quả tool thật ở từng bước.
- Định dạng đúng theo **controller tốt nhất sau P2** (native nếu thắng). Nếu P2 chưa xong, viết theo kiểu có thể render lại cho cả hai định dạng.
- Input chỉ từ `make_input`. Không có `label`, `final_state` hay state ẩn trong bất kỳ message nào. Test tự động: tìm chuỗi đặc trưng của final_state trong dữ liệu xuất ra phải không thấy.
- **Tách theo bước:** mỗi lượt assistant thành một mẫu `prompt` (toàn bộ hội thoại tới trước lượt đó) + `completion` (đúng lượt assistant đó), để mask loss chỉ trên assistant mà không cần công cụ multi-turn đặc biệt. Bao gồm lượt kết thúc (không gọi tool), mẫu gold rỗng, mẫu ask kèm call khác.
- Hai biến thể input: transcript gold và transcript ASR của train (chạy `transcribe` trên partition train trước). Target giữ nguyên theo gold. **Loại** mẫu ASR khi một giá trị slot trong target không còn xuất hiện được trong transcript ASR (dùng logic E8), để không dạy model bịa số hay tên.
- Giữ lại 5% **train** (theo nhóm transcript, không phải dev) làm `train-heldout` để theo dõi loss khi train.
- Thống kê độ dài token P50/P95/max theo tokenizer của checkpoint. Không commit dữ liệu.
- Kiểm tra trùng lặp: so transcript chuẩn hóa của train-trajectory với dev-A, dev-B, validation, báo số mẫu gần trùng (ví dụ Jaccard 3-gram > 0,8) và loại khỏi training.

**Cổng G3:** test chống rò rỉ qua; thống kê token xong; số mẫu sau lọc được ghi lại; tỷ lệ gần trùng với dev/validation đã báo cáo.

### 8.2. P5: LoRA trên Mac (ưu tiên trước)

Điều kiện vào P5: G3 đạt và P2 đã đạt G1 hoặc đã plateau.

1. **Xác minh khả năng:** kiểm tra `mlx-lm` phiên bản đã cài có hỗ trợ LoRA cho kiến trúc `qwen3_5` (hybrid Gated DeltaNet + attention) không, tên các module có thể gắn LoRA. Nếu không hỗ trợ, ghi lại và chuyển sang P6.
2. **Base model:** ưu tiên base không lượng tử hóa (bf16) để adapter chuyển được sang Transformers về sau. Nếu bộ nhớ không đủ, dùng bản 4-bit chỉ để lấy tín hiệu nhanh, và ghi rõ adapter đó không dùng trực tiếp cho bản nộp.
3. **Smoke run (bắt buộc trước run thật):** 50 bước, đo tốc độ (token/s, giây/bước), đỉnh bộ nhớ, loss có giảm không. Ghi số đo thật vào HANDOFF. Không ước lượng trước.
4. **Cấu hình khởi đầu** (chỉnh theo số đo smoke, ghi mọi thay đổi):
   - Rank 16, alpha 32, dropout 0,05.
   - LoRA trên các projection attention và MLP của khoảng nửa số layer cuối (theo tên module đã xác minh).
   - Learning rate 1e-4, warmup 5%, cosine.
   - Batch 1, gradient accumulation 8.
   - Max sequence length = P95 token từ G3, trần 8.192. Mẫu dài hơn thì bỏ, đếm số bỏ.
   - Mask: chỉ tính loss trên `completion`.
   - 1 epoch, eval loss trên `train-heldout` mỗi 100 bước, lưu adapter mỗi 100 bước (có thể resume).
   - Dừng sớm khi eval loss không giảm qua 3 lần eval liên tiếp.
5. Nếu ước tính một epoch trên Mac > 12 giờ sau smoke run: cân nhắc giảm số layer LoRA hoặc chuyển P6. Ghi lý do.
6. **Đánh giá:** cùng controller, cùng flags, chỉ thay model bằng base + adapter. Chạy dev-A gold, rồi dev-A audio.

### Cổng G4 (giữ bản fine-tune)

- [ ] Hơn cấu hình tốt nhất không fine-tune trên dev-A gold **và** dev-A audio, CI theo cặp có cận dưới > 0.
- [ ] Nhóm `empty` không giảm quá 2 mẫu, nhóm `ask_plus_action` không giảm.
- [ ] Xác nhận trên dev-B (audio) cùng chiều, ≥ +3 điểm.
- [ ] Latency P95 và bộ nhớ không vượt giới hạn ở G2. Tổng tham số có adapter vẫn < 5B/6B.
- [ ] Kiểm tra trên **tập con dev-A có app hiếm trong train** (mục 9): không giảm so với không fine-tune, để chắc model không học thuộc tên tool train.

Không đạt G4 sau tối đa 3 lần chỉnh cấu hình (learning rate, số layer, tỷ lệ dữ liệu ASR) thì giữ bản không fine-tune, ghi phân tích.

### 8.3. P6: fine-tune lớn trên Kaggle (chỉ khi cần)

Vào P6 khi một trong các điều kiện sau đúng, ghi rõ lý do:
- Mac không hỗ trợ LoRA cho kiến trúc này, hoặc OOM với base bf16.
- Một epoch trên Mac > 12 giờ.
- G4 đạt với adapter 4-bit trên Mac, cần train lại trên base bf16 để có adapter dùng được với Transformers/CUDA.

Yêu cầu:
- Notebook Kaggle dùng Transformers + PEFT trên checkpoint HF gốc (đúng `base_model` và revision trong `configs/models.json`). Cùng dữ liệu G3, cùng cấu hình P5 (chỉnh theo GPU thực tế, ghi lại).
- Kiểm tra GPU được cấp và bf16/fp16 hỗ trợ trước khi train. Nếu GPU không đủ bộ nhớ cho bf16, dùng QLoRA và ghi rõ.
- Lưu checkpoint adapter thường xuyên vào `/kaggle/working` và xuất ra dataset output, vì phiên Kaggle có giới hạn thời gian. Có thể resume từ checkpoint.
- Không đưa dev/validation lên Kaggle. Chỉ đưa dữ liệu training đã lọc.
- Sau train: tải adapter về, đánh giá theo G4 trên Mac (cần chuyển sang MLX) **hoặc** đánh giá trên Kaggle với Transformers backend. Ghi rõ đã dùng đường nào.

### 8.4. Chuyển adapter giữa MLX và Transformers

- Không giả định adapter MLX dùng thẳng được với Transformers hay ngược lại.
- Quy trình phải ghi lại: base revision, tokenizer/template giống nhau, mapping tên module, lệnh fuse/convert của đúng phiên bản thư viện đã cài.
- **Parity test:** 10 mẫu dev-A gold, greedy, so output giữa hai môi trường. Ghi số step trùng và khác. Khác nhiều thì chưa được dùng bản chuyển đổi.

---

## 9. Kiểm tra tổng quát hóa

- Public có 11 app, 34 tool không có trong catalog train. Tạo tập con báo cáo `dev-A-rare`: mẫu dev-A mà app của gold call có tần suất thấp nhất trong partition train (ví dụ 20% thấp nhất). Báo điểm riêng cho tập này ở mọi cổng.
- Không hard-code tên app/tool trong prompt hay controller (test ở mục 1.2.4).
- Không sửa `outputs/splits.json`.

---

## 10. Chốt ứng viên và chuẩn bị nộp (P7)

### Cổng G5

- [ ] Chọn tối đa 2 ứng viên đã qua G2 (và G4 nếu có fine-tune). Chạy mỗi ứng viên **một lần** trên validation audio. Ghi kết quả, không chỉnh gì sau khi xem.
- [ ] Chọn ứng viên theo validation, đồng thời kiểm tra ứng viên đó cũng không kém trên dev-B.
- [ ] Đường CUDA: Transformers backend chạy được trên Kaggle GPU với cấu hình cuối, parity với MLX trên 10 mẫu, thời gian đo được (ghi rõ GPU nào, không suy ra A30).
- [ ] Checklist nộp bài trong `docs/submission-checklist.md`: hard watchdog 30 s, Docker theo guideline BTC khi có, official scorer khi có, đếm tensor thật của artifact nộp, kiểm lại luật portal và các mốc 16/11, 20/11, 23/11.

### Báo cáo cuối `research/lifemate/autopilot-report.md`

1. Bảng tất cả thí nghiệm (từ `experiments.jsonl`), có cả kết quả âm.
2. Kết quả E0 và kết quả xác minh template (D2).
3. Cổng nào đã qua, cổng nào chưa, vì sao.
4. Cấu hình cuối: controller, flags, model, adapter, tổng tham số, latency, bộ nhớ.
5. Số lần dùng dev-B và validation.
6. Các giả thuyết chưa kiểm chứng và việc nên làm tiếp, tách rõ đã đo và suy đoán.

Cập nhật mô tả draft PR với tóm tắt báo cáo. Không merge.
