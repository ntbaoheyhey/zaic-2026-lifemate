# HANDOFF v7.2 Phiên C — 2026-11-04T11:37:15+07:00 — ACTIVE
## Đang làm
Người dùng yêu cầu tiếp tục; user_paused=false, lịch C ACTIVE. Fs1024 acc5 COMPLETE lúc11:21; đã kiểm hash/runtime và chấm20, 3 timeout nên không mở rộng152.
Đã lưu nguyên prompt acc1–acc7; tối đa3 account/phiên. Bỏ cơ chế nhường cũ, không đọc accounts.json.
## Giữ chỗ / Bảng tài khoản
C giữ claim running acc5 cho flaconv-s20-01, push11:36:43, private đã kiểm; status kế tiếp từ11:46:44. Chọn27,23giờ cao nhất đủ điều kiện; fs1024 đã done.
CLI/quota cả7 lúc10:04; đối chiếu29 mục gần đây, không thấy job chạy thiếu claim. Không khóa kẹt.
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | Có | Có | T4×2, run đã xác minh | 22.61 | A control152 COMPLETE; claim của A giữ nguyên |
| acc2 | Có | Có | T4×2, run đã xác minh | 22.85 | Rảnh; nguồn ASR2 private còn403 |
| acc3 | Có | Có | T4×2, run đã xác minh | 25.64 | A trial634; claim running |
| acc4 | Có | Có | T4×2, run đã xác minh | 20.06 | B main epoch; claim running |
| acc5 | Có | Có | T4×2, run đã xác minh | 27.23 | C flaconv-s20-01 RUNNING; quota lúc claim |
| acc6 | Có | Có | ERROR; unavailable | 30.00 | CPU PASS; GPU thiếu nvidia-smi, cần kiểm quyền |
| acc7 | Có | Có | T4×2 + Internet PASS | 30.00 | CPU/GPU smoke B COMPLETE; đủ điều kiện chọn |
B đã hoàn tất onboarding: acc7 GPU T4×2+Internet PASS; acc6 GPU ERROR, claim unavailable. C không chạy trùng.
Acc6 cần người dùng kiểm phone/quyền GPU rồi recheck; CLI không trả cờ phone. Acc7 đủ bằng chứng vận hành.
## BEST / Cổng CUDA
BEST giữ nguyên. Control A152 COMPLETE, C kiểm provenance/chấm:22,730263điểm;10timeout;0lỗi;P9530,267giây. Gate FAIL.
Reporter chỉ so Kaggle cùng input/152ID, T4, dtype và pip; gate timeout≤3, không lỗi, điểm≥control−1.
Latency: lowerCI95>−1 và giảm≥3timeout hoặc≥2giâyP95; giữ guard empty/timeout và cùng model.
## Đã xong
Đã merge A 83d78b5; preflight giữ cả kernel sources và extra datasets. FLA conv:571 unittest và Ruff385file PASS; code5549b02.
ASR2 smoke20 COMPLETE: 3timeout,0lỗi,P9530,298935giây; đã có một journal/summary, không ghi trùng.
B đã giao kaggle_source cho ASR2 và LLM fast; dùng đúng hash nếu A chọn model, không tải/upload lại weights.
## Kế tiếp
Smoke ASR2 fs1024: điểm16,166667;3timeout;0lỗi;1không call;P5020,482/P9530,276giây. Không đạt.
FS1024-s20-02 dùng ASR2 kernel output acc5, giữ đúng hash weights và metadata/source/input đã đóng băng; preflight4 PASS.
Đã tải/chấm smoke20; provenance/source/runtime PASS, journal đúng một dòng, summary đã lưu.
Giữ bản s20-01 bị403 làm lịch sử; không sửa snapshot cũ. Chọn account nguồn đọc được, đủ estimate+3giờ trước push.
Full152-02 BLOCKED vì smoke3/20 timeout; không push. FLA conv mới chỉ đổi Torch convolution sang Triton từ wheel0.6.0; giữ fs2048, model và prompt.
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
Giữ notebook/dataset private; Share group Zalo AI Challenge 2026 quyền xem cho flaconv-s20-01 mới trên acc5 và smoke của B.
Share notebook fs1024-s20-02 và dataset lifemate-v7-c-asr2-remote-input-01 cho group; giữ private. Acc6 cần kiểm quyền GPU.
