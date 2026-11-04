# HANDOFF v7.1 Phiên A — 2026-11-04T09:52:00+07:00
## Đang làm
A tiếp tục đầy đủ A0–A6 theo research/lifemate/codex-v7.1-A.md, user_paused=false. Đã bật lại đúng lịch A mỗi giờ; không đổi lịch hoặc state B/C, không dọn disk.
A0: v7-a-pub-asr2-trial-01 trên acc3, private version1, RUNNING lúc09:50:11. Giữ ngoại lệ bỏ gate đúng một trial634, model/source/runtime và watchdog30; chưa có submission hoàn tất.
A1: v7-c-asr2-a152-01 trên acc1, private version1, push09:49:10, RUNNING09:50:01. Control mới là BEST ASR2 FP16 checkpoint792 + LLM gốc, đủ152 dev-A audio, T4×2, hard watchdog30.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên. Audio Mac18,283873, gold32,425856, timeout2/152, P9527,3591giây chỉ là lịch sử; chưa có mốc Kaggle hợp lệ cho BEST.
Hai BEST chưa đổi; trial quality_gate_passed=false và không phải final_candidate.
## Đã xong
Đã lưu nguyên prompt v7.1, thêm dòng ưu tiên vào AGENTS.md, state cập nhật atomic và giữ reservation/ngân sách.
Control giữ notebook SHA256 b9242b716b8a50fcd05c2270924e469c6c1169c8b592cc0f8ea1653dcf10e566; preflight chạy lại cả4 bố cục PASS, không load model trên Mac. Dataset acc1 READY; job trước exactcache-a152 COMPLETE.
Quota acc1 kiểm thật09:31:26 còn22,87/30giờ; cap control10800giây. Trial cap25200giây; không push lại trial hoặc tạo bản trùng.
B đã giao kaggle_source PEFT llm-ft-fast-01 checkpoint000131 kèm hash, xác minh smoke trên Kaggle; acc1 đọc output nhận403; đã yêu cầu cấp quyền và vẫn chuẩn bị A2.
Code trial đã kiểm543 unittest và Ruff PASS trước commit2ccc11d. Không có code mới trong đợt lưu chỉ thị này.
## Kế tiếp
Status control không trước10:00:01 và trial không trước10:00:11 ngày04/11. Ghi giờ thật sau mỗi lần CLI, giữ khoảng cách ít nhất10phút.
Khi A1 xong: tải vào outputs/kaggle/v7-c-asr2-a152-01/results, kiểm provenance/runtime, chấm152 local, ghi đúng một journal/summary và cập nhật kết quả vào cuda.json atomic để C không chạy trùng.
A2 sau A1: chỉ đổi LLM sang fast PEFT từ kernel_sources/hash B giao; không tải9GB, không merge/conversion trên Mac. Cùng GPU/dtype/pip và152ID, áp dụng luật giữ/bỏ v7.1.
Khi A0 xong: tải outputs/kaggle/v7-a-pub-asr2-trial-01/results, make_submission và validate đủ634ID; ghi rõ trial chưa qua gate, báo timeout/0call so với5/149, cập nhật public-submissions.md và trả acc3 cho C qua accounts.json. Không đọc public prediction để tuning.
## Kaggle
Mỗi account một job: acc1 control A1, acc3 trial A0. Chỉ A tiếp quản trial này; C không tạo trùng. Mac không chạy model.
So sánh mới chỉ Kaggle T4×2 FP16 cùng pip; không dùng số Mac quyết gate. Notebook/dataset private; source chạy đã đóng băng.
## Ngân sách
Dev-B2/6, validation0/2; chưa charge mới. Dev-B chỉ sau gain audio≥3 trên cùng nền; validation khi B hết train và A3 đo hết.
## Reservation của phiên submission
Giữ nguyên reservation A, state B/C và handoff models. accounts.json chưa tồn tại lúc đọc; trial acc3 đã được người dùng giao riêng, không mở job acc3 khác.
## Đã bỏ qua vì bị cấm
Không model Mac, không dọn disk, không resume public Mac117/634, không tuning public, không giả gate PASS, không portal/Drive hoặc lịch mới.
## Việc người dùng làm
Share notebook control mới và dataset private cho group Zalo AI Challenge 2026 quyền xem; tương tự trial. Khi submission PASS, người dùng tự nộp portal.
