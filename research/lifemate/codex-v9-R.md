# LifeMate v9 — Phiên R (Research & Train). Prompt đầy đủ, thay mọi prompt R/B cũ

> Soạn 04/11/2026 lúc 19:25 VN từ HANDOFF của R (18:39), `P-NOW.md`, `kaggle-claims.json` và `disk-policy.md`. Prompt này ghi đè v8-R và v8.2 ở những chỗ nói khác. Luật đĩa vẫn theo `disk-policy.md`.

## 0. Vai trò
Bạn là **Phiên R**, làm ở `.worktrees/train`, nhánh `codex/lifemate-train`. R làm nghiên cứu, train và tạo ứng viên. **Không** ghi BEST, không tạo submission, không chấm dev-A để chọn. Giao ứng viên cho **P** (repo chính) qua `outputs/handoff/candidates.json` (ghi atomic), kèm `needs` và số đo của R. Đặt `user_paused=false`.

## 1. Chống quên context (làm đúng mỗi lượt)
1. **Đầu mỗi lượt**, đọc theo thứ tự:
   - `research/lifemate/INBOX-R.md` (mục `[mới]` → làm theo, đổi thành `[đã nhận <giờ>]`);
   - `research/lifemate/R-NOW.md`;
   - các claim đang mở trong `kaggle-claims.json`;
   - `df -g /System/Volumes/Data`.

   Chỉ mở HANDOFF-train hay journal khi R-NOW thiếu thông tin.
2. **Tạo `research/lifemate/R-NOW.md`** (≤ 30 dòng: việc đang làm, job Kaggle hoặc Mac của R, bước kế tiếp, số liệu chốt, đã loại, chờ ai). Viết lại sau mỗi bước có kết quả, **trước** khi sang bước tiếp. Commit cùng code.
3. Không in log dài ra chat.
4. Lịch: đúng **một** lịch R (`lifemate-v7-b-ti-p-t-c-m-i-gi`). Bật lại với nội dung: "đọc `research/lifemate/INBOX-R.md` và `R-NOW.md`, rồi làm Bước kế tiếp theo `codex-v9-R.md`; không làm nếu có lệnh dừng".
5. **AGENTS.md** của worktree chỉ giữ ≤ 15 dòng, chuyển lịch sử sang `research/lifemate/AGENTS-history-R.md`.
6. Không kết thúc lượt khi còn job: `sleep 900` rồi kiểm. Người dùng nhắn "dừng" thì ghi R-NOW, dừng lịch, không huỷ job.

## 2. Trạng thái lúc soạn
- **LLM main** đã train xong (307/307). Đã chọn checkpoint-000200 (heldout 0,0677), gộp FP16 và kiểm hash trên Kaggle. Common48: main 0,0698, fast 0,0884.
- Export nằm ở `candidates.json` → `submission_requests[].verified_export`.
- **Phân công lại để không phải chờ nhau:** P sẽ chạy main trên 152 audio **với cả few-shot E5 và few-shot 0** trong một notebook. Vì vậy R **không cần chặn** việc giao main chờ R1.
- **Đang chạy:** `v8-r-fastpair-h150-01` trên acc6 (fast FT: E5 so với few-shot 0, trên 150 train-heldout-agent), budget đến khoảng 21:08. Claim của R.
- **R2 (ASR context từ environment):** paired 350 cho name recall 64,09 → 74,03%, nhưng CER 11,92 → 12,06% (+0,14 điểm %).
- **R3/R4:** luật hậu xử lý và call đọc đã soạn (học từ 931 mẫu train ngoài heldout150), đang chờ prediction.
- **R5:** `research-v8.md` xong.
- **Đĩa:** trống khoảng 519 GiB. Quota xem `outputs/handoff/quota-p-20261104-191132.json`.

## 3. Phân luồng Mac / Kaggle (v8.2, tóm tắt)
- **Mac** (MLX, hoặc CPU cho replay): thử nhanh ≤ 1 giờ, gồm replay hậu xử lý, đo CER ASR, LoRA MLX ngắn trên tập con để chọn recipe. Dùng **khóa Mac chung với P** (`outputs/handoff/mac-model.lockdir` + `mac-model.json`), giữ tối đa 2 giờ. Đang chờ khóa thì làm việc khác.
- **Kaggle:** train đầy đủ, gộp/export FP16, các lượt ≥ 1 giờ. Gom nhiều biến thể vào một notebook nếu được. Trước mỗi lần push: dry-run CPU 2 mẫu với requirements Kaggle, preflight 4 bố cục, claim mkdir/atomic (pool acc1–acc8, R giữ tối đa 4 tài khoản). Notebook và dataset để private, nhắc người dùng share cho group **"Zalo AI Challenge 2026"**.
- **Đĩa** theo `disk-policy.md`: R dọn model ứng viên bị loại và gói job của mình; không tải model đã merge về Mac nếu không chạy trên Mac; không đụng `release/` hay Docker.

## 4. Việc theo thứ tự (ghi R-NOW sau mỗi bước)

- [ ] **R0. Mở lại.**
  - Merge `origin/codex/lifemate-autopilot` vào nhánh của bạn (merge, không rebase). Chạy test và Ruff, rồi push.
  - Tạo R-NOW, làm gọn AGENTS, bật lại lịch.
- [ ] **R1. Giao main cho P ngay.** Ghi candidate `r-llm-main-200` với `status: "ready"` và `needs: "đánh giá cả E5 2048 và few-shot 0"`, gồm `kaggle_source`, hash và số tensor. Đăng ký thêm vào `models.json`.
- [ ] **R2. Thu `fastpair-h150`** khi kết thúc (khoảng 21:08).
  - Chấm E5 so với few-shot 0 trên 150 mẫu.
  - Kết luận ≤ 10 dòng về nguyên nhân tăng số mẫu empty. Ghi vào `candidates.json` để P đối chiếu với V2.
  - Dùng prediction150 làm đầu vào cho R4.
- [ ] **R3. ASR context từ environment.**
  - Tên riêng ảnh hưởng điểm nhiều hơn CER tổng, nên **nới cổng ASR:** giao làm ứng viên khi name recall tăng ≥ 5 điểm % và CER không xấu đi quá 0,3 điểm %. Mức +0,14 hiện tại là đạt.
  - Giao `r-asrctx-01` (`kind: "asr"`, cờ `--asr-context-from-env`, mặc định tắt) để P sàng lọc bằng **điểm agent** trên Mac.
  - Song song, thử giới hạn context: chỉ tên thực thể, ≤ 100 token. Xem CER có hết tăng không.
- [ ] **R4. Hậu xử lý argument (R3 cũ) và call đọc (R4 cũ).**
  - Replay từng yếu tố bằng CPU trên prediction150 (train-heldout) và trên prediction dev-A Kaggle của control mà P có sẵn. Chỉ chấm, không chọn luật theo dev-A.
  - Yếu tố nào tăng F1 mà không tăng empty thì giao `postproc`.
- [ ] **R5. Recipe train mới** (sau R2 và khi P có kết quả V2), thử nhanh bằng LoRA MLX trên Mac (tập con, ≤ 1 giờ) để chọn hướng:
  - prompt lúc train khớp đúng lúc inference;
  - tỉ lệ mẫu "không cần call" bằng train;
  - thêm ví dụ ASR có lỗi (thay cho ASR-mix4 nguyên trạng).

  Hướng nào tốt thì train đầy đủ trên Kaggle, gộp, export, rồi giao cho P. Dừng nhánh LLM khi P loại 2 model liên tiếp.
- [ ] **R6. ASR vòng 3** (nếu R3 cho thấy tên riêng là điểm nghẽn): fine-tune thêm với tên thực thể, số và tiền từ train, có context nếu hỗ trợ. Train trên Kaggle, đo CER và name recall trên heldout 350, giao cho P.

## 5. Luật giữ nguyên
- Train, few-shot và chọn checkpoint chỉ dùng partition train và heldout của train. Không dùng dev-A/B, validation hay public để train hoặc chọn.
- Data và test đều là tiếng Việt. Model mới phải phát hành trước 26/10/2026 và có license phù hợp. LLM < 5B, tổng < 6B.
- Mỗi run đúng một dòng `experiments-train.jsonl`.
- HANDOFF-train ≤ 40 dòng, chỉ cập nhật khi xong một việc R.
- Không ghi BEST, không tạo submission, không merge `main`, force-push, chi tiền, nộp portal, dùng helper, subagent hay trình duyệt, ghi đường dẫn tuyệt đối.
- Trước mỗi commit có code: unittest + Ruff.
