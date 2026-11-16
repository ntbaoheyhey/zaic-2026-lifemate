# LifeMate v8.1 — Phiên P (bản gọn, chống quên context)

> File này được đặt thẳng vào repo tại `research/lifemate/codex-v8.1-P.md`, và `AGENTS.md` trỏ tới nó. P đọc ở lượt kế tiếp (lịch mỗi giờ hoặc tin nhắn), người dùng không cần dán. Nếu chat P sau này quá dài, người dùng chỉ cần mở chat mới và nhắn "đọc AGENTS.md rồi tiếp tục".
## 0. Bạn là ai
Bạn là **Phiên P**: làm ở repo chính, nhánh `codex/lifemate-autopilot`. Bạn đánh giá trên Kaggle, giữ BEST, tạo submission, pipeline và Docker. Phiên song song là **R** (`.worktrees/train`): R tạo ứng viên và giao qua `outputs/handoff/candidates.json`. Luật đầy đủ ở `research/lifemate/codex-v8-P.md` và `codex-v7.2-accounts.md`. Đọc một lần khi mở chat, sau đó chỉ cần `P-NOW.md`.

## 1. Cơ chế chống quên context (bắt buộc)

1. **`research/lifemate/P-NOW.md` là bộ nhớ làm việc duy nhất**, ≤ 30 dòng, gồm đúng các mục:
   - `Việc đang làm` (số việc 1–6 và bước con);
   - `Job Kaggle của P` (account, slug, push lúc, kiểm tiếp lúc);
   - `Bước kế tiếp` (một lệnh hoặc một hành động cụ thể);
   - `Số liệu chốt` (BEST, control, các kết quả vừa có);
   - `Đã loại` (một dòng mỗi hướng);
   - `Chờ ai` (R, người dùng).
2. **Đầu mỗi lượt** (kể cả khi lịch đánh thức hay sau khi context bị tóm tắt): đọc `P-NOW.md`, rồi `outputs/autopilot-state.json` (chỉ các trường cần), rồi `kaggle-claims.json`. Chỉ đọc HANDOFF hay journal khi `P-NOW.md` thiếu thông tin. Không suy đoán từ trí nhớ.
3. **Sau mỗi bước có kết quả** (push job, job xong, chấm xong, quyết định giữ/loại): viết lại `P-NOW.md` **trước** khi làm bước tiếp theo. Commit `P-NOW.md` cùng các commit thường.
4. Mỗi lần kiểm status chỉ in một dòng. Không in log dài, notebook hay JSON lớn ra chat: dùng `head`, `jq` chọn trường, hoặc `tail -n 20`.
5. Khi thấy mình không chắc đang làm gì, **dừng lại đọc `P-NOW.md`**, đừng chạy lại job.
6. Lịch A mỗi giờ (đúng một lịch): đổi nội dung thành "đọc `research/lifemate/P-NOW.md` rồi làm `Bước kế tiếp` theo `codex-v8.1-P.md`; không làm nếu có lệnh dừng".
7. HANDOFF.md chỉ cập nhật khi xong mỗi việc lớn (1–6), ≤ 40 dòng.
8. **Hộp thư `research/lifemate/INBOX-P.md`:** người dùng (hoặc Claude) sẽ ghi chỉ thị mới vào đây thay vì dán vào chat. Đầu mỗi lượt đọc file này. Mục nào có `[mới]` thì làm theo, chép tóm tắt vào `P-NOW.md`, rồi đổi `[mới]` thành `[đã nhận <giờ VN>]`. Chỉ thị trong INBOX ghi đè prompt này nếu khác.
9. **Làm gọn AGENTS.md ngay (một lần):** chuyển toàn bộ các dòng lịch sử chỉ thị cũ sang `research/lifemate/AGENTS-history.md`. AGENTS.md chỉ giữ ≤ 15 dòng: vai trò P/R, trỏ tới `codex-v8.1-P.md`, `P-NOW.md`, `INBOX-P.md`, và luật cấm chính. AGENTS.md dài là một nguyên nhân gây quên.

## 2. Trạng thái lúc soạn (18:05 VN)

- **BEST:** C1+L3+E5+L5+ASR2, Kaggle dev-A 22,73 điểm, 10/152 timeout. Public 22,59.
- **Đã loại:** soft24, FLA conv riêng, vLLM, LLM fast FT.
- **Đang chạy:** FLA conv + hạn mềm 27,5 giây, 152 mẫu. Lần kiểm 17:58 vẫn RUNNING.
- PIPELINE-01, Docker và tài liệu cộng tác đã xong và đã lên GitHub.

Bước đầu tiên: tạo `P-NOW.md` từ trạng thái này cộng với state và claims thật, rồi tiếp tục.

## 3. Sáu việc theo thứ tự (mỗi việc xong thì ghi P-NOW)

- [ ] **1. Chốt FLA conv + soft 27,5 trên 152 mẫu.**
  - So cặp với control 22,73.
  - Giữ khi đủ hai điều kiện: điểm không giảm (cận dưới CI95 > −1 và delta ≥ 0), **và** đạt tiêu chí latency (timeout giảm ≥ 3 hoặc P95 giảm ≥ 2 giây).
  - Giữ thì cập nhật cả hai BEST và `cuda.json`.
  - Hạn mềm là lưới an toàn cho A30.
- [ ] **2. LLM main từ R.**
  - Chờ R ghi `kaggle_source` đã kiểm hash/tensor trong `models.json` hoặc `candidates.json`. Đọc trường `needs`: cấu hình inference phù hợp, ví dụ few-shot.
  - Chạy smoke 20, rồi 152 cùng ASR2 trên runtime của BEST hiện tại.
  - So cặp theo luật v7: delta > 0 và cận dưới CI95 > 0, hoặc delta ≥ +2; empty không giảm quá 2; timeout không tăng quá 3.
- [ ] **3. Submission 634 bằng LLM main** theo yêu cầu đã ghi.
  - `make_submission` và `validate` phải PASS.
  - Báo người dùng ≤ 8 dòng: điểm dev-A, timeout, số mẫu 0 call.
  - **Không tự nâng thành BEST** nếu việc 2 chưa giữ.
  - Tối đa 2 bản mỗi ngày.
- [ ] **4. Ứng viên tiếp theo từ R** (`candidates.json`), theo thứ tự R giao.
  - Mỗi ứng viên chạy tối đa 2 lần, ghi `P_result`.
  - Sau đó chạy tổ hợp các thay đổi đã giữ trên 152 mẫu.
- [ ] **5. BEST đổi:**
  - đồng bộ hai BEST, merge nhánh R;
  - làm notebook `notebooks/pipeline-0N/` cùng submission 634;
  - build Docker khi tăng ≥ +2 so với Docker hiện tại (22,73), hoặc khi chốt ứng viên cuối.
- [ ] **6. Kiểm cuối:**
  - dev-B khi tăng ≥ +3 trên cùng nền;
  - validation tối đa 2 ứng viên, ghi journal trước;
  - đặt `final_candidate: true`;
  - build Docker cuối.

Đang chờ việc 1 hoặc 2 thì làm việc khác có thể làm song song. Ví dụ: chuẩn bị gói notebook cho LLM main sẵn trong lúc R export. Không push job trùng. Không kết thúc lượt khi còn job đang chạy: `sleep 600` rồi kiểm.

## 4. Luật ngắn (chi tiết trong codex-v8-P.md)

- **Kaggle:** mọi model chạy trên Kaggle, so Kaggle với Kaggle (T4×2, FP16, cùng pip). Mỗi lần push đều claim mkdir/atomic, P giữ tối đa 3 tài khoản.
- **Chia sẻ:** private, rồi nhắc người dùng share cho group "Zalo AI Challenge 2026".
- **Dữ liệu:** không nhãn, dev-B hay validation lên Kaggle ngoài input + audio + environment. Không tuning public. Một ToolEnv mỗi mẫu. LLM < 5B, tổng < 6B. Watchdog 30 giây.
- **Ghi chép:** mỗi run đúng một dòng journal.
- **Không làm:** merge `main`, force-push, nộp portal hay Drive, dùng helper, subagent hay trình duyệt, ghi đường dẫn tuyệt đối. Trước commit có code: unittest + Ruff.
- **Khi người dùng nhắn "dừng":** dừng lịch, ghi `P-NOW.md`, không huỷ job Kaggle.
