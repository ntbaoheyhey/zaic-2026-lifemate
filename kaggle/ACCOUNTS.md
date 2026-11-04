# Kaggle — v7.2, đối chiếu 04/11/2026 12:32 VN

Pool acc1–acc7 dùng chung qua mkdir lock và claims atomic, tối đa 3 tài khoản/phiên. Chọn quota cao nhất đủ ước tính +3 giờ. Quota bên dưới là snapshot, cần kiểm lại trước claim.

| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4×2 | 21,79 | Kiểm lúc 12:31; control A COMPLETE, rảnh |
| acc2 | OK | OK | T4×2 | 22,60 | Trước job A2-03 lúc 12:29; claim A running |
| acc3 | OK | OK | T4×2 | 25,30 | Snapshot 10:25; trial A còn chạy |
| acc4 | OK | OK | T4×2 | 18,58 | Kiểm lúc 12:31; main cũ B terminal, rảnh |
| acc5 | OK | OK | T4×2 | 27,05 | Kiểm lúc 12:31; claim C flaconv-s20-02 |
| acc6 | OK | OK | ERROR | 30,00 | Lịch sử; unavailable, chờ kiểm quyền GPU/phone |
| acc7 | OK | OK | T4×2 + Internet | 29,84 | Trước main-resume của B; claim running |

B đã onboarding acc7; C không chạy trùng. Acc6 thiếu nvidia-smi; giữ unavailable tới recheck PASS.
Token nằm trong thư mục local theo `kaggle/accounts.local.json`; acc6/acc7 đã chuẩn hóa thành `~/.kaggle-acc6` và `~/.kaggle-acc7`. Không commit file hoặc token.
Chỉ gọi `~/.kaggle-venv/bin/kaggle`, truyền `KAGGLE_API_TOKEN` từ `access_token`; không in token, tên tài khoản, email hoặc URL chứa danh tính.

`research/lifemate/codex-v7.2-accounts.md` là quy tắc hiện hành. Mọi push phải lấy
khóa mkdir `outputs/handoff/kaggle-claims.lockdir`, kiểm inventory/quota và ghi
claim atomic. Loại trừ claimed/running/unavailable; chọn tài khoản rảnh còn nhiều
giờ nhất, đủ ước tính+3giờ. Mỗi phiên tối đa3 tài khoản; ưu tiên A đánh giá,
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
