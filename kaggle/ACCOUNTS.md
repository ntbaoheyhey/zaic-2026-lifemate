# Kaggle — v7.2, đối chiếu 04/11/2026 14:10 VN

Pool acc1–acc8 dùng chung qua mkdir lock và claims atomic, P tối đa 3 tài khoản, R tối đa 4 theo v8. Chọn quota cao nhất đủ ước tính +3 giờ. Quota bên dưới là snapshot, cần kiểm lại trước claim.

| Tài khoản | Token | CLI | GPU | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4×2 |21,79h| Rảnh, quota14:10 |
| acc2 | OK | OK | T4×2 |21,75h| A2 COMPLETE, loại; quota14:10 |
| acc3 | OK | OK | T4×2 |22,19h| A0 COMPLETE, submission PASS; quota14:10 |
| acc4 | OK | OK | T4×2 |18,58h| B main cũ terminal; quota14:10 |
| acc5 | OK | OK | T4×2 |26,87h| A claim notebook smoke5; quota trước push |
| acc6 | OK | OK | ERROR |30h lịch sử| unavailable, cần quyền GPU/phone |
| acc7 | OK | OK | T4×2+Internet |27,57h lúc14:03| B main-resume; không chạm |
| acc8 | OK | OK | T4×2+Internet PASS |30h lúc15:06| GPU smoke COMPLETE/PASS15:09 theo R; kiểm claim hiện tại trước dùng |

B onboarding acc7 CPU/GPU T4×2+Internet PASS; acc6 GPU ERROR thiếu nvidia-smi, giữ unavailable tới khi kiểm lại đạt. Notebook/dataset private; thêm group Zalo AI Challenge 2026 quyền xem.

B đã onboarding acc7; C không chạy trùng. Acc6 thiếu nvidia-smi; giữ unavailable tới recheck PASS.
Token nằm trong thư mục local theo `kaggle/accounts.local.json`; acc6/acc7 đã chuẩn hóa thành `~/.kaggle-acc6` và `~/.kaggle-acc7`. Không commit file hoặc token.
Chỉ gọi `~/.kaggle-venv/bin/kaggle`, truyền `KAGGLE_API_TOKEN` từ `access_token`; không in token, tên tài khoản, email hoặc URL chứa danh tính.

`research/lifemate/codex-v7.2-accounts.md` là quy tắc hiện hành. Mọi push phải lấy
khóa mkdir `outputs/handoff/kaggle-claims.lockdir`, kiểm inventory/quota và ghi
claim atomic. Loại trừ claimed/running/unavailable; chọn tài khoản rảnh còn nhiều
giờ nhất, đủ ước tính+3giờ. P tối đa3 và R tối đa4 tài khoản theo v8; ưu tiên P đánh giá,
B resume, C CUDA/public/Docker, rồi B train mới. Không đọc accounts.json.

CPU smoke cả6/7 PASS. GPU acc7 COMPLETE: hai Tesla T4, Internet OK, Python3.13.16;
acc6 ERROR vì không có nvidia-smi dù đã yêu cầu T4×2. Claim unavailable do B ghi
đang chặn acc6; người dùng kiểm xác minh điện thoại/quyền GPU, chỉ mở sau recheck PASS.
CLI không trả cờ xác minh điện thoại; GPU/Internet PASS là bằng chứng vận hành.
C dùng acc5 cho fs1024-s20-02 sau khi giữ claim: phục hồi đúng hash ASR2 từ kernel
output B; dataset68MB chỉ code/metadata/input/audio, không upload weights.
Mỗi tài khoản một job GPU; mọi notebook/dataset private. Share group
Zalo AI Challenge 2026 quyền xem do người dùng thực hiện, không dùng browser.

Quota30giờ/tuần; reset07/11/2026 07:00VN. CLI list không trả trạng thái kernel;
đã đối chiếu29 mục gần đây với state và status còn hiệu lực, không thấy job chạy
thiếu claim. Không polling status cùng job nhanh hơn10phút. Preflight4 trước push;
không inference/merge/conversion trên Mac. Không tải weights rồi upload lại.
