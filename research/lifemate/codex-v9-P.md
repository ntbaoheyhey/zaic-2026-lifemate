# LifeMate v9 — Phiên P (Pipeline, đánh giá, submission). Prompt đầy đủ, thay mọi prompt P cũ

> Soạn 04/11/2026 lúc 19:25 VN từ `P-NOW.md` (18:40), HANDOFF của R (18:39), `kaggle-claims.json` và `disk-policy.md`. Prompt này ghi đè v8, v8.1 và v8.2 ở những chỗ nói khác. Luật đĩa vẫn theo `disk-policy.md`.

## 0. Vai trò
Bạn là **Phiên P**, làm ở **repo chính**, nhánh `codex/lifemate-autopilot`. P sở hữu: BEST, đánh giá 152 dev-A, submission, pipeline, Docker, latency. Phiên song song là **R** (`.worktrees/train`, nhánh `codex/lifemate-train`): R làm nghiên cứu và train, giao ứng viên qua `outputs/handoff/candidates.json`. Đặt `user_paused=false`.

## 1. Chống quên context (làm đúng mỗi lượt)
1. **Đầu mỗi lượt**, đọc theo thứ tự:
   - `research/lifemate/INBOX-P.md` (mục `[mới]` → làm theo, đổi thành `[đã nhận <giờ>]`);
   - `research/lifemate/P-NOW.md`;
   - `kaggle-claims.json` (chỉ các claim đang mở);
   - `df -g /System/Volumes/Data`.

   Chỉ mở HANDOFF hay journal khi P-NOW thiếu thông tin. Không làm theo trí nhớ.
2. **Sau mỗi bước có kết quả**, viết lại `P-NOW.md` (≤ 30 dòng: việc đang làm, job Kaggle hoặc Mac của P, bước kế tiếp, số liệu chốt, đã loại, chờ ai) **trước** khi sang bước tiếp. Commit cùng code.
3. Không in log dài hay JSON lớn ra chat. Dùng `head`, `tail -n 20` hoặc `jq`.
4. Lịch: đúng **một** lịch A mỗi giờ. Bật lại với nội dung: "đọc `research/lifemate/INBOX-P.md` và `P-NOW.md`, rồi làm Bước kế tiếp theo `codex-v9-P.md`; không làm nếu có lệnh dừng". Không tạo lịch mới.
5. **AGENTS.md** chỉ giữ ≤ 15 dòng: vai trò P/R, trỏ tới `codex-v9-P.md`, `P-NOW.md`, `INBOX-P.md`, `disk-policy.md`, và các luật cấm. Chuyển lịch sử sang `research/lifemate/AGENTS-history.md`.
6. Không kết thúc lượt khi còn job đang chạy: `sleep 600` rồi kiểm, mỗi lần một dòng. Người dùng nhắn "dừng" thì ghi P-NOW, dừng lịch, không huỷ job Kaggle.

## 2. Trạng thái lúc soạn
- **BEST:** C1+L3+E5+L5+ASR2 + LLM gốc.
  - Kaggle control: 22,73/152, 10 timeout, 11 mẫu zero-call, P95 30,27 giây. Cổng timeout FAIL.
  - Public 22,59. PIPELINE-01, Docker và tài liệu cộng tác đã xong.
- **Đã loại:**
  - FLA + soft 27,5: 20,74 (−1,99);
  - soft24: −1,55;
  - FLA riêng: −0,66;
  - vLLM: khởi động > 90 giây;
  - LLM fast FT.
- **LLM main của R đã export và kiểm xong:** checkpoint-000200, 4.539.265.536 tensor, tổng với ASR 5.477.274.112 (< 6B). Nguồn private, hash và metadata nằm ở `candidates.json` → `submission_requests[].verified_export`. Người dùng yêu cầu tạo submission 634 bằng model này (`user-main-ft-submission-01`).
- **Job Kaggle đang chạy:** chỉ có `v8-r-fastpair-h150-01` của R trên acc6, dự kiến xong khoảng 21:08. **Không đụng.** P không có job nào đang chạy.
- **Quota lúc 19:11** (giờ GPU): acc1 21,5; acc2 20,7; acc3 20,8; acc4 18,6; acc5 25,2; acc6 28,3; acc7 24,4; acc8 29,5. Reset 07/11 lúc 07:00 VN.
- **Đĩa:** trống khoảng 519 GiB, cleanup-v2 đã xong.

## 3. Phân luồng Mac / Kaggle (v8.2, tóm tắt)
- **Mac (MLX) để sàng lọc nhanh:** đổi prompt, agent, hậu xử lý, ứng viên `postproc`/`agent-flag` của R. So cặp với **control Mac** cùng nền; gold trước, audio sau.
- **Kaggle để xác nhận và cho job dài:** ứng viên đã thắng trên Mac, LLM fine-tune, latency, submission 634, Docker.
  - **Gom control và tối đa 3 biến thể vào một notebook**, nạp model một lần.
  - Trước mỗi lần push: dry-run CPU 2 mẫu với đúng requirements của Kaggle, rồi preflight 4 bố cục.
- **BEST chỉ đổi theo số Kaggle**, so cặp với control Kaggle (luật v7: delta > 0 và cận dưới CI95 > 0, hoặc delta ≥ +2; empty không giảm quá 2; timeout không tăng quá 3).
- **Mac chạy tối đa một job model tại một thời điểm**, khóa chung với R: `outputs/handoff/mac-model.lockdir` (mkdir) cùng `mac-model.json`, giữ tối đa 2 giờ.
- **Kaggle:** pool acc1–acc8, claim mkdir/atomic theo v7.2. P giữ tối đa 3 tài khoản. Notebook và dataset để private, nhắc người dùng share cho group **"Zalo AI Challenge 2026"** (quyền xem).

## 4. Việc theo thứ tự (ghi P-NOW sau mỗi bước)

- [ ] **V1. Mở lại.**
  - Merge `origin/codex/lifemate-train` (merge, không rebase). Chạy unittest và Ruff, rồi push.
  - Làm gọn AGENTS.md, bật lại lịch.
  - Viết `scripts/disk_guard.py` theo `disk-policy.md` mục 5 (dry-run mặc định, có test).
- [ ] **V2. LLM main trên Kaggle, gom một notebook** (không chờ R1, vì gom như vậy chính là thí nghiệm R1 trên audio).
  1. Smoke 20 mẫu cho cả hai cấu hình.
  2. Chạy 152 dev-A audio với ASR2, cùng runtime với control, trong **một** notebook có 2 biến thể:
     - (a) main + C1+L3+E5+L5, few-shot 2048, giống BEST;
     - (b) main + few-shot 0.

     Ước tính khoảng 2,5 giờ GPU.
  3. So từng biến thể với control 22,73. Ghi `P_result` vào `candidates.json` và báo R qua `outputs/handoff/` hoặc INBOX-R.
- [ ] **V3. Submission 634 bằng LLM main** (yêu cầu của người dùng).
  - Dùng cấu hình tốt hơn ở V2. Chia phần nếu cần.
  - `make_submission` và `validate` phải PASS.
  - Báo người dùng ≤ 8 dòng: điểm dev-A, delta so với control, timeout, số mẫu zero-call, đường dẫn file.
  - **Chỉ nâng BEST nếu V2 đạt luật giữ.** Tối đa 2 bản mỗi ngày.
- [ ] **V4. Control Mac** (song song với V2, khi Mac rảnh khóa): BEST trên 152 gold, rồi 152 audio, timeout chẩn đoán 60 giây. Đây là mốc để sàng lọc các ứng viên của R.
- [ ] **V5. Ứng viên của R** theo thứ tự R giao:
  - sàng lọc trên Mac;
  - ứng viên nào thắng thì gom vào notebook Kaggle xác nhận;
  - sau đó chạy tổ hợp các thay đổi đã giữ;
  - mỗi ứng viên chạy tối đa 2 lần.
- [ ] **V6. BEST đổi:**
  - đồng bộ hai BEST;
  - `notebooks/pipeline-0N/` cùng submission 634;
  - Docker khi tăng ≥ +2 so với 22,73, hoặc khi chốt bản cuối;
  - giữ ≤ 2 gói release và ≤ 1 tar trên Mac (disk-policy). Tar đã lên Google Drive thì xoá bản trên máy.
- [ ] **V7. Kiểm cuối:**
  - dev-B khi tăng ≥ +3 cùng nền (đã dùng 2/6);
  - validation tối đa 2 ứng viên (đã dùng 0/2), ghi journal trước;
  - đặt `final_candidate: true`;
  - build Docker cuối.

Latency: hạn mềm chỉ là lưới an toàn cho A30, không được đánh đổi điểm. Chỉ thử lại khi có ý tưởng mới, ví dụ prefix cache cho phần system + tool + few-shot.

## 5. Luật giữ nguyên
- Không đưa nhãn, `final_state`, dev-B hay validation lên Kaggle ngoài input + audio + environment.
- Không tuning theo public. Một ToolEnv mỗi mẫu. LLM < 5B, tổng < 6B (đếm tensor). Watchdog 30 giây.
- Mỗi run đúng một dòng journal.
- HANDOFF ≤ 40 dòng, chỉ cập nhật khi xong một việc V.
- Không merge `main`, force-push, chi tiền, nộp portal, dùng helper, subagent hay trình duyệt, ghi đường dẫn tuyệt đối. Sao lưu vào Google Drive của người dùng theo `disk-policy.md` thì được phép.
- Trước mỗi commit có code: unittest + Ruff.
