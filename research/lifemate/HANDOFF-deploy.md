# HANDOFF v7.2 Phiên C — 2026-11-04T10:10:19+07:00
## Đang làm
C làm một mình trong .worktrees/deploy, nhánh codex/lifemate-deploy; lịch C ACTIVE, không lịch mới.
Đã lưu nguyên prompt acc1–acc7; tối đa3 account/phiên. Bỏ cơ chế nhường cũ, không đọc accounts.json.
## Giữ chỗ / Bảng tài khoản
Đã lấy mkdir lock kiểm file chung; C không có job đang chạy. Giữ nguyên claim A/B; không push trùng.
CLI/quota cả7 lúc10:04; đối chiếu29 mục gần đây, không thấy job chạy thiếu claim. Không khóa kẹt.
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | Có | Có | T4×2, run đã xác minh | 22.61 | A control152; claim running |
| acc2 | Có | Có | T4×2, run đã xác minh | 22.85 | Rảnh; nguồn ASR2 private còn403 |
| acc3 | Có | Có | T4×2, run đã xác minh | 25.64 | A trial634; claim running |
| acc4 | Có | Có | T4×2, run đã xác minh | 20.06 | B main epoch; claim running |
| acc5 | Có | Có | T4×2, run đã xác minh | 27.55 | B smoke COMPLETE; claim done |
| acc6 | Có | Có | Chờ smoke B | 30.00 | B đã claim onboarding CPU/GPU; C không chạy trùng |
| acc7 | Có | Có | Chờ smoke B | 30.00 | B đã claim onboarding CPU/GPU; C không chạy trùng |
B đã hoàn tất CPU smoke acc6/acc7; GPU smoke≤5phút đang running. C không chạy trùng.
Không coi token/quota là bằng chứng phone/GPU; chờ smoke GPU T4×2 của B, tài khoản lỗi phải unavailable.
## BEST / Cổng CUDA
BEST C1+L3+E5+L5+ASR2 giữ nguyên. Chưa có gate152 Kaggle hiện hành; C không sửa BEST.
Reporter chỉ so Kaggle cùng input/152ID, T4, dtype và pip; gate timeout≤3, không lỗi, điểm≥control−1.
Latency: lowerCI95>−1 và giảm≥3timeout hoặc≥2giâyP95; giữ guard empty/timeout và cùng model.
## Đã xong
Reporter đã qua557 unittest và Ruff; lượt v7.2 chỉ sửa tài liệu/state, không sửa code runtime.
ASR2 smoke20 COMPLETE: 3timeout,0lỗi,P9530,298935giây; đã có một journal/summary, không ghi trùng.
B đã giao kaggle_source cho ASR2 và LLM fast; dùng đúng hash nếu A chọn model, không tải/upload lại weights.
## Kế tiếp
FS1024-s20-02 dùng ASR2 kernel output acc5, giữ đúng hash weights và metadata/source/input đã đóng băng; preflight4 PASS.
Gói mới68MB không weights; không cần quyền acc3 nếu chạy trên acc5. Đã562unittest và Ruff PASS; đang kiểm quota/claim.
Giữ bản s20-01 bị403 làm lịch sử; không sửa snapshot cũ. Chọn account nguồn đọc được, đủ estimate+3giờ trước push.
Chờ kết quả control152 của A để so cặp; không chạy trùng. Theo dõi onboarding B qua claim/state mỗi10phút.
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
Share dataset lifemate-v7-c-asr2-s20-01 từ acc3 cho tài khoản chạy fs1024; acc2 hiện còn thiếu quyền.
