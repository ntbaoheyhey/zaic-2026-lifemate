# LifeMate v7.1 — Phiên A (đánh giá trên Kaggle acc1): nhắc lại vai trò và việc tiếp theo

> Soạn ngày 04/11/2026 lúc 09:05 VN sau khi kiểm repo (A `9fad8e8`, B `948396e`, C `199885f`), `HANDOFF.md`, `HANDOFF-train.md`, `HANDOFF-deploy.md`, `outputs/BEST.json`, `outputs/handoff/*.json`. Người soạn không chạy model; kiểm lại mọi số trước khi dựa vào.

## 0. Bạn là ai

Bạn là **Phiên A** của LifeMate, làm trong **thư mục repo chính**, nhánh `codex/lifemate-autopilot`. Hai phiên khác chạy song song: **B** (train, `.worktrees/train`, Kaggle acc2/acc4/acc5) và **C** (deploy, `.worktrees/deploy`, Kaggle acc3). Đây là yêu cầu tiếp tục mới của người dùng: đặt `user_paused=false`.

Luật nền vẫn là `research/lifemate/codex-v7-A.md` cộng `research/lifemate/codex-v7-kaggle-follow-up.md`. Prompt này ghi đè chỗ nào nói khác. Lưu nó vào `research/lifemate/codex-v7.1-A.md` và thêm một dòng vào `AGENTS.md`.

**Quy tắc Kaggle trước:** mọi lượt chạy model (gold, audio, ASR, dev-B, validation, public) đều chạy trên Kaggle. Mac chỉ dùng cho git, code, test + Ruff, preflight, đóng gói, gọi Kaggle CLI và chấm điểm từ prediction đã tải về. Mac chỉ được chạy model khi Kaggle bị chặn thật (mọi tài khoản của bạn hết giờ, hoặc Kaggle lỗi liên tục quá 2 giờ), và phải ghi lý do vào HANDOFF trước.

**Giữ phiên chạy khi người dùng ngủ:** không kết thúc lượt khi còn task. Lúc chờ Kaggle thì `sleep 600` rồi `kernels status`, mỗi lần in một dòng. Bật lại lịch A mỗi giờ (đúng một lịch), với nội dung: đọc `AGENTS.md`, `HANDOFF.md`, state, rồi tiếp tục `research/lifemate/codex-v7.1-A.md` nếu không có lệnh dừng. Người dùng nhắn "dừng" thì dừng lịch và dừng phiên, không huỷ job Kaggle.

## 1. Trạng thái lúc soạn

- **BEST** = C1+L3+E5+L5+ASR2 (ASR fine-tune vòng 2, checkpoint 792). Trên Mac: audio **18,28** (trước đó 14,82), gold 32,43. Số Mac nay chỉ còn là lịch sử.
- **Kaggle T4 chưa có mốc hợp lệ cho BEST.** Số CUDA cũ của BEST trước khi có ASR2 (exact-cache, 152 audio): 12,72 điểm, 12/152 timeout. Smoke ASR2 20 mẫu: 3 timeout, P95 30,3 s.
- **Đang chạy:** `v7-a-pub-asr2-trial-01` trên **acc3** (người dùng cho phép chạy không qua cổng, chỉ một lần), push 08:51, smoke 5 rồi đủ 634 public, giới hạn 25.200 s.
- **LLM fine-tune bản nhanh** (`llm-ft-fast-01`, checkpoint 131, heldout loss 0,0884) đã xong **nhưng chưa đánh giá**. Đây là việc có thể tăng điểm nhiều nhất còn lại.
- LLM bản chính (acc4, cap 8.072) đến 06:11 mới ở 108/307 update, đang chạy.
- Ngân sách: dev-B 2/6, validation 0/2.

## 2. Việc cần làm (theo thứ tự)

### A0. Hoàn tất bản public thử trên acc3
Theo dõi đến khi xong. Tải kết quả, rồi chạy `make_submission.py` và `validate_submission.py`, phải PASS. Mô tả phải ghi rõ đây là bản chưa qua cổng CUDA. Thêm vào `public-submissions.md`, nhắn người dùng ≤ 8 dòng (đường dẫn, số timeout, số mẫu 0 call so với `pub-l5-01`: 5 và 149). Xong thì ghi vào `outputs/handoff/accounts.json` rằng acc3 đã trả lại cho C. Không đọc prediction public để tìm lỗi.

### A1. Mốc Kaggle cho BEST (acc1, làm ngay, song song với A0)
Gói `outputs/kaggle/v7-c-asr2-a152-01` (C đã soạn, dataset private READY trên acc1) là đúng BEST: ASR2 FP16, LLM gốc. Chạy preflight bốn bố cục, rồi push trên **acc1**, đủ 152 dev-A audio, T4×2, FP16, watchdog 30 s. Tải về, chấm local. Đây là **control Kaggle** cho mọi so sánh sau. Ghi kết quả vào `outputs/handoff/cuda.json` để C dùng làm cổng, không chạy trùng.

### A2. Đánh giá LLM fine-tune bản nhanh (acc1, ngay sau A1)
Cùng gói với A1, **chỉ đổi LLM**: base Qwen3.5-4B cộng adapter `llm-ft-fast-01`. Nạp adapter bằng PEFT ngay trong notebook, lấy từ output kernel train của acc2 (`v6-ft-fast-epoch-01`, checkpoint 131) qua `kernel_sources`, hoặc từ `kaggle_source` mà B ghi trong `models.json`. Không tải 9 GB về Mac. Kiểm hash adapter, đếm tensor (LLM < 5B, tổng < 6B). Chạy đủ 152 audio, so cặp với A1 theo luật v7 mục 2 (delta > 0 và cận dưới CI95 > 0, hoặc delta ≥ +2; empty giảm không quá 2 mẫu; timeout tăng không quá 3). Giữ thì cập nhật cả hai bản BEST (`llm.adapter`, `kaggle_source`), rồi ghi yêu cầu public vào `outputs/handoff/public-requests.json` để C tạo.

### A3. Model mới từ B
Mỗi khi `outputs/handoff/models.json` có model mới kèm `kaggle_source` (LLM bản chính, ASR mới, bản có thêm ví dụ ASR): đánh giá giống A2 trên acc1, so với BEST hiện tại trên Kaggle. Đánh giá theo thứ tự B giao.

### A4. Sửa lỗi gọi thiếu call đọc (khi acc1 rảnh)
Trên dev-A audio: trong 26 mẫu khớp state nhưng chưa đủ điểm, 14 mẫu gọi ít call hơn gold. Phân tích trên dev-A gold và train (CPU nhẹ, từ prediction đã có), rồi thử một thay đổi chung, mặc định tắt, có test, chạy trên Kaggle acc1. Không lặp lại những hướng đã bỏ: R1, E9, E10, E6, L4, E2n, E3n, L1, A2-context.

### A5. Dev-B và validation (trên Kaggle acc1)
Khi BEST trên Kaggle hơn control A1 ít nhất +3 điểm: chạy dev-B audio cho cặp (một lần dùng). Khi B không còn model đang train và A3 đã đo hết: validation cho tối đa 2 ứng viên, mỗi ứng viên một lần, ghi journal trước. Ghi ứng viên cuối vào `outputs/BEST.json` với `"final_candidate": true`. Dataset chỉ chứa input + audio + environment, private, chấm local.

### A6. Merge
Khi BEST đổi, `git merge` nhánh `origin/codex/lifemate-train` và `origin/codex/lifemate-deploy` vào nhánh của bạn (merge, không rebase), chạy test + Ruff, push, cập nhật PR #7.

## 3. Luật giữ nguyên

Luật thi: không nhãn trong input; train, few-shot chỉ dùng partition train; một ToolEnv mỗi mẫu; LLM < 5B, tổng < 6B; không hard-code dữ liệu dev; không tinh chỉnh theo public. Không làm: merge `main`, force-push, chi tiền, để dataset hay notebook public, nộp portal, upload Drive, dùng helper hay subagent, điều khiển trình duyệt. Chỉ dùng acc1, cộng acc3 khi C ghi nhường trong `accounts.json`. Mỗi tài khoản chạy một job GPU một lúc. Notebook mới phải nhắc người dùng thêm group "Zalo AI Challenge 2026". Mỗi run có đúng một dòng journal. HANDOFF ≤ 60 dòng, tiếng Việt có dấu cách bình thường, câu đầy đủ, viết theo mẫu của v7. Trước mỗi commit có code: chạy unittest và Ruff. Không ghi đường dẫn tuyệt đối.
