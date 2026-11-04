# Kaggle — v7.2, dùng chung acc1–acc7

Kiểm CLI/quota lúc10:04:44–10:04:46 ngày04/11/2026 VN. `kernels list --mine` và
`datasets list --mine` trên cả7 tài khoản trả exit0; acc6/acc7 chưa có nội dung.
GPU của tài khoản mới chưa được coi là đạt trước khi smoke thực tế hoàn tất.

| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | Có | Có | T4×2, run đã xác minh | 22.61 | A control152; claim running |
| acc2 | Có | Có | T4×2, run đã xác minh | 22.85 | Rảnh; nguồn ASR2 private còn403 |
| acc3 | Có | Có | T4×2, run đã xác minh | 25.64 | A trial634; claim running |
| acc4 | Có | Có | T4×2, run đã xác minh | 20.06 | B main epoch; claim running |
| acc5 | Có | Có | T4×2, run đã xác minh | 27.55 | B smoke COMPLETE; claim done |
| acc6 | Có | Có | Chờ smoke B | 30.00 | B đã claim onboarding CPU/GPU; C không chạy trùng |
| acc7 | Có | Có | Chờ smoke B | 30.00 | B đã claim onboarding CPU/GPU; C không chạy trùng |

Token nằm trong thư mục local theo `kaggle/accounts.local.json`; acc6/acc7 đã chuẩn
hoá thành `~/.kaggle-acc6` và `~/.kaggle-acc7`. Không commit file này hoặc token.
Chỉ gọi `~/.kaggle-venv/bin/kaggle`, truyền `KAGGLE_API_TOKEN` từ `access_token`;
không in token, tên tài khoản, email hoặc URL chứa danh tính.

`research/lifemate/codex-v7.2-accounts.md` là quy tắc hiện hành. Mọi push phải lấy
khóa mkdir `outputs/handoff/kaggle-claims.lockdir`, kiểm inventory/quota và ghi
claim atomic. Loại trừ claimed/running/unavailable; chọn tài khoản rảnh còn nhiều
giờ nhất, đủ ước tính+3giờ. Mỗi phiên tối đa3 tài khoản; ưu tiên A đánh giá,
B resume, C CUDA/public/Docker, rồi B train mới. Không đọc accounts.json.

CPU smoke rồi GPU≤5phút trên acc6/acc7 do B giữ claim; C chỉ đọc kết quả để tránh
trùng. Không suy ra đã xác minh điện thoại từ token hoặc quota; chỉ ghi khả năng
GPU/Internet khi kiểm thực tế, lỗi401/phone/token phải ghi unavailable có lý do.
Mỗi tài khoản một job GPU; mọi notebook/dataset private. Share group
Zalo AI Challenge 2026 quyền xem do người dùng thực hiện, không dùng browser.

Quota30giờ/tuần; reset07/11/2026 07:00VN. CLI list không trả trạng thái kernel;
đã đối chiếu29 mục gần đây với state và status còn hiệu lực, không thấy job chạy
thiếu claim. Không polling status cùng job nhanh hơn10phút. Preflight4 trước push;
không inference/merge/conversion trên Mac. Không tải weights rồi upload lại.
