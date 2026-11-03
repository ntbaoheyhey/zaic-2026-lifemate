# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T03:17:47+07:00, commit nền fe811c6
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc3 v6-cuda-eos-s20-01 COMPLETE kiểm lúc 02:48:21; kết quả đã tải/chấm local, provenance PASS.
acc3 v7-c-prefill2048-s20-01 RUNNING lúc 03:11:55; gửi 03:01:54; kiểm tiếp sớm nhất 03:21:55 VN.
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
Đã gửi chunk2048 chỉ đổi backend; prefill đầu median6,3893 giây, lượt sau0,4986; nguyên snapshot EOS và watchdog30.
Report giữ fingerprint BEST/package/template, runtime, đối chiếu call/hash; không tạo summary thứ hai.
C2 v7-c-prefill2048-a152-01 acc1 PREPARED; snapshot inference nguyên chunk2048, preflight4 và 482 unittest/Ruff328 PASS; chờ C1 và acc1 idle.
Public runner đã tích hợp frozen gate, shard317, smoke5 riêng và exact runtime; preflight4 tổng hợp, 482 unittest và Ruff327 PASS. Chưa chạy public.
Đã merge A tại 5b642f3; runner chunk2048: full unittest 475 PASS, Ruff 324 file PASS. Public chưa gửi.
Scan PID/command/start lúc 03:16:57 không còn job model Mac; PID transport25559 của phiên khác giữ nguyên. C vẫn không chạy model Mac.
Không chạy model Mac, không dùng acc2/acc4/acc5, không dùng dev-B/validation, không ghi BEST.
ASR manifest đã sort file để tái lập hash, test byte-identical PASS; chỉ áp dụng snapshot CUDA mới, không sửa snapshot đang chạy.
## Giờ GPU (acc1, acc3)
Quota kiểm trực tiếp 02:26 VN: acc1 còn 24,04 giờ; acc3 còn 28,54 giờ trước EOS20.
Acc1: ba 404 có lastRun từ tháng8–9, không thể còn phiên12giờ. Run gần nhất từng ERROR; cần query đúng enum sau03:25:xx trước push.
Nếu cả hai hết giờ thì chờ reset 07/11 07:00 VN; không mượn tài khoản B.
## Việc người dùng làm
acc3, notebook-zaic26-v6-cuda-eos-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, dataset lifemate-v7-c-prefill2048-s20-01 và notebook-zaic26-v7-c-prefill2048-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; private.
Link chứa tài khoản sẽ nằm trong metadata local outputs/kaggle và chat, không commit danh tính.
