# HANDOFF v7.1 Phiên C — 2026-11-04T09:36:01+07:00
## Đang làm
Đã tiếp tục theo codex-v7.1-C.md; làm một mình trong .worktrees/deploy, nhánh codex/lifemate-deploy.
Lịch lifemate-v7-c-ti-p-t-c-m-i-gi ACTIVE, đã đổi prompt sang v7.1-C; chỉ dùng lịch này.
Đang chuẩn bị biến thể ASR2 fs1024 đủ 152 dev-A; chưa có quyền dùng acc2.
## BEST / Cổng CUDA
BEST vẫn C1+L3+E5+L5+ASR2; C không sửa BEST. Chưa có gate152 Kaggle hiện hành.
Reporter chỉ so Kaggle: cùng input/152 ID, Tesla T4, dtype, runtime và pip freeze; mỗi run tự kiểm source/model đóng băng.
Cho phép control A khác model/controller; ghi rõ trường thay đổi. Gate: timeout ≤3, không lỗi, điểm ≥ control−1.
## Đã xong
Đã git fetch và merge origin/codex/lifemate-autopilot: đã đồng bộ, nền c788539.
Full553 unittest với LIFEMATE_DATA_ROOT PASS; Ruff lint/format371 file PASS.
Smoke ASR2 v7-c-asr2-s20-01 COMPLETE: 3/20 timeout, 0 lỗi, P95 30,298935 giây; fingerprint khớp.
Đã có một journal row ở experiments.jsonl của A và một summary; không tạo journal/summary thứ hai.
ASR2 kaggle_source đã có; LLM fast chưa có. Quyền đọc ASR2 từ acc3 lần trước bị403; không tải/upload lại weights.
## Kế tiếp
Hoàn tất notebook fs1024 chỉ đổi few-shot2048→1024; preflight4 trên hash cuối trước mọi push.
Chờ accounts.json có dòng B nhường acc2 hoặc A trả acc3; kiểm idle/quota thật trước launch.
Chờ control/ASR2 audio152 của A trên acc1 để so cặp CI95 và quyết định latency; không chạy trùng baseline.
Sau fs1024: kiểm wheel causal-conv1d khớp Torch2.11/CUDA13; exact-cache chỉ thử nếu khác nền đã giữ.
## Kaggle / Submission
A sở hữu trial v7-a-pub-asr2-trial-01 trên acc3; request đang running-authorized-ungated-trial; C bỏ qua.
Không đụng source/output trial hoặc reservation A/B; chưa có submission mới của C.
## Ngân sách / Reservation
acc3 còn26,63/30 giờ theo query09:05; đây là số cũ, phải refresh trước push. Reset07/11 07:00 VN.
accounts.json chưa tồn tại lúc kiểm; không coi prompt B là dòng nhường. Chưa mượn acc2.
## Docker
Runtime linux/amd64 Python3.13.16/Torch2.11.0+cu130 và CPU structural-smoke2 đã PASS trước đây.
Chưa có image cuối; cần gate152 đúng BEST và kiểm cùng entrypoint trên Kaggle.
## Đã bỏ qua vì bị cấm
Không model trên Mac, không dọn disk, không helper/browser, không chạy trùng trial A hoặc baseline acc1.
## Việc người dùng làm
Các dataset/notebook đã đẩy vẫn cần Share group Zalo AI Challenge 2026 quyền xem, giữ private.
ASR2 source ở acc5 cần cấp quyền đọc cho tài khoản C sẽ dùng; không đổi public.
Chưa push notebook/dataset mới trong lượt này.
