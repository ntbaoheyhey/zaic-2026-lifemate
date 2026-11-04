# HANDOFF v7.2 Phiên C — 2026-11-04T11:45:08+07:00 — ACTIVE
## Đang làm
Người dùng đã cho tiếp tục; user_paused=false, đúng lịch C ACTIVE. C làm một mình trong worktree deploy.
Convolution smoke20 v7-c-asr2-flaconv-s20-01 chạy trên acc5, push 11:36:43; private đã xác minh, claim running. Kiểm status tiếp từ 11:46:44, cách nhau ít nhất 10 phút.
Chỉ đổi convolution Torch sang Triton của fla-core 0.6.0; giữ BEST ASR2, few-shot 2048, exact-cache, model, prompt, FP16 và watchdog 30 giây.
Notebook kiểm số học/cache bằng tensor CUDA trước khi tải model; phải qua bước này và smoke20 trước khi mở rộng 152 mẫu.
## Giữ chỗ / Bảng tài khoản
Dùng chung acc1–acc7, tối đa 3 tài khoản mỗi phiên. Mọi push cần mkdir lock, đọc claim/inventory/quota, ghi atomic rồi unlock; không đọc accounts.json.
C đã chọn acc5 còn 27,23 giờ, cao nhất trong các tài khoản rảnh đủ điều kiện tại 11:30; acc7 có claim B. Đây là quota lúc claim, cần kiểm lại trước job tiếp.
| Tài khoản | Token | CLI | GPU | Giờ còn ở snapshot | Trạng thái đã biết |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4×2 | 22,61 | Control A COMPLETE; A tự quản claim |
| acc2 | OK | OK | T4×2 | 22,85 | Nguồn ASR2 private từng trả 403 |
| acc3 | OK | OK | T4×2 | 25,64 | Trial public của A đang chạy |
| acc4 | OK | OK | T4×2 | 20,06 | Main epoch của B đang chạy |
| acc5 | OK | OK | T4×2 | 27,23 | Convolution smoke của C đang chạy |
| acc6 | OK | OK | Chưa đạt | 30,00 | CPU PASS, GPU ERROR; unavailable |
| acc7 | OK | OK | T4×2 + Internet | ≈30,00 | B đã onboarding; đang giữ claim fast48 |
B hoàn tất onboarding; C không chạy trùng. Acc6 thiếu nvidia-smi dù yêu cầu GPU, cần người dùng kiểm quyền/phone rồi recheck.
Inventory cả 7 lúc 10:04 đối chiếu 29 kernel gần đây, không có job chạy thiếu claim; chọn acc5 đã refresh inventory/quota lúc 11:30. Không khóa kẹt.
## BEST / Cổng CUDA
BEST C1+L3+E5+L5+ASR2 giữ nguyên. Control A152 đã kiểm provenance: 22,730263 điểm, 10 timeout, 0 lỗi, P95 30,267 giây; gate FAIL.
Gate chỉ so Kaggle cùng 152 ID/input, T4, dtype và pip: timeout ≤3, không lỗi, điểm ≥ control−1. Số Mac chỉ là lịch sử.
Giữ biến thể latency cần cận dưới CI95 >−1 và giảm ≥3 timeout hoặc ≥2 giây P95, đồng thời giữ guard empty/timeout và cùng model.
## Đã xong
Merge A 83d78b5; preflight hỗ trợ đồng thời kernel_sources và dataset bổ sung. Code convolution 5549b02: 571 unittest và Ruff lint/format 385 file PASS.
Smoke ASR2 gốc: 17,5 điểm, 3/20 timeout, 0 lỗi; provenance được kiểm lại bằng reporter hiện hành. Một journal/summary đã có.
Fs1024-s20-02 COMPLETE: 16,166667 điểm, 3/20 timeout, 0 lỗi, 1 mẫu không call, P50 20,482/P95 30,276 giây; loại, không mở rộng 152.
ASR2 lấy từ kernel output của B, kiểm SHA256 đúng weight và metadata đã đóng băng; không tải/upload lại weights. Giữ bản s20-01 bị 403 làm lịch sử.
Bộ đóng gói public/Docker nhận entrypoint convolution đã đo; 572 unittest và Ruff PASS, smoke/gate FAIL vẫn bị chặn. Snapshot job đang chạy giữ nguyên.
## Kế tiếp
Convolution smoke: tải output nhẹ khi terminal, xác minh tensor CUDA, backend trong trace, nguồn/input/runtime và chấm CPU. Chỉ một journal/summary cho mỗi run.
Gói flaconv-a152-01 đã preflight cả 4 bố cục, chưa push; chỉ dùng sau smoke PASS và claim mới. So cặp với control A152, không đổi BEST.
Bộ chấm local: outputs/kaggle/v7-c-v72-inventory/score_fla_conv.py; không tải model, không đọc public prediction.
## Kaggle / Submission
Trial v7-a-pub-asr2-trial-01 thuộc A trên acc3; request do A xử lý, C không tạo trùng. Chưa có yêu cầu public khác đủ gate.
## Docker
Runtime linux/amd64 Python 3.13.16/Torch 2.11.0+cu130 và CPU structure2 đã PASS; image cuối chờ BEST qua gate152.
## Ngân sách / Reservation
Quota 30 giờ/tuần, reset 07/11 07:00 VN. C giữ một acc5; trước mỗi job cần quota ≥ ước tính +3 giờ dự phòng.
Không giải phóng claim phiên khác trừ khi đúng kernel terminal và quá expected_end 30 phút; mọi cập nhật claim đều lấy khóa.
## Đã bỏ qua vì bị cấm
Không model Mac, dọn disk, helper/browser, sửa BEST/state A/B, tuning public, portal hoặc Drive; không nâng watchdog.
## Việc người dùng làm
Acc5: mở Share notebook flaconv-s20-01 và dataset cùng tên, thêm group Zalo AI Challenge 2026 quyền xem; giữ private. Link nằm trong metadata local của job.
Share tương tự notebook fs1024-s20-02 và dataset lifemate-v7-c-asr2-remote-input-01. Acc6 cần kiểm quyền GPU/phone trước recheck.
