# HANDOFF v8 Phiên R — 04/11/2026 15:30 VN — ACTIVE
## Đang làm
- Người dùng gửi codex-v8-R.md, cho tiếp tục; user_paused=false, đúng lịch B mỗi giờ ACTIVE theo v8 R đã xác minh. Làm một mình trong worktree train, nhánh codex/lifemate-train.
- Các claim được chuyển A/C→P, B→R theo v8, giữ job/status. Chỉ R theo dõi acc7/acc8; không chạm job P hoặc tạo trùng.
## Job Kaggle
- acc6: v8-r-acc6-gpu-recheck-01 COMPLETE/PASS15:28, T4×2/CUDA/Internet, smoke6,71s/cap300; quota29,99h; claim done, đã gỡ unavailable bằng khóa chung.
- acc7 v7-b-main-resume-01 RUNNING lần kiểm15:04; log15:08 đạt269/307 update, không skip, budget đến18:47. Status tiếp từ15:19:43, log từ15:23:04; giữ snapshot và provenance.
- acc8 v72-b-acc8-gpu-smoke-01 COMPLETE; artifact PASS: đúng2 T4, Internet, elapsed≤300s, không model. Claim done và journal đúng1 row. Quota CLI30,00h sau smoke, độ phân giải0,01h nên không suy ra runtime bằng0.
## Đã xong
- Kiểm acc6 mới PASS đã ghi state/claims/journal/bảng tài khoản; unittest508 PASS, Ruff lint/format PASS trước lưu thay đổi.
- Lưu prompt v8 nguyên văn, cập nhật AGENTS/state/lịch. candidates.json đã có, chưa ứng viên ready.
- Quota thực15:06: acc1=21,49h; acc2=21,75h; acc3=22,03h; acc4=18,58h; acc5=26,60h; acc6=30h; acc7=26,52h; acc8=30h. Tổng196,97h, không tính acc6 unavailable còn166,97h. Reset07/11 07:00VN.
- acc6 lỗi GPU cũ đã được kiểm lại theo yêu cầu người dùng: artifact mới PASS; chưa xác định nguyên nhân lỗi runtime cũ, không kết luận do phone verification.
- R1 ban đầu: E5 training renderer dùng native C1, FewShotBackend2048, context16384 như inference; chưa có bằng chứng thiếu few-shot là nguyên nhân. Main/fast cùng nguồn nhưng cap8072/6144 khác, không so native loss trực tiếp.
- R2: upstream Qwen3-ASR nhận context ở system message. Backend CUDA hiện để system rỗng; chuẩn bị flag mặc định tắt, chỉ chữ tên từ initial environment theo v8, budget≤200 token, đo paired heldout350.
## Kế tiếp
- R0 main terminal: thu metadata nhẹ rồi selected/boundary bằng collector đã có; chọn minimum heldout, kiểm4hash/tensor/CRC, smoke gộp rồi full trên Kaggle. Không tải/gửi lại9GB base.
- R1 dựng train-heldout-agent≈150, cố định hash, loại source đã train và few-shot; hiện có246 source chưa nằm trong E5 train803/bank530. Kiểm group trùng trước chọn. Chạy fast BEST so fewshot0, ghi needs cho main trước giao P.
- R2 chuẩn bị ASR2 control/context cùngT4×2/FP16/pip; name recall tăng≥5 điểm phần trăm và CER không xấu mới giao P.
- R3/R4 hậu xử lý argument/call đọc mặc định tắt, ngưỡng chỉ train, đo heldout trước giao; R5 nguồn sơ cấp≤2h, tối đa2 hướng mới; R6 theo kết luận R1 và giới hạn2 lần P loại.
## Model và ngân sách
- BEST P quản lý: C1+L3+E5+L5+ASR2, Kaggle dev-A22,73/public22,59; chưa qua cổng timeout. R không đổi BEST/submission hoặc dùng dev-A152 để chọn.
- Fast llm-ft-fast-01 bị loại một lần vì chất lượng18,0519/delta−4,6784. ASR2 đã giao. Main48 vẫn chờ selected; common token hash phải khớp fast48.
- Pool acc1–acc8, R tối đa4 claim, mkdir/atomic trước mọi cập nhật/push; quota cao nhất đủ estimate+3h, không đọc accounts.json. Mỗi account1 GPU job; mọi model run/merge chỉ Kaggle.
- Ba lỗi escape newline của lệnh resume inline đã xử lý bằng file riêng, không mutation trước lỗi. Không model Mac/dọn disk/helper/browser, không ghi BEST, main/force-push/portal/Drive.
## Việc người dùng làm
- Share notebook smoke CPU/GPU acc8 và notebook/dataset main-resume/fast48 acc7 cho group Zalo AI Challenge 2026 quyền xem, giữ private. Link trong train-state local.
- Share notebook smoke mới acc6 cho group Zalo AI Challenge 2026 quyền xem, giữ private. acc6 đã dùng được trong pool P/R.
