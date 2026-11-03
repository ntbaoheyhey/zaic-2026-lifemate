# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T02:26:09+07:00, commit nền 198f4af
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc3 v6-cuda-eos-s20-01 SUBMITTED lúc 2026-11-04T02:27:54+07:00; budget 3600 giây, chưa xác minh giờ bắt đầu GPU.
Kiểm status sớm nhất 2026-11-04T02:37:54+07:00; không kiểm dày hơn 10 phút.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST C1+L3+E5+L5; audio Mac 14,818296, timeout 1/152, P95 28,0554 giây.
EOS2 cũ T4/FP16: 0/2 timeout, 0 lỗi, 0 mẫu không call, P95 16,8046; chưa qua cổng 152.
A đã xuất outputs/BEST.json; chỉ đọc, không tự sửa BEST.
## Submission public trên Kaggle
Chưa chạy. pub-l5-01 của A: 634 mẫu, 5 timeout, 149 mẫu không call. Không đọc prediction public.
## Docker
Chưa build; CLI Docker có sẵn nhưng daemon chưa chạy. Template cũ Torch2.6/cu124 khác EOS Torch2.11/cu130.
Chờ cấu hình qua cổng CUDA, rồi khóa pip/base image; CPU smoke2 nice 19 không trùng public634 của A.
## Đã xong / Kế tiếp
Đã tạo worktree codex/lifemate-deploy, symlink tương đối outputs/models/data-local và lưu prompt v7 C.
Đã tạo đúng một lịch LifeMate v7 C — tiếp tục mỗi giờ; id lifemate-v7-c-ti-p-t-c-m-i-gi, ACTIVE.
State riêng outputs/deploy-state.json ghi atomic; không sửa state hoặc reservation A/B.
Đã merge A tại 3cb6e9a; full unittest 457 PASS, Ruff lint/format 314 file PASS; EOS20 preflight4 PASS.
Đã push EOS20 dùng nguyên snapshot EOS2, chỉ tăng số mẫu; không sửa nguồn đang chạy.
Bộ chấm local scripts/cuda_gate_report.py đã test: chặn lệch BEST/source/ID, kiểm tensor/watchdog và cổng 152.
Report giữ fingerprint BEST/package/template, runtime, đối chiếu call/hash; không tạo summary thứ hai.
C2 v7-c-l5-audio152-01 acc1 PREPARED, cùng snapshot EOS; preflight4 PASS, chưa upload/push.
Module chia/gộp shard đã test: giữ call timeout, chặn thiếu/trùng ID, lệch GPU/source/model, không giải mã environment.
Full unittest 469 PASS, Ruff 319 file PASS; tích hợp submission smoke5 còn chờ cấu hình qua cổng.
PID 25559 là verify_transport.py từ 03/11 23:23:41; giữ nguyên. Không thấy model Mac tại lúc kiểm.
Không chạy model Mac, không dùng acc2/acc4/acc5, không dùng dev-B/validation, không ghi BEST.
## Giờ GPU (acc1, acc3)
Quota kiểm trực tiếp 02:26 VN: acc1 còn 24,04 giờ; acc3 còn 28,54 giờ trước EOS20.
Inventory 02:27 VN: 10 job acc1 và 11 job acc3 đều terminal trước khi gửi EOS20.
Nếu cả hai hết giờ thì chờ reset 07/11 07:00 VN; không mượn tài khoản B.
## Việc người dùng làm
acc3, notebook-zaic26-v6-cuda-eos-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Link notebook đã gửi chat; metadata local outputs/kaggle/v6-cuda-eos-s20-01/kernel/kernel-metadata.json.
Link chứa tài khoản sẽ nằm trong metadata local outputs/kaggle và chat, không commit danh tính.
