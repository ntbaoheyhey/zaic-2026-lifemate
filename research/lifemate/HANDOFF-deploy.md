# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T02:26:09+07:00, commit nền 198f4af
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
Chưa gửi job mới. EOS20 acc3 đang PREPARED; đang kiểm inventory/quota riêng acc1 và acc3.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST C1+L3+E5+L5; audio Mac 14,818296, timeout 1/152, P95 28,0554 giây.
EOS2 cũ T4/FP16: 0/2 timeout, 0 lỗi, 0 mẫu không call, P95 16,8046; chưa qua cổng 152.
outputs/BEST.json chưa tồn tại; đọc research/lifemate/BEST.json, không tự sửa BEST.
## Submission public trên Kaggle
Chưa chạy. pub-l5-01 của A: 634 mẫu, 5 timeout, 149 mẫu không call. Không đọc prediction public.
## Docker
Chưa build; chờ cấu hình qua cổng CUDA. Chỉ CPU smoke2 với nice 19 khi không có public634 của A.
## Đã xong / Kế tiếp
Đã tạo worktree codex/lifemate-deploy, symlink tương đối outputs/models/data-local và lưu prompt v7 C.
Đã tạo đúng một lịch LifeMate v7 C — tiếp tục mỗi giờ; id lifemate-v7-c-ti-p-t-c-m-i-gi, ACTIVE.
State riêng outputs/deploy-state.json ghi atomic; không sửa state hoặc reservation A/B.
Chờ A commit/push EOS20 và scripts submission; origin hiện 198f4af. Sau đó fetch/merge, preflight4 rồi push EOS20.
PID 25559 là verify_transport.py từ 03/11 23:23:41; giữ nguyên. Không thấy model Mac tại lúc kiểm.
Không chạy model Mac, không dùng acc2/acc4/acc5, không dùng dev-B/validation, không ghi BEST.
## Giờ GPU (acc1, acc3)
Số cũ từ state: acc1 còn 24,04 giờ; acc3 còn 28,54 giờ. Đang kiểm trực tiếp; không coi là số mới.
Nếu cả hai hết giờ thì chờ reset 07/11 07:00 VN; không mượn tài khoản B.
## Việc người dùng làm
Chưa có push Kaggle mới. Sau mỗi push: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Link chứa tài khoản sẽ nằm trong metadata local outputs/kaggle và chat, không commit danh tính.
