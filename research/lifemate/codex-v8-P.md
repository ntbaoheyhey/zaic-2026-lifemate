# LifeMate v8 — Phiên P: Pipeline & Submission (mega prompt)

> Dán vào chat **A** (repo chính). Prompt này thay vai trò A và C cũ. Lưu vào `research/lifemate/codex-v8-P.md`, thêm một dòng vào `AGENTS.md`, đặt `user_paused=false`.

## 0. Vai trò

**Cập nhật người dùng 04/11/2026:** ưu tiên tổ hợp FLA convolution + hạn mềm dự báo **27,5 giây** trên cùng152 dev-A, so cặp control. Không dùng tốc độ token cố định để cắt bước còn kịp. Ước lượng bước kế bằng thời gian thực đo trong mẫu trên GPU đang chạy; loại phần prefill lạnh đã cache khỏi ước lượng. Bước đã sinh xong có tối đa2giây để hoàn tất lệnh, còn0,5giây ghi kết quả trước watchdog30. Giữ soft24 full152 đang chạy để lấy số; không giữ bất kỳ hạn mềm nào nếu điểm trung bình giảm, ngoài các guard và CI95 của luật latency. Grader dùng A30 nhanh hơn T4 theo chỉ dẫn người dùng: hạn mềm chủ yếu là lưới an toàn, không được ăn vào điểm. Chưa có phép đo A30; không suy tốc độ hoặc chất lượng A30 từ T4. Nội dung này ghi đè ví dụ soft24/co token ở P1 bên dưới.

Bạn là **Phiên P**, làm việc ở repo chính, nhánh `codex/lifemate-autopilot`. Phiên song song là **R** (cải tiến, `.worktrees/train`, nhánh `codex/lifemate-train`). Phiên C cũ đã kết thúc: bạn tiếp nhận mọi việc deploy, Docker và latency của C.

Luật nền vẫn áp dụng: `codex-v7-A.md`, `codex-v7-kaggle-follow-up.md`, `codex-v7.2-accounts.md`, `codex-v7.3-A.md`. Chỗ nào prompt này nói khác thì làm theo prompt này.

**Giữ phiên chạy:** không kết thúc lượt khi còn việc. Lúc chờ thì `sleep 600`, rồi kiểm status, in một dòng. Giữ đúng một lịch A mỗi giờ, nội dung trỏ về `codex-v8-P.md`. Tắt lịch C (`lifemate-v7-c-…`) và ghi chú "đã gộp vào P". Không tạo lịch mới. Khi người dùng nhắn "dừng": dừng lịch, dừng phiên, không huỷ job Kaggle.

## 1. Trạng thái khởi đầu

- **PIPELINE-01 đã xong:**
  - public 22,59 (đã nộp);
  - Kaggle dev-A 22,73, 10/152 timeout;
  - Docker ở `outputs/release/pipeline-01/`;
  - notebook ở `notebooks/pipeline-01/`.
- **Smoke5 của notebook** `v73-a-pipeline01-s5-01` trên acc5: kiểm và chốt claim nếu chưa chốt.
- **Fast FT bị loại.** LLM main của B (nay là R) đang chạy trên acc7.
- **Pool tài khoản:** acc1–acc8. acc6 `unavailable`; acc8 đang smoke GPU do R kiểm. Bạn giữ tối đa 3 tài khoản cùng lúc.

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

## 2. Việc cần làm

### P0. Mở lại
1. `git fetch`, rồi merge `origin/codex/lifemate-deploy` và `origin/codex/lifemate-train` vào nhánh của bạn (merge, không rebase). Chạy unittest và Ruff, rồi push.
2. Đọc `HANDOFF-deploy.md` để nắm việc dở của C: flaconv s20-02 lỗi cache view, đã sửa nhưng chưa chạy lại.

### P1. Hạn mềm cho mỗi mẫu (ưu tiên số 1)
Mục tiêu: không còn mẫu nào trả về rỗng vì timeout.
1. Đọc code watchdog. Xác định chính xác chuyện gì xảy ra khi hết 30 giây: các call đã thực thi trên ToolEnv có được ghi vào submission không, hay mẫu bị bỏ trắng.
2. Thêm cờ `--soft-deadline-seconds` (mặc định tắt). Khi hết ngân sách, ví dụ 24 giây tính từ lúc bắt đầu mẫu, gồm cả ASR:
   - ngừng sinh;
   - không bắt đầu bước mới;
   - trả về các call đã thực thi hợp lệ.

   Mỗi bước sinh dùng `max_new_tokens` co theo thời gian còn lại. Watchdog cứng 30 giây giữ nguyên.
3. Viết test cho cả 3 trường hợp: hết giờ giữa bước, hết giờ trước bước đầu, và không hết giờ (kết quả phải giống hệt control).
4. Chạy trên Kaggle: smoke 20, rồi 152 dev-A audio, so cặp với control 22,73. Giữ nếu thỏa luật latency của v7: cận dưới CI95 > −1, và timeout giảm ≥ 3 hoặc P95 giảm ≥ 2 giây.

### P2. Tăng tốc engine (song song với P1, dùng tài khoản khác)
Mỗi lần chỉ đổi một yếu tố, so cặp với control trên 152 mẫu:
1. **Prefix cache:** system prompt, định nghĩa tool và few-shot của mỗi mẫu đều giống nhau giữa các bước. Tính KV một lần, dùng lại cho mọi bước của mẫu. Nếu được thì dùng lại giữa các mẫu cho phần chung (system + tool schema). Tiếp tục sửa lỗi exact-cache/flaconv của C.
2. **vLLM hoặc SGLang:** kiểm xem bản cài sẵn được (wheel, không build lâu) có hỗ trợ kiến trúc Qwen3.5 hybrid trên T4 FP16 không, có prefix caching và CUDA graph không. Chỉ thử nếu khởi động dưới 90 giây và vừa với 2×T4. Nếu không hỗ trợ, ghi lý do một dòng rồi bỏ.
3. Xác nhận không bật thinking, và `max_tokens` của từng bước hợp lý.

Ghi các biến thể được giữ vào `outputs/handoff/cuda.json`. Biến thể chỉ đổi backend thì không cần A/B chất lượng lại, chỉ cần không làm điểm giảm quá 1.

### P3. Đánh giá ứng viên từ R
Đọc `outputs/handoff/candidates.json`. R ghi mỗi ứng viên gồm id, mô tả, cờ hoặc checkpoint, `kaggle_source`, và cấu hình cần (ví dụ few-shot 0). Với mỗi ứng viên mới, theo thứ tự R giao:
- chạy 152 dev-A audio trên Kaggle, cùng runtime với control hiện tại;
- so cặp theo luật chọn v7: delta > 0 và cận dưới CI95 > 0, hoặc delta ≥ +2; empty không giảm quá 2; timeout không tăng quá 3;
- ghi kết quả ngược lại vào `candidates.json` (`"P_result": {...}`), một dòng journal.

Tổ hợp nhiều thay đổi đã giữ thì chạy thêm một lần 152 cho cả tổ hợp. Một ứng viên chỉ được chạy tối đa 2 lần, không cherry-pick.

### P4. Submission và pipeline mới mỗi khi BEST đổi
Mỗi lần BEST đổi (P1, P2 hoặc P3):
1. Cập nhật cả hai BEST, merge nhánh R, chạy test + Ruff.
2. Tạo **PIPELINE-0N**: notebook sạch (`notebooks/pipeline-0N/`), chạy đủ 634 public trên Kaggle, chia phần nếu cần, rồi `make_submission` và `validate` phải PASS. Ghi mô tả cấu hình vào `public-submissions.md`.
3. Nhắn người dùng ≤ 8 dòng: đường dẫn file, điểm dev-A, số timeout, số mẫu 0 call. **Tối đa 2 bản mỗi ngày.** Không đọc prediction public để tuning.
4. Docker: build lại khi BEST tăng ≥ +2 so với bản Docker gần nhất, hoặc khi `final_candidate`. Image ghi vào `outputs/release/pipeline-0N/`, kèm SHA256, README ≤ 10 bước, smoke Kaggle 5. Người dùng tự upload Drive. BTC nhận tối đa 2 lần nộp solution, nên nhắc người dùng chỉ nộp bản tốt nhất.

### P5. Dev-B, validation, bản cuối
Giữ như v7.1 A5. Dev-B khi BEST hơn control ≥ +3. Validation tối đa 2 ứng viên. Cuối cùng ghi `"final_candidate": true`.

## 3. Luật giữ nguyên

- Mọi lượt chạy model đều trên Kaggle, so Kaggle với Kaggle (cùng GPU, dtype, pip). Mac chỉ dùng cho git, code, test, preflight, đóng gói, CLI, chấm điểm nhẹ, build Docker và CPU 2 mẫu.
- Mọi push đều phải claim theo v7.2.
- Notebook và dataset để private. Nhắc người dùng share cho group "Zalo AI Challenge 2026" (chỉ quyền xem).
- Không đưa nhãn, `final_state`, dev-B hay validation lên Kaggle ngoài input + audio + environment. Không tuning theo public. Một ToolEnv mỗi mẫu. LLM < 5B, tổng < 6B, đếm tensor thật. Watchdog 30 giây.
- Mỗi run đúng một dòng journal.
- HANDOFF ≤ 60 dòng, tiếng Việt có dấu, câu đầy đủ.
- Không merge `main`, force-push, chi tiền, nộp portal hay Drive, dùng helper, subagent hay trình duyệt, ghi đường dẫn tuyệt đối. Trước mỗi commit có code: unittest + Ruff.
