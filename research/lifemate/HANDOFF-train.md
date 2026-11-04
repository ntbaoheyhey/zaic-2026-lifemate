# HANDOFF v8 Phiên R — 04/11/2026 16:21 VN — ACTIVE
## Đang làm
- Người dùng gửi codex-v8-R.md, cho tiếp tục; user_paused=false, đúng lịch B mỗi giờ ACTIVE theo v8 R đã xác minh. Làm một mình trong worktree train, nhánh codex/lifemate-train.
- Các claim được chuyển A/C→P, B→R theo v8, giữ job/status. Chỉ R theo dõi acc7/acc8; không chạm job P hoặc tạo trùng.
## Job Kaggle
- acc6: v8-r-acc6-gpu-recheck-01 COMPLETE/PASS15:28, T4×2/CUDA/Internet, smoke6,71s/cap300; quota29,99h; claim done, đã gỡ unavailable bằng khóa chung.
- acc7 v7-b-main-resume-01 RUNNING15:46; log16:19 đạt294/307 update, không skip, budget đến18:47. Status tiếp từ16:32:40, log từ16:34:31; giữ snapshot và provenance.
- acc6 v8-r-asrctx-s2-01 COMPLETE/PASS; paired2, T4×2/FP16, context≤200, inference9,66s, hash đầy đủ; quota29,94h, dùng0,05h. Chỉ chứng minh đường chạy.
- acc8 v8-r-asrctx-h350-01 RUNNING16:02, paired350 cùngASR2/runtime, private cap3600s, preflight4 PASS; status sau16:17. Giữ snapshot, không push trùng.
- acc8 v72-b-acc8-gpu-smoke-01 COMPLETE; artifact PASS: đúng2 T4, Internet, elapsed≤300s, không model. Claim done và journal đúng1 row. Quota CLI30,00h sau smoke, độ phân giải0,01h nên không suy ra runtime bằng0.
## Đã xong
- Kiểm acc6 và paired smoke2 PASS đã ghi state/claims/journal; unittest513 PASS, Ruff lint/format PASS. Notebook/template lưu riêng, snapshot đã push giữ nguyên.
- Lưu prompt v8 nguyên văn, cập nhật AGENTS/state/lịch. candidates.json đã có, chưa ứng viên ready.
- Quota CLI15:47: acc1=21,49h; acc2=21,75h; acc3=22,03h; acc4=18,58h; acc5=26,54h; acc6=29,94h; acc7=25,83h; acc8=30h. Tổng196,16h, đã tính acc6 dùng được; job đang chạy tiếp tục trừ giờ. Reset07/11 07:00VN theo chỉ thị.
- acc6 lỗi GPU cũ đã được kiểm lại theo yêu cầu người dùng: artifact mới PASS; chưa xác định nguyên nhân lỗi runtime cũ, không kết luận do phone verification.
- R1 audit tại v8-r1-prompt-audit.md: train có E5; fewshot0 là ablation. Fast giữ1044/2450 cặp vì cap6144, ASR119 cặp gồm80 terminal; terminal không đồng nghĩa yêu cầu no-call. Chưa kết luận nguyên nhân.
- R2 code đã push9e09fe7; scorer paired350 kiểm hash/T4×2/FP16/context≤200, CER và recall tên environment/số. Recall tên này khác heuristic label-slot cũ, chỉ so hai arm cùng định nghĩa.
- R5 hoàn tất research-v8.md; chọn context ASR và constrained decoding sau audit lỗi parser. Không có audio-LLM mới được xác nhận đủ language/license/tensor/latency để chạy.
## Kế tiếp
- R0 main terminal: thu metadata nhẹ rồi selected/boundary bằng collector đã có; chọn minimum heldout, kiểm4hash/tensor/CRC, smoke gộp rồi full trên Kaggle. Không tải/gửi lại9GB base.
- R1 heldout-agent150 hash7230e71d…fb1876 độc lập train/E5/request-text; acc6 v8-r-fastpair-s2-02 RUNNING16:11, smoke2 paired E5/fewshot0, cap900s, status sau16:26. Runtime ghim BEST, PEFT0.21.2/FLA/exact-cache; s2-01 chỉ draft chưa push, giữ trong outputs.
- R1 scorer phân biệt zero-call đúng/false-empty/timeout/parser; R3/R4 guards bổ sung,521tests và Ruff PASS. Smoke đạt mới full150; gold không chứng minh nguyên nhân suy giảm audio.
- R3/R4 đã chuẩn bị postproc mặc định tắt và scorer replay1yếu tố; rule chỉ931train ngoàiheldout150. Tên1association, đọc3association không cần argument; không fuzzy ID. Chờ paired150 để đo F1/state/empty, không dùng calibration làm số chất lượng.
- R2 đang chạy ASR2 control/context cùngT4×2/FP16/pip; name recall tăng≥5 điểm phần trăm và CER không xấu mới giao P.
- R3/R4 hậu xử lý argument/call đọc mặc định tắt, ngưỡng chỉ train, đo heldout trước giao; R5 nguồn sơ cấp≤2h, tối đa2 hướng mới; R6 theo kết luận R1 và giới hạn2 lần P loại.
## Model và ngân sách
- BEST P quản lý: C1+L3+E5+L5+ASR2, Kaggle dev-A22,73/public22,59; chưa qua cổng timeout. R không đổi BEST/submission hoặc dùng dev-A152 để chọn.
- Fast llm-ft-fast-01 bị loại một lần vì chất lượng18,0519/delta−4,6784. ASR2 đã giao. Main48 vẫn chờ selected; common token hash phải khớp fast48.
- Pool acc1–acc8, R tối đa4 claim, mkdir/atomic trước mọi cập nhật/push; quota cao nhất đủ estimate+3h, không đọc accounts.json. Mỗi account1 GPU job; mọi model run/merge chỉ Kaggle.
- Ba lỗi escape newline của lệnh resume inline đã xử lý bằng file riêng, không mutation trước lỗi. Không model Mac/dọn disk/helper/browser, không ghi BEST, main/force-push/portal/Drive.
## Việc người dùng làm
- Share notebook smoke CPU/GPU acc8 và notebook/dataset main-resume/fast48 acc7 cho group Zalo AI Challenge 2026 quyền xem, giữ private. Link trong train-state local.
- Share notebook/dataset fastpair-s2-02 acc6, heldout350 ASR context acc8, smoke ASR context acc6 và GPU recheck cho group Zalo AI Challenge 2026 quyền xem, giữ private; link trong train-state local. acc6 đã dùng được trong pool P/R.
