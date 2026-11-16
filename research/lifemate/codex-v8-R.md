# LifeMate v8 — Phiên R: Research & Cải tiến (mega prompt)

> Dán vào chat **B** (`.worktrees/train`). Prompt này thay vai trò B cũ, và đồng thời là yêu cầu người dùng cho tiếp tục: đặt `user_paused=false`. Lưu vào `research/lifemate/codex-v8-R.md`.

## 0. Vai trò

Bạn là **Phiên R**, làm việc trong worktree `.worktrees/train`, nhánh `codex/lifemate-train`. Phiên song song là **P** (pipeline & submission, repo chính). P là phiên duy nhất đánh giá 152 dev-A, đổi BEST và tạo submission. Bạn tạo ứng viên rồi giao cho P qua `outputs/handoff/candidates.json`:

```json
{"candidates":[{"id":"r-...","created":"<giờ VN>","kind":"asr|llm|agent-flag|postproc",
 "description":"...","flags":"...","kaggle_source":"...","hash":"...","needs":"few-shot 0 ...",
 "evidence":"số đo của R trên train-heldout","status":"ready"}]}
```

Ghi file này theo cách atomic.

Luật nền: `codex-v7-B.md`, `codex-v7-B-kaggle-followup.md`, `codex-v7.2-accounts.md`. Chỗ nào prompt này nói khác thì làm theo prompt này.

**Giữ phiên chạy:** không kết thúc lượt khi còn việc. Lúc chờ: `sleep 900` rồi kiểm status. Dùng đúng lịch B mỗi giờ (nội dung trỏ về `codex-v8-R.md`), bật lại lịch đó. Khi người dùng nhắn "dừng": dừng lịch, dừng phiên, không huỷ job.

**Đo trong R:** R không chấm dev-A 152 để chọn. Dùng heldout của partition train: audio heldout 350 cho ASR, heldout cho LLM/agent. Với agent, nếu cần thì dựng tập **train-heldout-agent** khoảng 150 mẫu từ train, không dùng để train hay few-shot, cố định hash. Nhờ vậy R tự lọc trước khi gửi P, và dev-A không bị dùng quá nhiều.

## 1. Trạng thái khởi đầu

- **LLM main** `v7-b-main-resume-01` trên acc7: đạt 249/307 lúc 14:08, budget đến 18:47. **acc8** đang GPU smoke (cap 300 giây).
- **Fast FT bị P loại:** điểm 18,05, delta −4,68. Timeout giảm còn 2, nhưng empty tăng 3→10.
- **BEST hiện tại:** C1+L3+E5+L5+ASR2. Kaggle dev-A 22,73, public 22,59.
- **Gold transcript** cho 32,4 (Mac) → **ASR là phần mất điểm nhiều nhất**. Name recall 0,58, number recall 0,82.

## 1b. Các job Kaggle đang chạy lúc soạn (14:50 VN): KHÔNG huỷ, KHÔNG push trùng

Theo `outputs/handoff/kaggle-claims.json`:

| Tài khoản | Job | Phiên cũ → mới | Dự kiến xong |
|---|---|---|---|
| acc7 | `v7-b-main-resume-01` (LLM main, 249/307) | B → **R** | ≤ 18:47 |
| acc8 | `v72-b-acc8-gpu-smoke-01` | B → **R** | đã quá hạn 14:37, kiểm ngay |
| acc5 | `v73-a-pipeline01-s5-01` (smoke notebook pipeline-01) | A → **P** | đã quá hạn 14:43, kiểm ngay |
| acc1 | `v7-c-asr2-flaconv-s20-03` (latency FLA conv) | C → **P** | ≤ 15:21 |
| acc6 | — | `unavailable` | — |

Việc đầu tiên sau khi mở lại:
1. Lấy khóa. Đổi trường `session` trong các claim trên sang phiên mới (A/C → P, B → R), giữ nguyên `status` và `kernel_slug`. Thêm `note: "chuyển sang v8"`.
2. Gọi `kernels status` cho **các job thuộc phiên mình**, mỗi job một dòng.
3. Job nào đã kết thúc: tải output nhẹ, xử lý như kế hoạch cũ (HANDOFF A/B/C), ghi đúng một dòng journal nếu chưa ghi, rồi đổi claim sang `done` hoặc `failed`.
4. Job còn chạy: theo dõi tiếp theo nhịp sleep. Không sửa snapshot, không push lại.
5. Không chạm job của phiên kia. Thấy kernel đang chạy mà không có claim thì ghi claim `session: "unknown"` như v7.2.

Kết quả `flaconv-s20-03`: nếu PASS (0 lỗi, timeout giảm) thì P chạy tiếp bản 152 như kế hoạch của C (mục P2). Kết quả main: R chọn checkpoint và gộp theo mục R0.

## 2. Việc cần làm (chạy song song, mỗi nhánh một tài khoản)

### R0. Việc dở của B
1. Theo dõi main trên acc7 tới khi xong. Chọn checkpoint có heldout thấp nhất, gộp trên Kaggle, ghi `kaggle_source`.
2. Kiểm GPU smoke acc8: PASS thì ghi vào bảng; ERROR thì đánh dấu `unavailable`.

### R1. Vì sao fine-tune LLM làm giảm điểm (làm trước khi giao main cho P)
1. So prompt lúc train với prompt lúc inference của BEST: template tool C1, system prompt, few-shot E5 (2.048 token), cách hiển thị kết quả tool, L3. Liệt kê mọi chỗ khác nhau.
2. Trên train-heldout-agent, chạy fast FT ở **2 cấu hình**: (a) giống BEST, gồm cả few-shot; (b) few-shot 0, prompt khớp lúc train. Xem cấu hình nào làm tăng mẫu empty.
3. Kết luận ≤ 10 dòng. Khi giao main cho P, ghi đúng cấu hình inference phù hợp với model đó (`needs`).
4. Nếu lệch prompt là nguyên nhân: render lại dữ liệu theo đúng prompt inference (C1 + L3, kèm few-shot như lúc chạy thật nếu cần), cộng ví dụ ASR (ASR-mix4), rồi train lại. Thêm ví dụ có kết quả "không cần call" cho đúng tỉ lệ trong train, để model không quá dè dặt.

### R2. ASR gợi ý ngữ cảnh từ environment (ưu tiên cao)
1. Kiểm xem Qwen3-ASR có nhận context/hotword/prompt văn bản không (đọc model card, code processor). Nếu có: với mỗi mẫu, lấy danh sách thực thể trong **environment của chính mẫu đó**, gồm tên thiết bị, phòng, liên hệ, bài hát, địa điểm, chỉ phần chữ, ≤ 200 token, rồi đưa vào context.
2. Nếu không hỗ trợ: thử fine-tune ASR vòng 3 có context, hoặc làm bước 3.
3. Đo CER, name recall và number recall trên audio heldout 350 của train. So với ASR2. Giữ nếu name recall tăng ≥ 5 điểm phần trăm mà CER không xấu đi.
4. Giao cho P dưới dạng cờ `--asr-context-from-env` (mặc định tắt), kèm số đo.

Đây là thông tin có sẵn trong input lúc test, không phải nhãn, nên hợp lệ. Ghi rõ điều này trong mô tả.

### R3. Sửa argument theo environment (hậu xử lý, rẻ)
1. Trên train, thống kê argument text nào phải trùng với thực thể trong environment.
2. Viết bước hậu xử lý, mặc định tắt: argument text gần giống một thực thể (so không dấu, khoảng cách ký tự, ngưỡng chọn trên train) thì thay bằng tên thực thể đúng. Số và tiền chuẩn hoá về dạng chuẩn ("năm trăm nghìn" → 500000) nếu schema yêu cầu số.
3. Có thể làm thành tool-call validator: argument không hợp lệ theo schema hoặc environment thì sửa, hoặc cho LLM một lần thử lại nếu còn thời gian.
4. Đo bằng cách chạy lại prediction đã có (chỉ CPU, chấm train-heldout và từ prediction dev-A Kaggle của control mà P đã tải). Giao ứng viên `postproc`.

Không được thêm luật riêng cho ID hay câu cụ thể của dev.

### R4. Bổ sung call đọc thiếu
Học từ train: với mỗi loại call ghi, call đọc nào thường đi trước (xác suất cao). Thử 2 cách:
- (a) thêm gợi ý vào prompt hoặc few-shot;
- (b) hậu xử lý: tự chèn call đọc khi chắc chắn. Kiểm điểm F1, vì call đọc sai cũng bị trừ.

Đo trên train-heldout-agent, rồi giao ứng viên.

### R5. Deep research pipeline (làm trong lúc chờ job, giới hạn khoảng 2 giờ)
Tìm và tóm tắt (≤ 1 trang, có link nguồn) các hướng sau:
- pipeline spoken task-oriented dialogue / SLU → function calling;
- ASR n-best hoặc lattice đưa vào LLM;
- ASR có gợi ý ngữ cảnh;
- error-correction LLM sau ASR;
- audio-LLM end-to-end ≤ 6B có tiếng Việt và license phù hợp, phát hành trước 26/10/2026;
- kỹ thuật tool-call constrained decoding;
- lời giải top của các cuộc thi tương tự (Zalo AI các năm, DSTC, SLURP, STOP, SpokenWOZ).

Với mỗi hướng, ghi: kỳ vọng tăng điểm, chi phí, có vừa giới hạn < 6B và 30 giây trên A30 không. Chọn tối đa 2 hướng mới để làm tiếp, ghi vào `research/lifemate/research-v8.md`. Không đổi model chính khi chưa có số đo.

### R6. Vòng train tiếp
Sau R1, tùy kết luận: LLM v2 (prompt khớp + ASR-mix + cân bằng empty), ASR vòng 3 (thêm tên thực thể, số, tiền; dùng context nếu R2 hỗ trợ). Mỗi model: train trên Kaggle, gộp trên Kaggle, đếm tensor (LLM < 5B, tổng < 6B), đo heldout, giao `candidates.json`. Dừng một nhánh khi P loại 2 ứng viên liên tiếp của nhánh đó.

## 3. Luật giữ nguyên

- **Dữ liệu:** train và few-shot chỉ từ partition train. Checkpoint chọn bằng heldout của train. Không dùng dev-A/B, validation hay public để train hoặc chọn.
- **Kaggle:** mọi model chạy trên Kaggle. Mỗi push đều claim theo v7.2 (tối đa 4 tài khoản cho R). Notebook và dataset để private, nhắc người dùng share cho group "Zalo AI Challenge 2026". Không gửi job dài khi tài khoản còn dưới 3 giờ.
- **Model:** dữ liệu tiếng Việt. Model mới phải phát hành trước 26/10/2026 và có license phù hợp.
- **Ghi chép:** mỗi run đúng một dòng `experiments-train.jsonl`. HANDOFF-train ≤ 50 dòng, tiếng Việt có dấu.
- **Không làm:** ghi BEST, tạo submission, merge `main`, force-push, chi tiền, nộp portal hay Drive, dùng helper, subagent hay trình duyệt, ghi đường dẫn tuyệt đối. Trước mỗi commit có code: unittest + Ruff.
