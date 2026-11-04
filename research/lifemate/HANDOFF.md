# HANDOFF v7.2 Phiên A — 2026-11-04T10:42:54+07:00 — PAUSED
## Đang làm
Người dùng yêu cầu dừng phiên A để Kaggle tiếp tục. user_paused=true; đúng lịch A PAUSED, đã tắt hai log follower local. Không hủy job Kaggle, không giải phóng claim running và không đổi lịch/state B/C.
A0: v7-a-pub-asr2-trial-01 trên acc3, private version1, RUNNING lúc10:32:29. Giữ ngoại lệ bỏ gate đúng một trial634, model/source/runtime và watchdog30; chưa có submission hoàn tất.
A1: v7-c-asr2-a152-01 trên acc1, private version1, push09:49:10, RUNNING10:32:33. Control mới là BEST ASR2 FP16 checkpoint792 + LLM gốc, đủ152 dev-A audio, T4×2, hard watchdog30.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên. Audio Mac18,283873, gold32,425856, timeout2/152, P9527,3591giây chỉ là lịch sử; chưa có mốc Kaggle hợp lệ cho BEST.
Hai BEST chưa đổi; trial quality_gate_passed=false và không phải final_candidate.
## Đã xong
Đã lưu nguyên prompt v7.1, thêm dòng ưu tiên vào AGENTS.md, state cập nhật atomic và giữ reservation/ngân sách.
Control giữ notebook SHA256 b9242b716b8a50fcd05c2270924e469c6c1169c8b592cc0f8ea1653dcf10e566; preflight chạy lại cả4 bố cục PASS, không load model trên Mac. Dataset acc1 READY; job trước exactcache-a152 COMPLETE.
Quota acc1 kiểm thật09:31:26 còn22,87/30giờ; cap control10800giây. Trial cap25200giây; không push lại trial hoặc tạo bản trùng.
B đã giao kaggle_source PEFT llm-ft-fast-01 checkpoint000131 kèm hash, xác minh smoke trên Kaggle; acc1 đọc output nhận403; người dùng cho dùng key acc2 đọc trực tiếp, đã tải adapter61,96MiB và3hồ sơ, không tải model9GB; gói A2 preflight4 PASS, 16.232.448 tham số/124 lớp LoRA, không model Mac.
Đã push de668c6/a07dbb8 và cập nhật draft PR#7. Script chấm A2 CPU ở outputs/kaggle/v71-a-llm-fast-a152-01/score_returned.py; compile/hash PASS, chưa có kết quả model. Code PEFT mới có549 unittest PASS với PYTHONPATH=scripts:src và LIFEMATE_DATA_ROOT; Ruff lint/format370 file PASS. Gói control đang chạy giữ nguyên byte.
## Kế tiếp
Chờ người dùng cho tiếp tục; không tự poll hoặc push. Khi tiếp tục, kiểm status thật với khoảng cách≥10phút; lần cuối control10:32:33 và trial10:32:29 ngày04/11 đều RUNNING.
Khi A1 xong: tải vào outputs/kaggle/v7-c-asr2-a152-01/results, kiểm provenance/runtime, chấm152 local, ghi đúng một journal/summary và cập nhật kết quả vào cuda.json atomic để C không chạy trùng.
A2 sau A1: gói v71-a-llm-fast-a152-01 đã kiểm hash/preflight; helper đã hỗ trợ owner/account và nguồn private được chọn theo pool, cần preflight4 lại gói cuối; chỉ đổi LLM sang fast PEFT. Chọn acc1–acc7 theo quota/claim v7.2, kiểm nguồn private và metadata trước push; cùng GPU/dtype/pip và152ID.
Khi A0 xong: tải outputs/kaggle/v7-a-pub-asr2-trial-01/results, make_submission và validate đủ634ID; ghi rõ trial chưa qua gate, báo timeout/0call so với5/149, cập nhật public-submissions.md và giải phóng claim acc3 theo v7.2. Không đọc public prediction để tuning.
## Kaggle
Mỗi account một job: acc1 control A1, acc3 trial A0. Chỉ A tiếp quản trial này; C không tạo trùng. Mac không chạy model.
So sánh mới chỉ Kaggle T4×2 FP16 cùng pip; không dùng số Mac quyết gate. Notebook/dataset private; source chạy đã đóng băng.
## Ngân sách
Dev-B2/6, validation0/2; chưa charge mới. Dev-B chỉ sau gain audio≥3 trên cùng nền; validation khi B hết train và A3 đo hết.
## Reservation của phiên submission
Pool v7.2 acc1–acc7, tối đa3 account/phiên; không đọc accounts.json. A giữ acc1/acc3; B giữ acc4; CPU smoke acc6/acc7 PASS; acc7 GPU T4×2/Internet PASS theo output B, acc6 chưa được A xác minh cuối, không tạo smoke trùng. Kiểm inventory kernels/datasets/quota cả7 lúc10:11; đối chiếu job gần đây với state terminal/claim, không phát hiện job chạy thiếu claim.
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4×2 đã đo | 22.50h | A control đang chạy |
| acc2 | OK | OK | T4×2 đã đo | 22.85h | Job gần nhất COMPLETE |
| acc3 | OK | OK | T4×2 đã đo | 25.53h | A trial đang chạy |
| acc4 | OK | OK | T4×2 đã đo | 19.96h | B train đang chạy |
| acc5 | OK | OK | T4×2 đã đo | 27.55h | B smoke COMPLETE |
| acc6 | OK | OK | Chờ smoke B | 30.00h | B đã claim kiểm CPU/GPU; không chạy trùng |
| acc7 | OK | OK | T4×2 PASS | ≈30h | B xác minh GPU/Internet; cần refresh quota khi claim |
## Đã bỏ qua vì bị cấm
Không model Mac, không dọn disk, không resume public Mac117/634, không tuning public, không giả gate PASS, không portal/Drive hoặc lịch mới.
## Việc người dùng làm
Share notebook control mới và dataset private cho group Zalo AI Challenge 2026 quyền xem; tương tự trial. Khi submission PASS, người dùng tự nộp portal.
