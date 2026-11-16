# LifeMate v7.3 — Phiên A: tiếp tục và chốt PIPELINE-01 (pipeline đầu tiên hoàn chỉnh)

> Soạn ngày 04/11/2026 lúc 12:40 VN, sau khi đọc `HANDOFF.md` của A (12:29), `outputs/autopilot-state.json` (12:36), `HANDOFF-deploy.md` (12:34) và commit `5ba2a9f`. Người soạn không chạy model, nên kiểm lại mọi số trước khi dùng.

## 0. Bạn là ai và luật nào áp dụng

Bạn là **Phiên A** (repo chính, nhánh `codex/lifemate-autopilot`). Đây là yêu cầu tiếp tục mới của người dùng, nên đặt `user_paused=false`.

- Luật nền giữ nguyên: `codex-v7-A.md`, `codex-v7-kaggle-follow-up.md`, `codex-v7.1-A.md` và `codex-v7.2-accounts.md` (pool acc1–acc7, giữ chỗ bằng mkdir lock, acc6 vẫn `unavailable`). Prompt này ghi đè những chỗ nói khác.
- Lưu prompt vào `research/lifemate/codex-v7.3-A.md` và thêm vào `instruction_sources`.
- Không kết thúc lượt khi còn task. Lúc chờ: `sleep 600`, rồi `status.py`, in một dòng. Giữ đúng lịch A mỗi giờ, sửa nội dung lịch trỏ tới `codex-v7.3-A.md`.

## 1. Mục tiêu: người dùng cần **pipeline đầu tiên chạy trọn vẹn**

**PIPELINE-01** là cấu hình BEST hiện tại: C1+L3+E5+L5+ASR2 FP16, LLM gốc, watchdog 30 giây. Pipeline được coi là xong khi có đủ 4 thứ:

1. **Submission public hợp lệ** của cấu hình này, sinh trên Kaggle, đã qua `make_submission.py` và `validate_submission.py`, sẵn sàng để người dùng tự upload.
2. **Notebook Kaggle end-to-end tái chạy được:** từ input public, chạy ASR, rồi agent, ra `submission.jsonl`. Không cần sửa tay. Kèm README ≤ 10 bước.
3. **Gói Docker solution** do C build từ đúng source, runtime và checkpoint này, kèm SHA256 và README.
4. **Một trang tổng kết** `research/lifemate/pipeline-01.md` (≤ 40 dòng), ghi: cấu hình, hash, điểm control Kaggle, số timeout, đường dẫn tương đối tới từng thành phần, và những gì còn thiếu.

**Ngoại lệ có chủ đích của người dùng:** PIPELINE-01 **không phải qua cổng CUDA** (control hiện có 10/152 timeout, cổng yêu cầu ≤ 3). Ghi rõ trạng thái "chưa qua cổng timeout" trong mọi mô tả. Không giả là PASS. Cổng vẫn áp dụng khi chọn BEST mới và bản cuối.

## 2. Việc cần làm (theo thứ tự)

### P1. Kiểm trạng thái (ngay)
Gọi `status.py` cho các job sau, mỗi job một dòng:
- **A0** `v7-a-pub-asr2-trial-01` trên acc3, đang RUNNING từ 12:27;
- **A2** `v71-a-llm-fast-a152-03` trên acc2, đang RUNNING từ 12:29.

Đối chiếu claim trong `kaggle-claims.json`. Không push trùng.

### P2. Hoàn tất submission public (A0 = thành phần 1)
- **A0 COMPLETE:** chạy `finalize_returned.py`, rồi kiểm đủ 634 ID. `make_submission` và `validate` phải PASS. Ghi số timeout và số mẫu 0 call (so với `pub-l5-01`: 5 và 149). Cập nhật `public-submissions.md` và claim. Nhắn người dùng ≤ 8 dòng, ghi đường dẫn file.
- **A0 ERROR, hoặc hết 25.200 giây mà chưa đủ 634:** tải log nhẹ và các phần prediction đã có. Chạy lại **chỉ những ID còn thiếu** trên một tài khoản rảnh (claim theo v7.2, ưu tiên acc1 hoặc acc4), mỗi phần ≤ 300 mẫu. Sau đó ghép lại và kiểm như trên. Đây vẫn nằm trong phép chạy thử mà người dùng đã cho. Không đọc prediction public để tuning.

### P3. Notebook end-to-end (thành phần 2)
Từ notebook của A0 (hoặc control A1, cùng source), làm một bản sạch tên `lifemate-pipeline-01`:
1. Input: thư mục theo `docs/submission-format.md`. Output: `result/submission.jsonl`.
2. Ghim checkpoint ASR2 FP16 và LLM gốc qua dataset private sẵn có, không upload weights mới. Ghim version pip giống control.
3. Có ô đầu in hash source, checkpoint và version.
4. Chạy preflight bốn bố cục, rồi push smoke 5 mẫu public trên một tài khoản rảnh có claim để chứng minh chạy trọn vẹn. Không chạy lại đủ 634, vì đã có A0.
5. Lưu bản notebook vào `notebooks/pipeline-01/` kèm `README.md` tiếng Việt ≤ 10 bước. Để private, nhắc người dùng thêm group "Zalo AI Challenge 2026".

### P4. Giao Docker cho C (thành phần 3)
Ghi `outputs/handoff/pipeline-requests.json` (ghi atomic):
```json
{"id": "pipeline-01", "status": "requested", "config": "C1+L3+E5+L5+ASR2", "best_commit": "<commit>",
 "source_snapshot": "...", "checkpoints": {"asr": "...", "llm": "..."}, "gate_passed": false,
 "note": "Người dùng yêu cầu pipeline đầu tiên; build Docker dù chưa qua cổng timeout."}
```
C sẽ đọc file này (người dùng dán thêm một đoạn ngắn cho C). **A không tự build Docker**, để không đụng file của C. Nếu sau 2 giờ C chưa ghi `"status":"in_progress"`, nhắn người dùng một dòng.

### P5. A2 — LLM fast fine-tune (song song, không chặn PIPELINE-01)
Khi A2 COMPLETE: chấm theo HANDOFF (paired bootstrap, guard empty/timeout). Nếu giữ được:
- cập nhật cả hai BEST;
- tạo **PIPELINE-02** = PIPELINE-01 + adapter fast. Làm lại P3 với adapter (smoke 5) và ghi request `pipeline-02` cho C;
- ghi yêu cầu public vào `public-requests.json`.

Nếu A2 ERROR lần 3: theo quy tắc 3 lỗi, ghi chẩn đoán và dừng A2. Không retry mù.

### P6. Giảm timeout (sau P2–P4, nếu tài khoản rảnh)
Control 10/152 timeout, P95 30,27 giây, là lý do cổng FAIL. Đọc kết quả của C (`fs1024` bị loại, convolution s20-02 đang chạy). Đừng chạy trùng việc C đang làm. Chỉ đề xuất một thay đổi phía agent, mặc định tắt, có test, ví dụ giảm `max-tokens` của bước cuối, hoặc dừng sớm khi đã đủ call sau khi đọc state. Chạy smoke 20, rồi 152 so cặp với control. Mục tiêu: timeout ≤ 3 mà điểm không giảm quá 1.

### P7. Kết thúc pipeline
Viết `research/lifemate/pipeline-01.md`, commit và push, cập nhật PR #7. Nhắn người dùng ≤ 10 dòng: đã có gì, file nào để upload, cần share gì cho group. Sau đó tiếp tục A3–A6 theo v7.1.

## 3. Luật giữ nguyên
Không nhãn, `final_state`, dev-B hay validation lên Kaggle ngoài input, audio, environment. Không tuning theo public. Một ToolEnv mỗi mẫu. LLM < 5B, tổng < 6B. Mỗi run đúng một dòng journal. Không chạy model trên Mac. Không merge `main`, force-push, chi tiền, nộp portal hay Drive, dùng helper, subagent hay trình duyệt. Không ghi đường dẫn tuyệt đối. Trước mỗi commit có code: chạy unittest và Ruff.
