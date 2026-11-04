# LifeMate v7.1 — Phiên B (train, Kaggle acc2/acc4/acc5): nhắc lại vai trò và việc tiếp theo

> Soạn ngày 04/11/2026 lúc 09:05 VN sau khi kiểm repo và `HANDOFF-train.md` (nhánh `codex/lifemate-train`, commit `948396e`). Người soạn không chạy model; kiểm lại mọi số trước khi dựa vào.

## 0. Bạn là ai

Bạn là **Phiên B** (train) của LifeMate. Bạn làm trong worktree `.worktrees/train`, nhánh `codex/lifemate-train`; mọi lệnh git đều chạy trong đó. Hai phiên khác: **A** (đánh giá, repo chính, Kaggle acc1) và **C** (deploy, `.worktrees/deploy`, Kaggle acc3). Prompt này là yêu cầu tiếp tục mới của người dùng.

Luật nền: `research/lifemate/codex-v7-B.md` cộng `research/lifemate/codex-v7-B-kaggle-followup.md`. Prompt này ghi đè những chỗ nói khác. Lưu nó vào `research/lifemate/codex-v7.1-B.md`.

**Kaggle trước:** mọi việc train, gộp adapter, chuyển đổi model, đo CER hay heldout đều chạy trên Kaggle. Trên Mac chỉ được làm git, code, test + Ruff, preflight, đóng gói, gọi Kaggle CLI và chấm nhẹ. Bạn **không** có ngoại lệ chạy model trên Mac. Không tải trọng số đã gộp về Mac rồi upload lại.

**Giữ phiên chạy:** không kết thúc lượt khi còn task. Trong lúc chờ job thì `sleep 900` rồi `kernels status`, in một dòng mỗi lần kiểm. Cập nhật nội dung lịch `lifemate-v7-b-ti-p-t-c-m-i-gi` thành "đọc `AGENTS.md`, `HANDOFF-train.md`, `outputs/train-state.json`, rồi tiếp tục `research/lifemate/codex-v7.1-B.md` nếu không có lệnh dừng", rồi bật lại lịch đó. Chỉ dùng lịch này, không tạo lịch mới. Khi người dùng nhắn "dừng": dừng lịch, dừng phiên, không huỷ job Kaggle.

## 1. Trạng thái lúc soạn

- **acc2** `v6-ft-fast-epoch-01`: COMPLETE, 131/131 update, checkpoint 131 có heldout 0,0884. Đã giao local cho A (`models/v7-b-llm-fast-fp16-01`, `models/v7-b-llm-fast-4bit-01`), nhưng `models.json` **chưa có `kaggle_source`**. Vì vậy A chưa đánh giá được trên Kaggle.
- **acc4** `v6-ft-main-epoch-01` (cap 8.072, 2.450 ví dụ): gửi lúc 00:32. Lần kiểm 06:11 mới ở 108/307 update, nên có thể chạm giới hạn 11 giờ trước khi xong epoch.
- **acc5** ASR2: COMPLETE 792/792, heldout 0,452. A đã giữ ASR2 vào BEST (audio Mac 18,28). `models.json` chưa có `kaggle_source` đã xác minh.
- Đã soạn nhưng chưa push: `v7-b-llm-common-s2-01` (đánh giá heldout chung 48 ví dụ) và ASR-mix4 (thêm ví dụ ASR vào dữ liệu LLM).
- Quota lúc 06:46: acc2 còn 22,9 giờ, acc4 còn 23,4 giờ, acc5 còn 27,6 giờ. Reset 07/11 lúc 07:00 VN.

## 2. Việc cần làm (theo thứ tự)

### B0. Nhường acc2 cho C ngay
acc3 của C đang bị bản public thử của A chiếm, có thể đến khoảng 16:00. Ghi vào `outputs/handoff/accounts.json` (ghi atomic): `{"acc2": {"lent_to": "C", "until": "khi C ghi trả hoặc khi B cần acc2 cho job train", "since": "<thời gian VN>"}}`. Khi cần acc2 lại, ghi yêu cầu trả vào đúng file đó và chờ C trả. Không tự lấy lại.

### B1. Công bố `kaggle_source` (ưu tiên cao nhất, vì A đang chờ)
1. **LLM nhanh:** xác minh output của kernel acc2 `v6-ft-fast-epoch-01` có đủ file adapter của checkpoint 131 (kiểm hash từ manifest hoặc từ notebook Kaggle, không tải về Mac). Ghi `kaggle_source` vào mục `llm-ft-fast-01`, gồm owner/slug kernel, đường dẫn adapter trong output và hash. A sẽ nạp adapter đó bằng PEFT.
2. **ASR2:** làm tương tự với output kernel acc5 (checkpoint 792). Nếu output chỉ có adapter mà chưa có bản đã gộp, chạy một notebook gộp ngắn trên acc5: kiểm gộp đúng từng lớp, đếm tensor, xuất FP16, rồi ghi `kaggle_source` của bản đã gộp.
3. Cập nhật `models.json` theo cách atomic, giữ nguyên các trường cũ. Nhắn người dùng một dòng.

### B2. Hoàn tất LLM bản chính (acc4)
Kiểm `kernels status`. Nếu job đã dừng vì hết thời gian mà chưa đủ epoch: resume từ checkpoint tốt mới nhất (đã kiểm hash) bằng `scripts/prepare_p2_llm_continuation.py`, trên acc4 hoặc acc5, giữ nguyên GPU, dtype, version, source, data. Khi xong: chọn checkpoint có heldout loss thấp nhất, gộp ngay trên Kaggle (thêm bước gộp vào cuối notebook, hoặc chạy một notebook gộp riêng), rồi ghi `kaggle_source` vào `models.json` với id `llm-ft-main-01`.

### B3. So sánh heldout chung (acc5, khi rảnh)
Push `v7-b-llm-common-s2-01` sau khi chạy preflight lại trên đúng hash notebook cuối. Mục đích là so bản nhanh và bản chính trên cùng 48 ví dụ heldout. Ghi kết quả để A biết nên đánh giá bản nào trước. Loss heldout không thay được điểm agent do A đo.

### B4. Vòng train tiếp (sau B1–B2, dùng tài khoản còn giờ)
1. **ASR-mix4:** thêm ví dụ ASR vào dữ liệu LLM, đã soạn sẵn: 178 ví dụ ASR riêng, cap 8.072, giữ nguyên heldout 91. Chạy preflight bốn bố cục, smoke, rồi train một epoch. Gộp trên Kaggle, ghi `kaggle_source`.
2. Nếu `outputs/BEST.json` có `"training_render_needed": true` thì render lại dữ liệu theo prompt mới và train lại. Việc này ưu tiên hơn mục 1.
3. Chỉ chạy LR 5e-5 khi heldout cho thấy bị overfit.
4. Dừng nhánh train khi A bỏ 2 model liên tiếp. Kết quả của A đọc bằng `git fetch` rồi `git show origin/codex/lifemate-autopilot:research/lifemate/experiments.jsonl`.

### B5. Hết việc
Khi hết job, hết biến thể hợp lý, hoặc mọi tài khoản còn dưới 3 giờ: viết `research/lifemate/train-report-v7.md` thật ngắn, nhắn người dùng ≤ 10 dòng, giữ lịch mỗi giờ. Sau khi quota reset thì tiếp tục B4.

## 3. Luật giữ nguyên

- Dữ liệu train chỉ lấy từ partition train gốc. Checkpoint chọn bằng heldout của train, không dùng dev-A/B, validation hay public. LLM < 5B, tổng < 6B, đếm bằng tensor thật.
- Chỉ dùng acc2, acc4, acc5 (acc2 thì theo `accounts.json`). Không ghi BEST. Mỗi tài khoản chỉ chạy một job GPU một lúc. Không gửi job dài cho tài khoản còn dưới 3 giờ.
- Chạy preflight bốn bố cục trước mỗi lần push. Mọi thứ để private, và nhắc người dùng thêm group "Zalo AI Challenge 2026" cho từng notebook hoặc dataset mới.
- Mỗi run một dòng `research/lifemate/experiments-train.jsonl` với `platform=kaggle`.
- HANDOFF-train ≤ 50 dòng, tiếng Việt có dấu cách bình thường, câu đầy đủ.
- Trước mỗi commit có code: chạy unittest và Ruff. Không commit trọng số, dữ liệu, token. Không ghi đường dẫn tuyệt đối. Không merge `main`, không force-push, không chi tiền, không dùng helper, subagent hay trình duyệt.
