# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T02:51:14+07:00, commit nền ec8c452
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc3 v6-cuda-eos-s20-01 COMPLETE kiểm lúc 02:48:21; kết quả đã tải/chấm local, provenance PASS.
Đang chuẩn bị acc3 v7-c-prefill2048-s20-01: chỉ chunk512→2048, nguyên prompt/model/watchdog; preflight4 PASS.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST C1+L3+E5+L5; audio Mac 14,818296, timeout 1/152, P95 28,0554 giây.
EOS20 T4/FP16: điểm 12,5 so Mac cùng20 15,0; timeout 2/20, 0 lỗi, 2 mẫu không call, P95 30,2898 giây.
Lỗi EOS/không call đã hết; timeout smoke chưa đạt. cuda.json giữ kết quả và cổng false; BEST không đổi.
## Submission public trên Kaggle
Chưa chạy. pub-l5-01 của A: 634 mẫu, 5 timeout, 149 mẫu không call. Không đọc prediction public.
## Docker
Chưa build; daemon chưa chạy. Đã xác minh digest image pytorch2.11/cu130 linux/amd64 trong deploy-state.
Đã thêm --cuda-dtype float16 cho LLM+ASR; 477 unittest/Ruff PASS, chưa đo CUDA flag mới. Không đổi snapshot chunk2048.
## Đã xong / Kế tiếp
Đã tạo worktree codex/lifemate-deploy, symlink tương đối outputs/models/data-local và lưu prompt v7 C.
Đã tạo đúng một lịch LifeMate v7 C — tiếp tục mỗi giờ; id lifemate-v7-c-ti-p-t-c-m-i-gi, ACTIVE.
State riêng outputs/deploy-state.json ghi atomic; không sửa state hoặc reservation A/B.
Đã merge A tại 3cb6e9a; full unittest 457 PASS, Ruff lint/format 314 file PASS; EOS20 preflight4 PASS.
EOS20 đã journal đúng một dòng; 6 call của hai mẫu timeout giữ nguyên. Cache20 cũ: 9 timeout và 20 mẫu 0 call.
Phân tích dev-A: cache đã tái dùng, lượt đầu prefill 6–8 giây với chunk512; kiểm tối ưu chunk trước đổi prompt.
Report giữ fingerprint BEST/package/template, runtime, đối chiếu call/hash; không tạo summary thứ hai.
C2 v7-c-l5-audio152-01 acc1 PREPARED; preflight4 lặp 02:46 PASS; chưa upload/push vì C1 chưa đạt.
Module chia/gộp shard giữ call timeout, chặn lệch ID/GPU/source/model; chỉ nhận report PASS152 khớp fingerprint run.
Đã merge A tại 5b642f3; runner chunk2048: full unittest 475 PASS, Ruff 324 file PASS. Public chưa gửi.
A đang chạy ASR fine-tune dev-A: PID 16909, bắt đầu 02:27:03; giữ nguyên PID 25559 từ 03/11 23:23:41.
Không chạy model Mac, không dùng acc2/acc4/acc5, không dùng dev-B/validation, không ghi BEST.
## Giờ GPU (acc1, acc3)
Quota kiểm trực tiếp 02:26 VN: acc1 còn 24,04 giờ; acc3 còn 28,54 giờ trước EOS20.
Inventory acc1 02:52: 96 terminal, 3 QUERY_ERROR notebook cũ; không thấy RUNNING. Trước dùng phải rõ 3 trạng thái.
Nếu cả hai hết giờ thì chờ reset 07/11 07:00 VN; không mượn tài khoản B.
## Việc người dùng làm
acc3, notebook-zaic26-v6-cuda-eos-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Link notebook đã gửi chat; metadata local outputs/kaggle/v6-cuda-eos-s20-01/kernel/kernel-metadata.json.
Link chứa tài khoản sẽ nằm trong metadata local outputs/kaggle và chat, không commit danh tính.
