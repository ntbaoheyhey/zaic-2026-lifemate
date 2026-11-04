# HANDOFF v8 Phiên R — 04/11/2026 18:20 VN — ACTIVE
## Đang làm
- Người dùng yêu cầu dùng model main fine-tuned để sinh submission634 trên Kaggle, giữ ASR2. Request user-main-ft-submission-01 đã ghi atomic vào candidates.json: main đã COMPLETE307/307, smoke gộp và common-heldout đều PASS; R giao model đã kiểm và needs; P đánh giá/chạy pipeline submission theo các cổng hiện có.
- Người dùng gửi codex-v8-R.md, cho tiếp tục; user_paused=false, lịch B cũ bị PAUSED dù state cũ ghi ACTIVE, đã khôi phục ACTIVE theo lệnh tiếp tục, giữ id/target. Làm một mình trong worktree train, nhánh codex/lifemate-train.
- Các claim được chuyển A/C→P, B→R theo v8, giữ job/status. R theo dõi job R ở acc6/acc7/acc8; không chạm job P hoặc tạo trùng.
## Job Kaggle
- acc6: v8-r-acc6-gpu-recheck-01 COMPLETE/PASS15:28, T4×2/CUDA/Internet, smoke6,71s/cap300; quota29,99h; claim done, đã gỡ unavailable bằng khóa chung.
- acc7 main COMPLETE307/307 lúc kiểm17:19; selected checkpoint000200, native heldout loss0,06768958. Hash4file/tensor16.232.448/CRC PASS; dùng5,40h, còn24,44h; claim done, summary v8-r-main-complete-summary.json và journal1row.
- acc6 v8-r-asrctx-s2-01 COMPLETE/PASS; paired2, T4×2/FP16, context≤200, inference9,66s, hash đầy đủ; quota29,94h, dùng0,05h. Chỉ chứng minh đường chạy.
- acc8 v8-r-asrctx-h350-01 COMPLETE, paired350 provenance PASS. Tên64,09→74,03% (+9,94đpt), CER11,92→12,06%: không đạt cổng vì CER tăng; chưa giao ready. Dùng0,28h, còn29,72h; claim done.
- acc8 v72-b-acc8-gpu-smoke-01 COMPLETE; artifact PASS: đúng2 T4, Internet, elapsed≤300s, không model. Claim done và journal đúng1 row. Quota CLI30,00h sau smoke, độ phân giải0,01h nên không suy ra runtime bằng0.
## Đã xong
- Sửa metadata export theo phát hiện tích hợp của P: run.json và conversion manifest nhận cùng runtime Kaggle; 526unittest/Ruff PASS, chưa model Mac. Sửa chỉ snapshot mới fp16-02; đã báo qua candidates.json, artifact full đã xác minh PASS, finding của P resolved; chờ R1 trước giao ready.
- Kiểm acc6 và paired smoke2 PASS đã ghi state/claims/journal; unittest513 PASS, Ruff lint/format PASS. Notebook/template lưu riêng, snapshot đã push giữ nguyên.
- Lưu prompt v8 nguyên văn, cập nhật AGENTS/state/lịch. candidates.json đã có, chưa ứng viên ready.
- Quota CLI15:47: acc1=21,49h; acc2=21,75h; acc3=22,03h; acc4=18,58h; acc5=26,54h; acc6=29,94h; acc7=25,83h; acc8=30h. Tổng196,16h, đã tính acc6 dùng được; job đang chạy tiếp tục trừ giờ. Reset07/11 07:00VN theo chỉ thị.
- acc6 lỗi GPU cũ đã được kiểm lại theo yêu cầu người dùng: artifact mới PASS; chưa xác định nguyên nhân lỗi runtime cũ, không kết luận do phone verification.
- R1 audit: train có E5; fewshot0 là ablation. Nguồn no-call trong ASR: fast51/84=60,71%, main71/121=58,68%; train ngoàiheldout73/931=7,84%. Lệch phân phối rõ, chưa chứng minh nguyên nhân empty; không nhân ASR-mix4 nguyên trạng.
- R2 code đã push9e09fe7; scorer paired350 kiểm hash/T4×2/FP16/context≤200, CER và recall tên environment/số. Recall tên này khác heuristic label-slot cũ, chỉ so hai arm cùng định nghĩa.
- R5 hoàn tất research-v8.md; chọn context ASR và constrained decoding sau audit lỗi parser. Không có audio-LLM mới được xác nhận đủ language/license/tensor/latency để chạy.
## Kế tiếp
- R0 full v8-r-main-merge-fp16-02 acc8 COMPLETE/verified18:35:124 lớp merge/hash PASS, LLM4.539.265.536, tổng cùngASR khai báo5.477.274.112; metadata đồng nhất. Dùng0,09h/còn29,46h, claim done. Common48 acc5 COMPLETE18:37, loss0,06979343 vs fast0,08844079 trên cùng1262token/48mẫu/runtime; dùng0,16h/còn25,24h; không suy ra điểm audio. Không tải weights9GB về Mac.
- R1 s2-03 acc6 COMPLETE/PASS16:49:2mẫu/arm,0timeout/0lỗi, tensor4.555.497.984; PEFT0.21.2/FP16/T4×2. Dùng0,11h, còn29,83h. Full150 đã push private đúng1lần trên acc6 lúc16:58, sau dataset READY; budget4h, preflight4 PASS, state/claim running. RUNNING18:12, status tiếp từ18:27:08.
- Preflight đã bắt thiếu kernelspec ngay local;522tests/Ruff PASS. Tracked notebook đã format, AST không đổi; snapshot smoke đang chạy giữ nguyên. Smoke đạt mới full150; launcher local giữ cổng smoke/4h+dự phòng3h/atomic claim; gold không chứng minh nguyên nhân audio.
- R3/R4 đã chuẩn bị postproc mặc định tắt và scorer replay1yếu tố; rule chỉ931train ngoàiheldout150. Tên1association, đọc3association không cần argument; không fuzzy ID. Chờ paired150 để đo F1/state/empty, không dùng calibration làm số chất lượng.
- R2 đã chấm và journal đúng1row, summary v8-r-asrctx-h350-01-summary.json. Context giảm lỗi84 mẫu/tăng85/giữ181, tăng28 lỗi ký tự tổng; không chọn luật theo nhóm heldout. Nhánh chưa tạo ứng viên ready.
- R3/R4 hậu xử lý argument/call đọc mặc định tắt, ngưỡng chỉ train, đo heldout trước giao; R5 nguồn sơ cấp≤2h, tối đa2 hướng mới; R6 theo kết luận R1 và giới hạn2 lần P loại.
## Model và ngân sách
- GitHub Git Operations phục hồi18:31; recovery push PASS, origin/codex/lifemate-train=0915b3f. Đã báo commit sửa metadata cho P qua candidates.json; blocker push resolved. Không merge repo chính hoặc sửa worktree P.
- BEST P quản lý: C1+L3+E5+L5+ASR2, Kaggle dev-A22,73/public22,59; chưa qua cổng timeout. R không đổi BEST/submission hoặc dùng dev-A152 để chọn.
- Fast llm-ft-fast-01 bị loại một lần vì chất lượng18,0519/delta−4,6784. ASR2 đã giao. Main48 selected200 đã đo khớp token hash fast48; chờ R1 để ghi needs và giao ready.
- Pool acc1–acc8, R tối đa4 claim, mkdir/atomic trước mọi cập nhật/push; quota cao nhất đủ estimate+3h, không đọc accounts.json. Mỗi account1 GPU job; mọi model run/merge chỉ Kaggle.
- Ba lỗi escape newline của lệnh resume inline đã xử lý bằng file riêng, không mutation trước lỗi. Không model Mac/dọn disk/helper/browser, không ghi BEST, main/force-push/portal/Drive.
## Việc người dùng làm
- Share notebook/dataset main-merge-s1-01 acc8, smoke CPU/GPU acc8 và notebook/dataset main-resume/fast48 acc7 cho group Zalo AI Challenge 2026 quyền xem, giữ private. Link trong train-state local.
- Share notebook/dataset fastpair-h150-01 và fastpair-s2-03 acc6, heldout350 ASR context acc8, smoke ASR context acc6 và GPU recheck cho group Zalo AI Challenge 2026 quyền xem, giữ private; link trong train-state local. acc6 đã dùng được trong pool P/R.
