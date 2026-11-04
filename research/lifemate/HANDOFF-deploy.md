# HANDOFF v7.3 Phiên C — 2026-11-04T14:11:53+07:00 — ACTIVE
## Đang làm
Người dùng đã cho tiếp tục; user_paused=false, đúng lịch C ACTIVE. Ưu tiên PIPELINE-01; không sửa state/lịch A/B.
Convolution s20-02 acc5 ERROR: ValueError tại causal_conv1d_update khi startup; đã tải log và giải phóng claim C, chưa chạy lại.
S20-01 ERROR trước mẫu đầu, 0 prediction; synthetic CUDA PASS chưa chứng minh chất lượng. Đã ghi đúng một journal và summary.
S20-02 chỉ thêm báo loại lỗi/vị trí khởi động qua pipe; giữ model, prompt, few-shot 2048, exact-cache, FP16 và watchdog 30 giây.
## Giữ chỗ / Bảng tài khoản
Pool acc1–acc7, tối đa 3 tài khoản/phiên; mọi push cần mkdir lock, inventory/quota và claims atomic. Không đọc accounts.json.
Claim cũ của C chưa push do dataset chưa tạo; 403 được đối chiếu inventory. Đã tạo private 68 MB và gửi đúng một notebook, không upload weights.
Acc5 còn 27,05 giờ, cao nhất đủ điều kiện lúc 12:31; source ASR2 đọc được. Không giải phóng hoặc sửa claim A/B.
| Tài khoản | Token | CLI | GPU | Giờ snapshot | Trạng thái |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4×2 | 21,79 | Rảnh, kiểm 12:31 |
| acc2 | OK | OK | T4×2 | 22,60 | A fast-a152-03 đang chạy; quota trước push |
| acc3 | OK | OK | T4×2 | 25,30 | Trial A đang chạy; quota 10:25 |
| acc4 | OK | OK | T4×2 | 18,58 | Rảnh, kiểm 12:31 |
| acc5 | OK | OK | T4×2 | 27,05 | C s20-02 đang chạy; quota trước push |
| acc6 | OK | OK | Chưa đạt | 30,00 | unavailable; CPU PASS, GPU thiếu nvidia-smi |
| acc7 | OK | OK | T4×2 + Internet | 29,84 | B main-resume đang chạy; quota trước push |
B đã onboarding acc6/acc7; C không chạy trùng. Claim lại kiểm 11 kernel gần đây, không thấy active thiếu claim; không khóa kẹt.
## BEST / Cổng CUDA
BEST C1+L3+E5+L5+ASR2 giữ nguyên. Control A152: 22,730263 điểm, 10 timeout, 0 lỗi, P95 30,267 giây; gate FAIL.
Gate dùng cùng 152 ID/input, T4×2, dtype và pip: timeout ≤3, không lỗi, điểm ≥ control−1. Số Mac chỉ là lịch sử.
Giữ latency cần CI95 lower >−1 và giảm ≥3 timeout hoặc ≥2 giây P95, giữ guard empty/timeout và cùng model.
## Đã xong
Reporter Kaggle và kiểm so cặp đã có. Fs1024-s20-02: 16,166667 điểm, 3/20 timeout; loại, không mở rộng 152.
S20-01 convolution: sai số synthetic tối đa 0,00390625, cache khớp, nhưng worker đóng trước mẫu đầu. Tiêu thụ 0,18 giờ theo quota delta.
S20-02 preflight 4 bố cục PASS, snapshot code 35046f6; notebook remote đã xác nhận private, không sửa snapshot đang chạy.
Merge A 5ba2a9f; giải xung đột bảng tài khoản theo bằng chứng mới. Full 579 unittest, Ruff lint/format 385 file PASS.
## Kế tiếp
Hoàn tất build, CPU structural2 với nice, claim/upload/push smoke5 cùng entrypoint và 58 pip pins; docker save+SHA256, ghi “chưa qua cổng timeout”.
Gói flaconv-a152-01 chưa push; chỉ chuẩn bị lại nếu smoke PASS và claim mới. So cặp control A152; A quyết định BEST.
PIPELINE-01 in_progress: 57 file/source/weights hash-match gói A; runtime v7-c-py313-02 đúng image ID. Docker đang build, smoke5 preflight4 PASS.
## Kaggle / Docker
Runtime linux/amd64 Python 3.13.16/Torch 2.11.0+cu130 và CPU structure2 PASS; chưa tuyên bố chất lượng A30 hoặc image cuối.
Mac chỉ build/CPU cấu trúc; không model run. Frozen source chọn FP16 trên T4 và BF16 trên A30; ghi rõ A30 chưa kiểm.
## Ngân sách / Reservation
Quota 30 giờ/tuần, reset 07/11 07:00 VN. C giữ một acc5; trước job cần quota ≥ ước tính +3 giờ.
Chỉ giải phóng claim phiên khác khi đúng kernel terminal và quá expected_end 30 phút; mọi cập nhật claim lấy khóa.
## Đã bỏ qua vì bị cấm
Không model Mac, dọn disk, helper/browser, sửa BEST/state A/B, tuning public, portal hoặc Drive; không nâng watchdog.
## Việc người dùng làm
Acc5: Share notebook flaconv-s20-02 và dataset cùng tên cho group Zalo AI Challenge 2026 quyền xem; giữ private. Link trong metadata local.
Giữ các mục Share fs1024-s20-02, flaconv-s20-01 và nguồn ASR2; acc6 cần kiểm quyền GPU/phone trước recheck.
