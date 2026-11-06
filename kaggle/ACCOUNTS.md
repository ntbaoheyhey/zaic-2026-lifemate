# Kaggle — v11, snapshot 05/11/2026 08:15 VN

Pool acc1–acc8 dùng chung qua mkdir lock và claims atomic; P tối đa3 tài khoản.
Chọn tài khoản rảnh có quota cao nhất đủ ước tính +3 giờ; kiểm lại quota và quyền nguồn trước mọi push.

| Tài khoản | Token | CLI | GPU đã xác minh | Giờ còn lúc08:15 |
|---|---|---|---|---:|
| acc1 | OK | OK | T4×2 |20,06|
| acc2 | OK | OK | T4×2 |18,86|
| acc3 | OK | OK | T4×2 |19,69|
| acc4 | OK | OK | T4×2 |18,58|
| acc5 | OK | OK | T4×2 |23,53|
| acc6 | OK | OK | T4×2+Internet |26,62|
| acc7 | OK | OK | T4×2+Internet |22,79|
| acc8 | OK | OK | T4×2+Internet |27,14|

Acc6 kiểm lại v8-r-acc6-gpu-recheck-01 PASS04/11 15:28, đã gỡ unavailable; không có claim mở lúc08:15 ngày05/11. Luôn đọc claim mới trước push.
Acc7/acc8 CPU và GPU smoke private PASS. CLI không trả cờ xác minh điện thoại; GPU+Internet PASS là bằng chứng vận hành.
Số liệu từ outputs/v11-p/kaggle-readiness-live-01.json và quota-20261105-01-accN.json; quota30giờ/tuần, reset07/11/2026 07:00VN.

Theo research/lifemate/codex-v7.2-accounts.md: một GPU job/account; không dùng claimed/running/unavailable.
Khóa outputs/handoff/kaggle-claims.lockdir bằng mkdir trước mọi cập nhật; ghi atomic, kiểm inventory để tránh job chưa claim.
CLI list không trả status kernel; status cùng job cách≥10phút. Không push trùng hoặc sửa job R.
Dùng CLI trong venv Kaggle riêng, KAGGLE_API_TOKEN đọc từ access_token theo kaggle/accounts.local.json; không in token/danh tính.
Metadata owner chỉ ở output local ignore; không commit credential. Notebook/dataset private; không dùng --public hoặc xoá version cũ.
Preflight4 và CPU2 trước push; so T4×2/FP16/pip giống control, không upload nhãn/final_state.
Theo yêu cầu người dùng 05/11/2026: chỉ chia sẻ dataset/notebook thuộc ZAIC vào group Zalo AI Challenge 2026, quyền Editor cho cả hai loại. Dùng Kaggle SDK IAM (GetIamPolicy/SetIamPolicy) với token riêng từng acc; giữ private, bảo toàn quyền khác và đọc lại để xác minh. Không dùng browser; không đưa tài nguyên ngoài ZAIC vào group.

Nguồn LLMmain/ASR2 đọc được danh sách trên8acc; acc8 tải4metadata nhỏ, hash đúng pins V2. Đây là bằng chứng tại08:18, chưa claim hoặc bảo đảm runtime mount; kiểm lại khi push.

User update 06/11/2026: automatically apply and verify ZAIC group sharing immediately after each private dataset create/version and notebook push. This is standing authorization, not a manual user step. Follow `kaggle/ZAIC-SHARING.md`; retain Editor for both resource kinds under the prior explicit05/11 preference.
