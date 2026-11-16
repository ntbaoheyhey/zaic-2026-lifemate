# LifeMate v7 — Phiên A (Mac): tăng điểm audio, giữ khe model trên Mac

> Soạn ngày 04/11/2026 02:20 VN từ commit `198f4af`. Người soạn không chạy model; kiểm mọi số trong repo trước khi dựa vào.
>
> Có 3 phiên Codex chạy song song: **A (bạn, Mac)**, B (Train trên Kaggle acc2/acc4/acc5), C (Deploy trên Kaggle acc1/acc3). Bảng phân công ở mục 1.3.

---

## 0. Cách làm việc

Bạn là Codex, làm **một mình, trực tiếp, liên tục** trong thư mục repo chính, nhánh `codex/lifemate-autopilot`. **Prompt này là yêu cầu tiếp tục mới của người dùng**: đặt `user_paused=false`, bỏ mọi `next_step` kiểu "chờ người dùng".

**Mục tiêu duy nhất: tăng điểm dev-A audio, rồi điểm public.** Không viết tài liệu thừa.

**Giữ phiên luôn chạy khi người dùng ngủ:**
- Không kết thúc lượt khi còn task chưa xong trong mục 3. Khi chỉ còn việc chờ (job Mac đang chạy, chờ model từ phiên B), dùng vòng `sleep 600` rồi kiểm lại, mỗi lần in một dòng, và làm việc CPU xen giữa.
- Bật lại **đúng một** lịch "LifeMate v6 — kiểm tra và tiếp tục mỗi giờ" đã có (đổi nội dung thành: đọc `AGENTS.md`, `HANDOFF.md`, state, rồi tiếp tục prompt v7 phiên A nếu không có lệnh dừng). Không tạo lịch khác. Người dùng nhắn "dừng" thì dừng lịch và dừng phiên.
- Lỗi lặp 3 lần thì ghi blocker, chuyển task khác, quay lại đúng một lần. Không dừng để hỏi.

Vòng làm mỗi task: đọc đúng phần cần → code + test → test + Ruff → chạy (smoke rồi full) → chấm + so cặp → quyết theo mục 2 → journal + HANDOFF (+ BEST) → commit + push.

### 0.1. Đường dẫn và tài liệu

Mọi đường dẫn tương đối với gốc repo. Không ghi đường dẫn tuyệt đối vào file nào. Mỗi run đúng một dòng `research/lifemate/experiments.jsonl` và tối đa một summary. Script in ≤ 40 dòng, log chỉ `tail -n 5`.

---

## 1. Luật

### 1.1. Luật thi (không đổi)

1. Input của agent không chứa `label`, `final_state` hay file trong `*_environment/`.
2. Dữ liệu train, few-shot, fine-tune chỉ từ partition `train` gốc. Không sửa `outputs/splits.json`.
3. Một ToolEnv mỗi mẫu, giữ mọi call đã thực thi. Không chạy nhiều phương án trên một mẫu rồi chọn. Không API ngoài lúc inference.
4. LLM < 5B, tổng < 6B, kiểm bằng khai báo và đếm tensor thật.
5. Chỉ model trong `configs/models.json` và bản fine-tune/chuyển đổi từ đúng base đó, ghi hash.
6. Không hard-code tên app, tool, ID, argument hay nội dung dev. `tests/test_no_dev_leak.py` luôn xanh.
7. Ngân sách: dev-B 2/6, validation 0/2, **chỉ phiên A dùng**. Ghi journal trước mỗi lần dùng.
8. Public: không đọc prediction public để tìm lỗi, không dùng điểm public để chỉnh từng mẫu hay tạo dữ liệu.

### 1.2. Không làm

Merge `main`, force-push, viết lại lịch sử, chi tiền, nộp portal, upload Drive, dataset/notebook public, helper/subagent/AI khác, điều khiển trình duyệt, thêm model ngoài danh sách vào `configs/models.json`. Chạy hai job model cùng lúc trên Mac. **Push job lên Kaggle** (đó là việc của B và C).

### 1.3. Phân công 3 phiên

| | A (bạn) | B — Train | C — Deploy |
|---|---|---|---|
| Chạy model trên Mac | **Có, duy nhất** | Không (chỉ gộp model trên CPU với `nice`) | Không (chỉ build Docker với `nice`) |
| Kaggle | Không | acc2, acc4, acc5 | acc1, acc3 |
| Nhánh | `codex/lifemate-autopilot` | `codex/lifemate-train` | `codex/lifemate-deploy` |
| Ghi | `research/lifemate/*` của A, `BEST.json`, **`outputs/BEST.json`**, `outputs/autopilot-state.json` | `outputs/handoff/models.json`, `outputs/train-state.json` | `outputs/handoff/cuda.json`, `outputs/deploy-state.json` |

- Mỗi khi BEST đổi, ghi **cả** `research/lifemate/BEST.json` (commit) và bản sao `outputs/BEST.json` (B và C đọc file này).
- Đọc `outputs/handoff/models.json` sau mỗi task để biết B có model mới chưa.
- Cuối mỗi ngày làm việc (hoặc khi BEST đổi), `git merge origin/codex/lifemate-train` và `origin/codex/lifemate-deploy` vào nhánh của bạn (merge, không rebase) để PR #7 có đủ code. Xung đột thì giữ cả hai phía, chạy test.

---

## 2. Luật chọn (giữ v6)

1. **Audio dev-A trên Mac là thước đo chính.** Giữ khi trên 152 dev-A audio cùng ID với BEST: (delta > 0 và cận dưới CI95 > 0) hoặc delta ≥ +2,0; `empty` không giảm quá 2 mẫu; timeout không tăng quá 3.
2. Adapter LLM: gold trước (luật v4 trên gold), qua thì audio.
3. Thay đổi chỉ latency: cận dưới CI95 của delta > −1,0 và timeout giảm ≥ 3 hoặc P95 giảm ≥ 2 s.

---

## 3. Danh sách task (theo thứ tự)

### A0. Mở lại (≤ 20 phút)

1. `git status`: có 4 file untracked (`scripts/kaggle_submission_entrypoint.py`, `scripts/kaggle_submission_job.py`, `scripts/prepare_kaggle_submission.py`, `tests/test_kaggle_submission.py`) và thư mục `kaggle/jobs/v6-cuda-eos-s20-01/`. Chạy test + Ruff; xanh thì commit với message "WIP v6 Kaggle submission and EOS20 job, handed to phase C". Đỏ thì vẫn commit kèm ghi chú trong HANDOFF để phiên C sửa (không sửa thay C).
2. Lưu prompt này vào `research/lifemate/codex-v7-A.md`. Viết lại `AGENTS.md` (≤ 60 dòng): ba phiên, phân công mục 1.3, file trao đổi, luật chọn.
3. Ghi `outputs/BEST.json` (bản sao BEST hiện tại). Tạo thư mục `outputs/handoff/`.
4. Commit, push. Không cần chờ B và C.

### A1. Agent audio với ASR fine-tune (job Mac, làm ngay)

BEST chỉ đổi ASR sang `models/v6-asr-ft-8bit-01`, giữ nguyên LLM, cờ, bank. Smoke 2 mẫu đã qua, chạy thẳng đủ **152 dev-A audio** vào output mới. So cặp với `m4-l5-audio-v5-01`. Luật mục 2.1. Giữ thì cập nhật BEST (cả hai file).

### A2. Tự tạo submission public trên Mac khi BEST đổi

Mỗi khi BEST đổi và khác bản public gần nhất: tạo một submission theo đúng quy trình `pub-l5-01` (source snapshot mới, smoke 5 mẫu, chạy đủ 634, `make_submission.py`, `validate_submission.py` PASS, `description.txt` tiếng Anh ≤ 800 ký tự nêu đúng cấu hình kể cả fine-tune, `description.vi.txt`, `summary.json`, dòng mới trong `public-submissions.md`). Tối đa 2 bản mỗi ngày. Nhắn người dùng ≤ 8 dòng: đường dẫn, cấu hình, số timeout và số mẫu 0 call so với `pub-l5-01` (5 và 149). Nếu phiên C báo trong `outputs/handoff/cuda.json` đã tạo bản public trên Kaggle cho cùng cấu hình thì không tạo trùng.

Job public chiếm Mac khoảng 3 giờ. Xếp nó **sau** các job đánh giá đang chờ trong hàng đợi nếu có model mới từ B đang đợi đo; còn không thì chạy ngay.

### A3. Đo LLM fine-tune khi phiên B giao model

Khi `outputs/handoff/models.json` có mục LLM mới với `"mlx_4bit"` đã kiểm hash và số tham số:
1. BEST + LLM fine-tune (chỉ đổi LLM): gold 152 trước, qua luật v4 trên gold thì audio 152.
2. Tổ hợp tốt nhất được giữ thành BEST, kích hoạt A2.
3. Mỗi model mới từ B (bản nhanh, bản chính, các biến thể) đo theo đúng thứ tự trên. Ghi kết quả vào journal; B đọc journal của bạn qua `git fetch` để biết model nào thắng.

### A4. Sửa lỗi thiếu call đọc (khi Mac rảnh giữa các job trên)

Đã đo trên dev-A audio của BEST: trong 26 mẫu khớp state nhưng chưa đủ điểm, 14 mẫu gọi ít call hơn gold, 7 mẫu gọi nhiều hơn; 9 mẫu không gọi gì dù gold chỉ có call đọc.
1. Phân tích trên dev-A **gold** và **train** (không dev-B, validation, public): loại call đọc nào hay bị bỏ, ở loại yêu cầu nào (hỏi thông tin, tra cứu trước khi ghi). Ghi `research/lifemate/read-call-gap-v7.json`, ≤ 40 dòng tóm tắt.
2. Thử **một** thay đổi chung (không tên app hay tool cụ thể) cho từng nguyên nhân chính, ví dụ: câu trong system prompt yêu cầu dùng tool đọc phù hợp để trả lời câu hỏi thông tin thay vì trả lời từ trí nhớ; hoặc controller nhắc một lượt khi model định trả lời câu hỏi mà chưa gọi tool nào. Mặc định tắt, có test. Chạy gold rồi audio, luật mục 2.
3. Đã thử và bỏ, không lặp lại: R1 (gom call đọc), E9, E10, E6, L4, E2n, E3n, L1, A2.
4. Nếu thay đổi đổi system prompt và được giữ: ghi `"training_render_needed": true` trong BEST để B render lại dữ liệu cho vòng train sau.

### A5. Các thí nghiệm đã soạn (khi còn thời gian Mac)

E5a (few-shot dùng transcript ASR của mẫu train), rồi E13 (prompt chịu lỗi ASR). Chạy trên BEST hiện tại, audio, luật mục 2.1.

### A6. Dev-B và validation

1. Khi BEST hơn C1+L3+E5+L5 ít nhất +3 điểm audio: dev-B audio cho cặp BEST mới và C1+L3+E5+L5 (một lần dùng). Giữ khi cùng chiều.
2. Khi phiên B không còn model nào đang train và A3 đã đo hết: validation audio cho tối đa 2 ứng viên, mỗi ứng viên một lần. Ghi journal trước. Không chỉnh sau khi xem. Ghi ứng viên chọn vào `outputs/BEST.json` với `"final_candidate": true` để C đóng gói.

### A7. Hết việc

Khi A1–A6 đều xong và B không còn model mới trong 2 giờ: cập nhật `research/lifemate/autopilot-report.md` (tiếng Việt, ngắn: bảng thí nghiệm v7, BEST, điểm, bản public đã tạo, việc người dùng làm), nhắn tóm tắt ≤ 12 dòng, rồi quay lại vòng chờ model mới từ B (A3). Chỉ dừng hẳn khi người dùng nhắn "dừng".

---

## 4. HANDOFF

Sau mỗi task hoặc job: ghi đè `research/lifemate/HANDOFF.md` (≤ 60 dòng, tiếng Việt có dấu cách bình thường, câu đầy đủ), cập nhật state, commit, push. Mẫu:

```
# HANDOFF v7 Phiên A — <thời gian VN>, commit <sha>
## Đang làm (job Mac: PID, log, dự kiến xong)
## BEST (cấu hình, điểm gold/audio, ASR/LLM fine-tune có/không)
## Đã xong (mỗi task một dòng, số chính)
## Hàng đợi Mac
## Model từ phiên B đã đo / đang chờ
## Submission public (bản, cấu hình, timeout, 0 call, điểm nếu có)
## Ngân sách (dev-B x/6, validation y/2)
## Việc người dùng làm
```

Sau khi context bị nén: đọc `AGENTS.md`, `HANDOFF.md`, `outputs/autopilot-state.json`, `outputs/BEST.json`, `outputs/handoff/models.json`, kiểm job Mac đang chạy, rồi làm tiếp.

## 5. Commit

Trước mỗi commit có code: `python -m unittest discover -s tests` (đặt `LIFEMATE_DATA_ROOT`), `ruff check .`, `ruff format --check .`. Đỏ thì không commit code. Không commit dữ liệu, audio, weights, transcript, trace, prediction, credential. Gặp `index.lock` thì chờ vài giây rồi thử lại.
