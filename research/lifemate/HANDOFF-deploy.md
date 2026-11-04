# HANDOFF v7.2 Phiên C — 2026-11-04T10:45:03+07:00 — PAUSED
## Đang làm
Người dùng yêu cầu dừng phiên C; user_paused=true, lịch C PAUSED. Job Kaggle tiếp tục; không poll hoặc push tới khi được cho tiếp tục.
Đã lưu nguyên prompt acc1–acc7; tối đa3 account/phiên. Bỏ cơ chế nhường cũ, không đọc accounts.json.
## Giữ chỗ / Bảng tài khoản
C giữ claim running acc5 cho v7-c-asr2-fs1024-s20-02; không giải phóng khi dừng. Giữ nguyên claim A/B.
CLI/quota cả7 lúc10:04; đối chiếu29 mục gần đây, không thấy job chạy thiếu claim. Không khóa kẹt.
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | Có | Có | T4×2, run đã xác minh | 22.61 | A control152; claim running |
| acc2 | Có | Có | T4×2, run đã xác minh | 22.85 | Rảnh; nguồn ASR2 private còn403 |
| acc3 | Có | Có | T4×2, run đã xác minh | 25.64 | A trial634; claim running |
| acc4 | Có | Có | T4×2, run đã xác minh | 20.06 | B main epoch; claim running |
| acc5 | Có | Có | T4×2, run đã xác minh | 27.55 | C fs1024-s20-02 RUNNING; claim từ10:33 |
| acc6 | Có | Có | ERROR; unavailable | 30.00 | CPU PASS; GPU thiếu nvidia-smi, cần kiểm quyền |
| acc7 | Có | Có | T4×2 + Internet PASS | 30.00 | CPU/GPU smoke B COMPLETE; đủ điều kiện chọn |
B đã hoàn tất onboarding: acc7 GPU T4×2+Internet PASS; acc6 GPU ERROR, claim unavailable. C không chạy trùng.
Acc6 cần người dùng kiểm phone/quyền GPU rồi recheck; CLI không trả cờ phone. Acc7 đủ bằng chứng vận hành.
## BEST / Cổng CUDA
BEST C1+L3+E5+L5+ASR2 giữ nguyên. Chưa có gate152 Kaggle hiện hành; C không sửa BEST.
Reporter chỉ so Kaggle cùng input/152ID, T4, dtype và pip; gate timeout≤3, không lỗi, điểm≥control−1.
Latency: lowerCI95>−1 và giảm≥3timeout hoặc≥2giâyP95; giữ guard empty/timeout và cùng model.
## Đã xong
Bootstrap ngoài package đã562 unittest và Ruff PASS; hash toàn bộ package/runtime cũ giữ nguyên. Code6ce017a đã push.
ASR2 smoke20 COMPLETE: 3timeout,0lỗi,P9530,298935giây; đã có một journal/summary, không ghi trùng.
B đã giao kaggle_source cho ASR2 và LLM fast; dùng đúng hash nếu A chọn model, không tải/upload lại weights.
## Kế tiếp
Chờ người dùng cho tiếp tục. Sau đó kiểm trạng thái thật fs1024 acc5, tải/chấm khi terminal và cập nhật claim bằng khóa theo v7.2.
FS1024-s20-02 dùng ASR2 kernel output acc5, giữ đúng hash weights và metadata/source/input đã đóng băng; preflight4 PASS.
Gói mới68MB không weights; fs1024-s20-02 private RUNNING acc5 lúc10:36:39; status tiếp theo≥10:46:39.
Giữ bản s20-01 bị403 làm lịch sử; không sửa snapshot cũ. Chọn account nguồn đọc được, đủ estimate+3giờ trước push.
Full152-02 đã preflight4 PASS, chưa push; chờ smoke20 đạt và control A để so cặp. Không chạy trùng control.
## Kaggle / Submission
Trial v7-a-pub-asr2-trial-01 thuộc A trên acc3; request do A xử lý, C không tạo trùng.
## Docker
Runtime linux/amd64 Python3.13.16/Torch2.11.0+cu130 và CPU structure2 PASS; image cuối chờ gate152.
## Ngân sách / Reservation
Quota30giờ/tuần, reset07/11 07:00VN; số giờ bảng là snapshot, phải refresh trước claim.
Mọi push: mkdir lock, tránh claimed/running/unavailable, inventory rảnh, quota≥ước tính+3, atomic claim rồi unlock.
Không giải phóng claim phiên khác trừ terminal và quá expected_end30phút; không giữ account khi chưa gửi được.
## Đã bỏ qua vì bị cấm
Không model Mac, dọn disk, helper/browser, chạy trùng hoặc sửa state/reservation A/B; không public/portal/Drive.
## Việc người dùng làm
Giữ notebook/dataset private và Share group Zalo AI Challenge 2026 quyền xem, gồm smoke mới do B gửi.
Share notebook fs1024-s20-02 và dataset lifemate-v7-c-asr2-remote-input-01 cho group; giữ private. Acc6 cần kiểm quyền GPU.
