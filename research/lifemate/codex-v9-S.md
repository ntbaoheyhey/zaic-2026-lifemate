# LifeMate v9 — Phiên S (ngắn hạn): tạo submission public bằng cấu hình tốt nhất hiện có

> Chạy trong một **chat Codex mới**, ở **worktree riêng** để không đụng P (repo chính) và R (`.worktrees/train`). Xong việc thì phiên này kết thúc. Lưu prompt vào `research/lifemate/codex-v9-S.md` trong worktree của S.

## 0. Vai trò và chỗ làm
1. Từ repo chính, chạy `git fetch` rồi `git worktree add .worktrees/sub -b codex/lifemate-submission origin/codex/lifemate-autopilot`. Nếu nhánh đã có thì checkout nhánh đó. Mọi lệnh git của S đều chạy trong `.worktrees/sub`.
2. Không sửa file của P hay R, không sửa BEST, không merge vào nhánh khác. Phần dùng chung chỉ có `outputs/handoff/kaggle-claims.json`, theo đúng cơ chế mkdir lock của v7.2.
3. Không bật lịch. Không kết thúc lượt khi job còn chạy: `sleep 600` rồi kiểm status, mỗi lần một dòng.

## 1. Cấu hình submission (tốt nhất hiện có)

- **ASR:** ASR2 FP16 (Qwen3-ASR-0.6B fine-tune, checkpoint 792), giống BEST.
- **LLM:** LLM main fine-tune, checkpoint-000200, bản FP16 đã gộp và đã kiểm tra. Lấy nguồn private, hash và metadata từ `outputs/handoff/candidates.json` → `submission_requests[]` (id `user-main-ft-submission-01`) → `verified_export`. Dùng nguồn trên Kaggle (`kernel_sources` hoặc dataset), **không tải 9 GB về Mac**.
- **Agent:** giống hệt BEST: C1 + L3 + E5 (few-shot 2048) + L5, watchdog 30 giây.
  - Dùng E5 vì main được train với prompt có E5.
  - **Không bật** hạn mềm hay FLA conv: cả hai đều đã bị loại.
- **Runtime:** đúng runtime của pipeline-01, gồm cùng version pip và T4×2 FP16. Lấy notebook `notebooks/pipeline-01/` làm gốc, **chỉ đổi LLM**. Có thể dùng `scripts/prepare_merged_llm_audio.py` nếu script hỗ trợ split public.

Ghi rõ trong mô tả: cấu hình này **chưa được đánh giá trên dev-A Kaggle**. Phiên P đang chạy đánh giá đó (V2). Đây là submission theo yêu cầu trực tiếp của người dùng, không phải BEST.

## 2. Các bước
1. **Kiểm nguồn:**
   - hash của model đã gộp khớp `verified_export`;
   - đếm tensor: LLM 4.539.265.536, tổng với ASR < 6B;
   - license của base Qwen3.5-4B và ASR giữ như pipeline-01.
2. **Chuẩn bị notebook** `lifemate-sub-main-e5`:
   - input public (634 mẫu, chỉ input + audio + environment);
   - chia **3 phần** khoảng 212 mẫu, mỗi phần một notebook, để chạy song song trên 3 tài khoản;
   - giới hạn mỗi phần 12.600 giây.
3. **Kiểm trước khi push:** dry-run CPU 2 mẫu trên Mac với đúng requirements Kaggle, cấu trúc thôi, không nạp model lớn. Sau đó preflight 4 bố cục.
4. **Smoke:** chạy 5 mẫu public trên 1 tài khoản (claim trước). PASS khi đủ 5 dòng, 0 lỗi, đúng format.
5. **Chạy 3 phần:**
   - claim 3 tài khoản rảnh có quota cao nhất, mỗi tài khoản phải còn ít nhất 3,5 + 3 giờ GPU;
   - **S giữ tối đa 3 tài khoản**, không đụng claim của P hay R;
   - mọi notebook và dataset để private.
6. **Gom kết quả:**
   - tải output nhẹ của 3 phần, ghép đủ 634 ID (không trùng, không thiếu);
   - phần nào lỗi thì chạy lại **chỉ các ID thiếu**;
   - chạy `make_submission.py` rồi `validate_submission.py`, phải PASS;
   - lưu vào `outputs/submissions/sub-main-e5-01/submission.jsonl`, kèm `summary.json` gồm cấu hình, hash, số timeout, số mẫu zero-call và giờ GPU.
7. **Ghi chép:**
   - mỗi run (smoke và từng phần) đúng một dòng `research/lifemate/experiments-submission.jsonl`;
   - thêm một dòng vào `public-submissions.md` trên nhánh của S;
   - đánh dấu `user-main-ft-submission-01` là `"status": "done-by-S"` cùng đường dẫn tương đối, ghi theo cách atomic, chỉ sửa đúng mục này;
   - đổi claim sang `done`.
8. **Báo người dùng** (≤ 8 dòng):
   - đường dẫn file để upload;
   - số timeout và số mẫu zero-call (so với pipeline-01: 59 và 58 trên 634);
   - nhắc rằng điểm dev-A sẽ do P báo;
   - nhắc share các notebook và dataset mới cho group **"Zalo AI Challenge 2026"** (quyền xem).
9. Commit và push nhánh `codex/lifemate-submission`. Mở PR nháp vào `codex/lifemate-autopilot`. Kết thúc phiên.

## 3. Luật
- Không đưa nhãn, `final_state`, dev-B hay validation lên Kaggle.
- Không đọc prediction public để tuning. Một ToolEnv mỗi mẫu.
- Không chạy model trên Mac.
- Không nộp portal, không upload Drive, không merge `main`, không force-push, không dùng helper, subagent hay trình duyệt, không ghi đường dẫn tuyệt đối.
- Kiểm `df` trước khi tải output theo `research/lifemate/disk-policy.md`.
- Trước mỗi commit có code: unittest + Ruff.
