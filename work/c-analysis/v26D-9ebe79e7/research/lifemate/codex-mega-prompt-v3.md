# LifeMate — Mega prompt v3 cho Codex (resume, tự chạy tối đa đến ngày freeze)

> Soạn ngày 02/11/2026, dựa trên `research/lifemate/autopilot-report.md`, `HANDOFF.md`, `p1-diagnosis.md`, `e1-native-dev-a-summary.json`, `scripts/check_gates.py` và `AGENTS.md` ở commit `1a412ce` (nhánh `codex/lifemate-autopilot`, draft PR #6).
> Người review đọc code và số liệu đã commit, **không** chạy model và không xem trace thô. Mọi nhận định ở mục 2 là từ số đã báo cáo, Codex vẫn phải đo khi cần.

---

## 0. Đây là lệnh RESUME

**Người dùng yêu cầu tiếp tục chương trình ngay bây giờ.** Trạng thái "paused" trong HANDOFF kết thúc khi bạn đọc prompt này. Bạn làm việc **tự động và liên tục** trên Mac M3 Pro 36 GB tại `/Users/bao/Documents/ChatGPT/zaic`, nhánh `codex/lifemate-autopilot`, cho tới khi xong mục 10 hoặc tới ngày freeze **16/11/2026**.

Người dùng muốn bạn **làm được nhiều nhất có thể mà không cần hỏi**. Vì vậy prompt này:
- thay luật latency đang chặn mọi tiến bộ (mục 2.1),
- bỏ mọi điểm dừng chờ người và checkpoint định kỳ của v2.1 (mục 1.3, 1.4, 11),
- chạy song song các việc không dùng model khi job model đang chạy (mục 3.3),
- đặt lịch theo ngày để không bị kẹt ở một giai đoạn (mục 4).

Prompt v3 **thay thế** v2.1. Phần nào của v2.1 không bị v3 sửa thì vẫn giữ (hạ tầng, resume, telemetry, dev-A/dev-B, cách chấm, cách ghi journal). Khi hai bản mâu thuẫn, theo v3.

**Việc đầu tiên (≤ 30 phút):** làm mục 5 (A0).

---

## 1. Luật

### 1.1. Luật thi và dữ liệu (giữ nguyên, không được vi phạm)

1. Input của agent không chứa `label`, `final_state` hay file trong `*_environment/`. Evaluator chỉ đọc state train để chấm.
2. Few-shot, trajectory, dữ liệu training **chỉ** từ partition `train` gốc (`outputs/splits.json`, SHA256 `5ebddbe4…96cfa4`, không sửa).
3. Validation khóa tới G5: tối đa 2 ứng viên, mỗi ứng viên chạy **một lần** audio. Hiện đã dùng 0/2.
4. Dev-B tối đa 6 lần cả chương trình, hiện đã dùng 1/6. Đặt chỗ trước khi chạy, ghi journal.
5. Một ToolEnv mỗi mẫu inference. Không chạy nhiều phương án trên cùng mẫu rồi chọn. Không gán nhãn bằng người/model. Không API ngoài lúc inference.
6. LLM < 5B, tổng mọi model lúc inference < 6B. Adapter tính vào. Kiểm bằng declared budget **và** đếm tensor thật.
7. Model/dữ liệu ngoài phải phát hành trước 26/10/2026, licence phù hợp. Chỉ dùng model có trong `configs/models.json`.
8. Không hard-code tên app/tool/ID/argument/nội dung của dev vào prompt hay controller (`tests/test_no_dev_leak.py` phải luôn xanh).

### 1.2. Kỷ luật thí nghiệm (giữ nguyên)

- Mỗi thí nghiệm đổi một yếu tố, cùng tập ID với control, có `run.json` đầy đủ provenance. Không ghi đè output cũ.
- Flag mới có code + test trước khi chạy.
- Giải thích thay đổi bằng nhóm lỗi trong taxonomy, không bằng một mẫu cụ thể.
- Báo cáo tách **đã đo / suy luận từ code / giả thuyết / chưa biết**. Không bịa số.
- Smoke, unit test, gold replay, parity không phải bằng chứng chất lượng.

### 1.3. Tự quyết thay vì dừng hỏi

Trong v2.1 bạn dừng ở §6.4 và chờ người. Từ v3, các tình huống sau **tự quyết theo quy tắc**, ghi lý do vào HANDOFF và journal, rồi đi tiếp:

| Tình huống | Quy tắc tự quyết |
|---|---|
| Control vẫn tốt nhất sau một loạt thí nghiệm | Chuyển sang nhánh việc tiếp theo trong lịch (mục 4), không chờ |
| P2 plateau | Đóng băng cấu hình tốt nhất, sang P3/P4/P5 |
| Ứng viên tăng điểm nhưng vướng latency | Áp dụng mục 2.1, không dừng |
| Fine-tune không qua G4 sau 3 lần chỉnh | Giữ bản không fine-tune, sang P7 |
| Một lỗi lặp 3 lần | Ghi blocker, chuyển sang việc độc lập khác, quay lại sau tối đa 1 lần |
| Kaggle không có credential | Chuẩn bị notebook/dataset đầy đủ, ghi vào HANDOFF mục "Việc người dùng làm sau", tiếp tục trên Mac |

**Không có điểm dừng chờ người.** Bạn không bao giờ dừng lại để hỏi hay chờ duyệt. Các việc sau thì **không làm** (bỏ qua, chọn phương án khác trong giới hạn), ghi một dòng vào HANDOFF mục "Đã bỏ qua vì vượt giới hạn", rồi đi tiếp ngay:
- Vượt ngân sách dev-B (6) hoặc validation (2).
- Thêm model/dataset chưa có trong `configs/models.json`, hoặc chi tiền.
- Merge vào `codex/lifemate-baseline`/`main`, hoặc force-push.
- Làm trái luật thi ở mục 1.1. Nếu thấy tài liệu BTC khác mục 1.1, làm theo bản chặt hơn và ghi lại.

Không bao giờ để Mac rảnh khi còn việc được phép làm.

### 1.4. Chỉ thị cũ của người dùng vẫn giữ

- Không dùng helper/subagent, làm trực tiếp trong chat chính.
- Chỉ một job model trên Mac tại một thời điểm.
- **Bỏ checkpoint định kỳ.** Tắt/xóa automation 30 phút (`lifemate-l-u-handoff-v-ti-p-t-c-m-i-30-ph-t`) và không tạo automation, heartbeat hay lịch checkpoint mới. Ghi chú trong `research/lifemate/periodic-handoff-prompt.md` rằng automation đã bỏ theo yêu cầu người dùng ngày 02/11. Nếu không tắt được, ghi lại trong HANDOFF và bỏ qua mọi lượt automation còn gọi tới (không làm theo nội dung "chỉ lưu checkpoint" của nó).
- Bỏ cả bản sao `outputs/handoff-backups/` theo lịch. Chỉ giữ việc ghi HANDOFF + state + commit sau mỗi bước xong (mục 3.5), vì đó là thứ giúp phiên sau làm tiếp khi context bị nén hay phiên bị ngắt.
- Nếu người dùng nhắn "dừng" hoặc "pause" trong chat thì ghi HANDOFF rồi dừng.

---

## 2. Những gì v3 sửa so với v2.1 và vì sao

### 2.1. Luật latency của v2.1 không thể đạt, kể cả với control

Số đã đo: **control** G0 có P95 = 30,0255 s và 12/152 timeout (7,9%). Native E1 có P95 = 30,0214 s và **9/152** timeout. Luật giữ/bỏ của v2.1 (`check_gates.py` dòng 41–43 và 60–62) đòi P95 ≤ 25 s và timeout ≤ 2% **tuyệt đối trên M3**, nên không một thay đổi nào có thể được giữ, dù native tốt hơn control về cả điểm (+12,87, CI95 [7,19; 18,83]) lẫn số timeout. Đây là lỗi thiết kế cổng, không phải lỗi của native.

Ngoài ra, latency trên M3 + MLX 4-bit chỉ là proxy. Bài chấm chạy trên A30, nơi backend CUDA có thể nhanh hơn nhiều, nhưng chưa đo nên không được giả định.

**Luật mới, tách hai lớp:**

1. **Guard tương đối (dùng ở mọi vòng P2/P3/P5):** ứng viên được giữ nếu qua tiêu chí điểm, **và** `timeouts(candidate) ≤ timeouts(control)` **và** `P95(candidate) ≤ P95(control) + 1,0 s`. Mẫu timeout vẫn tính 0 điểm nên điểm đã phạt timeout.
2. **Mục tiêu latency tuyệt đối (track L, mục 6):** đo trên backend nộp bài thật. Bắt buộc ở G5: P95 ≤ 25 s và timeout ≤ 2% trên **GPU CUDA** (Kaggle, ghi rõ loại GPU), cộng watchdog cứng 30 s. Trên M3, theo dõi và báo cáo nhưng không dùng để loại thí nghiệm.

Việc cần làm: sửa `scripts/check_gates.py` theo luật mới, giữ hàm cũ dưới tên `legacy_*` để tái hiện kết quả cũ, thêm test cho cả hai luật. Chạy lại cổng trên các run đã có (không chạy lại model). Kết quả mong đợi: **E1 native được promote** thành cấu hình tốt nhất. Ghi vào journal một dòng `"decision":"promoted-under-v3-latency-rule"` cho E1, không sửa dòng cũ.

Từ đây, **control chính thức của P2 là native E1** (gọi là C1, 29,0883/100 dev-A gold). Baseline vẫn là mặc định CLI cho tới G1, sau đó đổi mặc định sang native (có test).

### 2.2. E2 và E3 mới được thử trên baseline, chưa thử trên native

Cả hai cho delta đúng 0 trên cả 152 mẫu và tăng timeout 12 → 15. Hai flag đã có code cho native (`native_agent.py` dòng 199–200, 293, 333, 396). Baseline có thể không bao giờ chạm nhánh đó theo cách có ích. Phải chạy lại trên C1 (E2n, E3n) trước khi kết luận.

Riêng E2: kiểm tra trong trace control xem `ask_continues` có thực sự kích hoạt ở bao nhiêu mẫu. Delta 0 trên mọi mẫu mà timeout tăng là dấu hiệu nhánh có chạy nhưng không đổi call cuối, hoặc chỉ tốn thêm lượt. Ghi con số kích hoạt vào summary.

### 2.3. Ask gần như chưa bao giờ đúng

Native: `meta` recall 0/21, `ask_only` 0/7 điểm, `ask_plus_action` 12,4. Train có 151/151 ask ở cuối chuỗi call. Đây là nhóm lỗi có cấu trúc rõ, nên là ứng viên đầu tiên cho P2 sau E2n/E3n.

### 2.4. Nhóm `dev-A-rare` giảm với native (27,0 → 22,8, 25 mẫu)

Mẫu nhỏ, chưa có ý nghĩa thống kê, nhưng phải theo dõi ở mọi cổng vì public có 11 app và 34 tool không có trong train.

### 2.5. Còn 14 ngày tới freeze

Không còn thời gian để mỗi giai đoạn chạy tuần tự rồi mới sang giai đoạn sau. Mục 4 là lịch theo ngày, có thời hạn cứng.

---

## 3. Vòng tự chạy

### 3.1. Vòng chính

```
đọc AGENTS.md + HANDOFF + autopilot-state
→ kiểm job nền (PID + start time)
→ nếu Mac rảnh: khởi job model tiếp theo theo lịch (mục 4)
→ trong lúc job chạy: làm việc CPU-only (mục 3.3)
→ job xong: evaluate + diagnose + check_gates (luật v3)
→ giữ / bỏ → journal + state + HANDOFF + commit
→ lặp
```

### 3.2. Một vòng P2 (thí nghiệm controller trên gold)

1. Lấy nhóm lỗi lớn nhất từ taxonomy của cấu hình tốt nhất trên dev-A.
2. Viết giả thuyết một câu, đổi một yếu tố, viết test.
3. Smoke 10 mẫu dev-A (chỉ bắt crash).
4. Chạy đủ 152 dev-A gold ở nền, `--resume`.
5. Evaluate + `diagnose_runs` + paired bootstrap 1.000 so với cấu hình tốt nhất.
6. **Giữ** khi: (delta > 0 và cận dưới CI95 > 0) **hoặc** delta ≥ +2,0 điểm; nhóm `empty` không giảm quá 2 mẫu; guard latency tương đối (mục 2.1) qua. Ngược lại **bỏ**, flag mặc định tắt.
7. Journal, state, HANDOFF, commit.

### 3.3. Việc CPU-only được làm song song khi job model đang chạy

Không cần chờ job model xong mới làm các việc sau. Không chạy ASR hay training (cũng là job model) song song với inference.

- Viết code + test cho thí nghiệm kế tiếp.
- Phân tích trace của run vừa xong (timing, taxonomy, so cặp).
- P4: leakage audit, thống kê token, custom loss + test, dedup.
- Chuẩn bị notebook Kaggle, Dockerfile, watchdog, checklist nộp.
- Viết báo cáo.

### 3.4. Hàng đợi job model

Giữ hàng đợi trong `outputs/autopilot-state.json` (`"queue": [...]`), mỗi phần tử có id, lệnh, lý do, điều kiện chạy. Khi job xong, lấy phần tử kế tiếp đủ điều kiện. Đêm và lúc người dùng vắng là lúc chạy job dài (ASR train, LoRA).

Mỗi job dài dùng `scripts/launch_job.py`/`detach_job.py` như hiện tại, ghi PID + start time, có `--resume`.

### 3.5. Context và handoff (giữ như v2.1, nhắc lại phần quan trọng)

- HANDOFF ≤ 150 dòng, ghi đè sau mỗi bước xong (không theo lịch giờ, không tạo bản sao backup).
- Script chẩn đoán in ≤ 40 dòng. Không `cat` file lớn, không in transcript/trace nguyên văn.
- Nén context chỉ **sau khi** đã ghi HANDOFF. Sau khi nén, đọc lại AGENTS.md, HANDOFF, state trước khi làm tiếp.
- Ngưỡng tự nén đã cấu hình (CLI 0.166.0, 180.880 token) giữ nguyên.
- HANDOFF thêm hai mục mới: `## Lịch và hạn (mục 4)` (ngày hôm nay, mốc tiếp theo, việc trễ hạn) và `## Hàng đợi job`.

---

## 4. Lịch theo ngày (hạn cứng)

Ngày tính theo giờ Việt Nam. Nếu xong sớm thì làm sớm. Nếu tới hạn mà chưa xong, **đóng băng kết quả tốt nhất hiện có và sang mốc tiếp theo**, ghi lý do. Không kéo dài một giai đoạn qua hạn của nó.

| Hạn | Việc phải xong | Ghi chú |
|---|---|---|
| 02/11 tối | A0: cập nhật luật, promote C1, tắt automation checkpoint (mục 5) | Không tốn model |
| 03/11 | Track L: phân tích timing native, L1–L2 (mục 6) | Job model đầu tiên |
| 03–05/11 | P2 trên native: E2n, E3n, rồi vòng theo taxonomy (mục 7) | Tối đa 10 vòng mới |
| 04/11 đêm | ASR toàn bộ train (P4, mục 9.1) | Chạy đêm |
| 05/11 | G1: xác nhận trên dev-B (lần dùng 2/6) | |
| 06/11 | P3 audio: E7, E8, G2 (mục 8) | |
| 06/11 | G3 xong, khóa định dạng training theo controller tốt nhất | |
| 06–09/11 | P5 LoRA (Mac smoke + run; Kaggle song song nếu có credential) (mục 9) | Chạy đêm |
| 10/11 | G4: đánh giá adapter, xác nhận dev-B (lần 3/6) | |
| 11–12/11 | Track L trên CUDA: backend Transformers, parity, latency thật (mục 6.3) | |
| 13/11 | P7: chọn tối đa 2 ứng viên, validation (0/2 → tối đa 2/2) | |
| 14–15/11 | Bundle nộp, Docker, watchdog, checklist, báo cáo cuối | |
| 16/11 | Freeze. Không đổi model/controller sau 15/11 23:59 | |

Nếu một việc phụ thuộc (ví dụ Kaggle) bị chặn, các việc khác trong lịch vẫn tiếp tục.

---

## 5. A0: cập nhật nền tảng (làm ngay, không tốn model)

1. `git pull`/kiểm nhánh, chạy toàn bộ test + Ruff để chắc trạng thái sạch.
2. Lưu prompt này vào `research/lifemate/codex-mega-prompt-v3.md`, commit.
3. Sửa `AGENTS.md`: trỏ nguồn chỉ thị sang v3; thêm luật latency hai lớp, quy tắc tự quyết (1.3), lịch (4). Giữ ≤ 80 dòng.
4. Sửa `scripts/check_gates.py` + test theo mục 2.1. Chạy lại cổng trên E1/E2/E3 bằng metrics đã có. Ghi kết quả vào `research/lifemate/v3-regate.json`.
5. Cập nhật `autopilot-state.json` (qua `scripts/autopilot_state.py`): `status: running`, `best = C1 native`, thêm `queue`, giữ nguyên bộ đếm dev-B 1, validation 0.
6. Tắt automation checkpoint 30 phút theo mục 1.4.
7. Cập nhật mô tả draft PR #6: kết quả E1–E3, luật v3, lịch.
8. HANDOFF + commit + push. Sang mục 6.

---

## 6. Track L: latency

### 6.1. Phân tích trace sẵn có (CPU-only)

Viết `scripts/latency_breakdown.py` (in ≤ 40 dòng, chi tiết ra file). Trên trace của control và E1:
- Phân bố thời gian mỗi mẫu: ASR (nếu có), prefill, decode, thực thi tool, overhead.
- Số lượt model mỗi mẫu, số token prompt và token sinh mỗi lượt, tỷ lệ cache hit.
- Với 9 mẫu timeout của E1 và 12 của control: đang ở lượt thứ mấy, đã gọi bao nhiêu call, có lặp call không, có `finish_reason=length` không, prompt dài bao nhiêu token.
- Tương quan thời gian với số tool trong spec và độ dài history.

Từ đó chọn tối đa **4** thí nghiệm latency (thay cho 2 của trước, vì giờ có luật giữ/bỏ hợp lý), mỗi cái một yếu tố, ưu tiên thứ gây tốn thời gian nhiều nhất. Gợi ý (chỉ chọn cái mà số đo ủng hộ):

| ID | Ý tưởng | Điều kiện để thử |
|---|---|---|
| L1 | Rút gọn spec tool: bỏ mô tả thừa, giữ name/params/required/enum/x-ref/x-match | Prefill chiếm phần lớn thời gian |
| L2 | Prefix cache dùng chung giữa các mẫu cho phần system prompt cố định (không chứa dữ liệu mẫu) | Phần system prompt cố định dài |
| L3 | Chặn lặp: cùng call (tên + argument) lặp lại thì trả lỗi `ok:false` thay vì thực thi, và giới hạn số lượt theo ngân sách thời gian còn lại | Timeout có lặp call |
| L4 | Dừng mềm theo thời gian: khi còn < X giây, nhắc model kết thúc ngay bằng câu trả lời không gọi tool | Timeout xảy ra ở lượt muộn |

L1 và L2 không được đổi nội dung quy tắc của prompt. Mọi L-run dùng 152 dev-A gold, so với C1 theo luật 3.2 bước 6. Một L-run có thể được giữ khi **điểm không giảm có ý nghĩa** (cận dưới CI95 của delta > −1,0) và timeout hoặc P95 giảm rõ (timeout giảm ≥ 3 mẫu hoặc P95 giảm ≥ 2 s).

### 6.2. Thứ tự

L-run chen giữa các vòng P2 theo hàng đợi, không cần làm hết trước P2. Nếu một L-run được giữ, nó trở thành cấu hình tốt nhất mới và các vòng P2 sau so với nó.

### 6.3. Latency trên CUDA (bắt buộc trước G5)

- Backend `transformers` đã có trong CLI. Viết notebook Kaggle (hoặc script) chạy cấu hình tốt nhất trên GPU Kaggle với checkpoint HF gốc theo `configs/models.json` (đúng `base_model` + revision). Dùng bf16 nếu GPU hỗ trợ, ghi rõ GPU (T4/P100/…).
- Đo: P50/P95 mỗi mẫu, timeout, bộ nhớ đỉnh, trên dev-A gold (dev-A được phép đưa lên Kaggle chỉ cho mục đích đo latency/parity; không đưa dev-B, validation).
- Parity: 10 mẫu dev-A, greedy, so call cuối với MLX. Khác thì ghi số mẫu khác và nguyên nhân (4-bit vs bf16 là nguồn khác hợp lệ, phải ghi rõ).
- Nếu không có credential Kaggle hoặc không chạy được: chuẩn bị đủ notebook + hướng dẫn 1 trang `docs/kaggle-latency.md`, ghi vào HANDOFF mục "Việc người dùng làm sau", tiếp tục việc khác.

---

## 7. P2 trên native

### 7.1. Thứ tự thí nghiệm

Control là cấu hình tốt nhất hiện tại (bắt đầu từ C1).

| ID | Giả thuyết | Thay đổi |
|---|---|---|
| E2n | Ask không nên kết thúc lượt khi còn phần làm được | `--ask-continues` trên native |
| E3n | Dừng ở bước 0 với 0 call là dừng sớm | `--recheck-empty-done` trên native |
| E4n | Output bị cắt | `--max-tokens 512`, **chỉ khi** native có > 3% lượt `finish_reason=length` |
| E9 | Ask sai policy (meta recall 0/21) | Sửa quy tắc ask trong SYSTEM prompt theo thống kê train: ask đặt cuối, chỉ ask khi thiếu argument `required` không suy ra được từ input/history/kết quả read; không hard-code tên tool ngoài `sys.ask_missing_info` |
| E10 | Sai argument do kiểu/định dạng | Chuẩn hóa argument tất định theo JSON schema của tool trước khi validate: ép kiểu số/bool, khớp `enum` không phân biệt hoa thường/dấu cách. Không suy giá trị mới. Có test |
| E5 | Thiếu ví dụ | 2–3 trajectory few-shot **từ partition train**, chọn theo app trùng `installed_apps`, giới hạn token, định dạng native |
| E6 | Model khác | Qwen3-4B-Instruct-2507 (đã có trong `configs/models.json`) với controller native, parser theo template của nó (xác minh template trước, như đã làm với Qwen3.5) |

Sau các ID trên, mỗi vòng tiếp theo chọn từ taxonomy (mục 3.2). Ghi chú: E2/E3 trên baseline đã bị bỏ, không chạy lại trên baseline.

### 7.2. Giới hạn

- Tối đa **10 vòng mới** (gồm cả L-run) trong P2 trước hạn 05/11. Plateau = 3 vòng liên tiếp bị bỏ → đóng băng, đi tiếp theo lịch.
- E6 có thể chạy sau G1 nếu hết thời gian trước 05/11, miễn là trước 08/11.

### 7.3. Cổng G1 (sửa theo v3)

- [ ] Cấu hình tốt nhất hơn control G0 (baseline 16,2171) trên dev-A gold ≥ +10 điểm, cận dưới CI95 > 0. (C1 đã đạt.)
- [ ] `has_write` tăng so với control G0.
- [ ] Hơn do-nothing (7,2368) ít nhất 2 lần.
- [ ] Guard latency tương đối so với control G0 (mục 2.1).
- [ ] **Xác nhận dev-B gold** (lần dùng 2/6): chạy cả control baseline và cấu hình tốt nhất trên 80 mẫu dev-B (một lần dùng gồm cặp run này, ghi rõ). Delta cùng chiều và ≥ +5 điểm.

Nếu G1 trượt ở dev-B: không lặp lại dev-B cho cùng cấu hình. Ghi phân tích (khả năng overfit dev-A), tiếp tục với cấu hình qua dev-B tốt nhất nếu có, nếu không thì dùng C1 và đánh dấu rủi ro.

Sau G1: đổi mặc định CLI sang controller + flags của cấu hình tốt nhất (có test), commit.

---

## 8. P3: audio và ASR

- **E7:** cấu hình tốt nhất với audio live trên 152 dev-A, so với control audio (baseline) chạy lại cùng tập. Ghi riêng thời gian ASR.
- **E8:** chạy `scripts/asr_slot_audit.py` trên dev-A: tỷ lệ slot non-fuzzy mất do ASR, tách `gold-absent` và `asr-lost`.
- **E11 (nếu E8 cho thấy số/ngày/tiền là nhóm mất lớn):** chuẩn hóa văn bản tất định sau ASR (số chữ tiếng Việt → chữ số, đơn vị tiền, ngày giờ phổ biến). Không dùng model phụ. Có test với các câu tự viết, không dùng câu dev.
- Không tải ASR mới. Nếu ASR là nút thắt lớn nhất: ghi đề xuất vào báo cáo cuối, tiếp tục với ASR hiện có.

**Cổng G2:**
- [ ] Hơn control audio trên dev-A, cận dưới CI95 > 0.
- [ ] Điểm audio ≥ 60% điểm gold của cùng cấu hình (nếu thấp hơn, ghi ASR là nút thắt, vẫn đi tiếp).
- [ ] Guard latency tương đối so với control audio (bao gồm ASR).

---

## 9. P4–P6: dữ liệu và fine-tune

### 9.1. Hoàn thành P4 (G3)

Đã có: partition 1026 train + 54 train-heldout, replay 1080 mẫu, 3370 + 182 ví dụ mỗi renderer, loader và slot audit có test. Còn lại:
1. Chạy `transcribe` ASR trên toàn bộ partition train (job model, chạy đêm, `--resume`).
2. Slot audit trên train ASR, tạo biến thể trajectory ASR, loại mẫu có slot `asr-lost`. Ghi số giữ/loại theo nhóm.
3. Leakage audit cuối: không có chuỗi đặc trưng final_state/label trong dữ liệu xuất; không mẫu nào gần trùng dev-A/dev-B/validation (Jaccard 3-gram > 0,8).
4. Thống kê token P50/P95/max theo định dạng native.
5. **Custom loss exclusive-end** cho MLX 0.32.2 (lỗi mask padding đã tái hiện): viết loss riêng trong repo, không patch thư viện; test bằng ví dụ tổng hợp như audit cũ, chứng minh token padding đầu tiên không bị tính.
6. Render lại trajectory theo đúng SYSTEM prompt + flags của cấu hình tốt nhất sau G1. Nếu P2 đổi prompt sau đó, render lại (rẻ, CPU-only).

**G3:** 6 mục trên xong, test xanh, số liệu ghi trong `research/lifemate/p4-g3.json`.

### 9.2. P5: LoRA trên Mac

**Điều kiện vào:** G3 qua và G1 đã chốt (không cần chờ P2 plateau, vì hạn). Training là job model, xếp vào đêm.

1. Kiểm `mlx-lm` đã cài có hỗ trợ LoRA cho kiến trúc `qwen3_5` không, liệt kê tên module gắn được. Không hỗ trợ → sang 9.3.
2. Base: ưu tiên bf16 để adapter dùng được trên CUDA. Nếu không đủ bộ nhớ, dùng 4-bit để lấy tín hiệu nhanh và ghi rõ adapter đó **không** dùng thẳng cho bản nộp.
3. Smoke 50 bước: token/s, giây/bước, đỉnh bộ nhớ, loss giảm không. Ghi số thật.
4. Cấu hình khởi đầu: rank 16, alpha 32, dropout 0,05; LoRA trên projection attention + MLP khoảng nửa số layer cuối; LR 1e-4, warmup 5%, cosine; batch 1, grad accum 8; max seq = P95 token từ G3 (trần 8.192); loss chỉ trên completion; 1 epoch; eval loss trên train-heldout và lưu adapter mỗi 100 bước; dừng sớm khi eval loss không giảm 3 lần liên tiếp. Trộn gold và ASR theo tỷ lệ tự nhiên sau lọc.
5. Ước tính 1 epoch > 10 giờ: giảm số layer LoRA hoặc chuyển phần train dài sang Kaggle (9.3), Mac làm việc khác.
6. Đánh giá: cùng controller/flags, chỉ thay model = base + adapter. Dev-A gold, rồi dev-A audio.

**G4:**
- [ ] Hơn cấu hình tốt nhất không fine-tune trên dev-A gold **và** audio, cận dưới CI95 > 0.
- [ ] `empty` không giảm quá 2 mẫu, `ask_plus_action` không giảm.
- [ ] `dev-A-rare` không giảm (chống học thuộc tool train).
- [ ] Guard latency tương đối; tổng tham số có adapter < 5B/6B (đếm tensor thật).
- [ ] Dev-B audio (lần dùng 3/6): cùng chiều, ≥ +3 điểm.

Không qua sau tối đa 3 lần chỉnh (LR, số layer, tỷ lệ ASR) → giữ bản không fine-tune.

### 9.3. P6: Kaggle (song song khi có thể)

- Nếu máy có `kaggle` CLI đã cấu hình credential: dùng để đẩy dataset training đã lọc (**chỉ train**, không dev-B/validation) và chạy notebook Transformers + PEFT trên checkpoint HF gốc, cùng cấu hình P5 (chỉnh theo GPU, ghi lại). Kaggle có thể train trong khi Mac chạy inference, tận dụng điều này.
- Lưu checkpoint adapter thường xuyên vào `/kaggle/working`, resume được.
- Không có credential: chuẩn bị notebook + dataset + `docs/kaggle-train.md`, ghi vào HANDOFF mục "Việc người dùng làm sau", tiếp tục trên Mac.
- Chuyển adapter giữa MLX và Transformers: không giả định tương thích. Ghi base revision, mapping tên module, lệnh convert của đúng phiên bản thư viện. Parity 10 mẫu dev-A gold trước khi dùng.

---

## 10. P7: chốt ứng viên và nộp bài (bắt đầu muộn nhất 13/11)

### Cổng G5

- [ ] Tối đa 2 ứng viên đã qua G2 (và G4 nếu có fine-tune). Mỗi ứng viên chạy **một lần** validation audio (lần dùng 1/2, 2/2). Không chỉnh gì sau khi xem.
- [ ] Chọn ứng viên theo validation, kiểm tra không kém trên dev-B.
- [ ] Đường CUDA chạy được cấu hình cuối, parity với MLX 10 mẫu, **P95 ≤ 25 s và timeout ≤ 2% trên GPU đã đo** (ghi rõ GPU, không suy ra A30). Không đạt → ghi rủi ro, dùng biện pháp track L đã giữ, cân nhắc ứng viên nhanh hơn.
- [ ] Watchdog cứng 30 s mỗi mẫu trong bản nộp: hết giờ thì trả kết quả đã có, không treo.
- [ ] Đếm tensor thật của artifact nộp < 5B (LLM) / < 6B (tổng).
- [ ] `docs/submission-checklist.md`: Docker theo hướng dẫn BTC (nếu đã có), scorer chính thức (nếu đã có), luật portal, các mốc 16/11, 20/11, 23/11. Mục nào cần người làm (nộp trên portal, tải file BTC) ghi rõ trong mục "Việc người dùng làm sau" của báo cáo cuối.

### Báo cáo cuối `research/lifemate/autopilot-report.md` (ghi đè, giữ bản cũ trong backups)

1. Bảng mọi thí nghiệm từ `experiments.jsonl`, có kết quả âm.
2. Thay đổi luật v3 và kết quả chạy lại cổng.
3. Cổng đã qua/chưa qua, vì sao.
4. Cấu hình cuối: controller, flags, model, adapter, tổng tham số, latency M3 và CUDA, bộ nhớ.
5. Số lần dùng dev-B và validation.
6. Việc người dùng cần làm để nộp, theo thứ tự.
7. Giả thuyết chưa kiểm chứng, tách rõ đã đo và suy đoán.

Cập nhật mô tả PR #6. Không merge.

---

## 11. Không báo cáo giữa chừng

Không gửi tin định kỳ, không báo cáo theo cổng, không chờ người đọc. Tiến độ nằm trong HANDOFF, `experiments.jsonl` và mô tả PR #6. Chỉ viết vào chat khi: xong toàn bộ chương trình (gửi tóm tắt báo cáo cuối, tối đa 15 dòng), hoặc người dùng hỏi trực tiếp.
