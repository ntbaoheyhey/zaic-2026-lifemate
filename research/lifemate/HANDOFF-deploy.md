# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T03:33:16+07:00, commit nền 2ba6299
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc3 v7-c-exactcache-s20-01 đã gửi03:32:55, kiểm tiếp≥03:42:55; budget1giờ. Snapshot riêng giữ chunk512, chỉ đổi prefix boundary.
acc3 v6-cuda-eos-s20-01 COMPLETE kiểm lúc 02:48:21; kết quả đã tải/chấm local, provenance PASS.
acc3 v7-c-prefill2048-s20-01 COMPLETE lúc03:22:59; tải đủ và chấm local, provenance PASS; quyết định bỏ vì hồi quy timeout.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST C1+L3+E5+L5; audio Mac 14,818296, timeout 1/152, P95 28,0554 giây.
EOS20 T4/FP16: điểm 12,5 so Mac cùng20 15,0; timeout 2/20, 0 lỗi, 2 mẫu không call, P95 30,2898 giây.
Chunk2048 T4/FP16: điểm12,5 so Mac15,0; 4/20 timeout, 0 lỗi, 2 mẫu0call, P50 22,1307/P95 30,2863 giây. Không qua C1/CUDA.
## Submission public trên Kaggle
Chưa chạy. pub-l5-01 của A: 634 mẫu, 5 timeout, 149 mẫu không call. Không đọc prediction public.
## Docker
Chưa build; image pytorch2.11/cu130 amd64 có Python3.12, Kaggle đo3.13.16; cần runtime gate đúng image trước đóng gói.
Đã có prepare_cuda_release và CPU structural-smoke2: khóa package/runtime, bắt cổng explicit FP16 cho A30; 493 unittest/Ruff335 PASS, chưa build/chạy.
## Đã xong / Kế tiếp
Exact-cache smoke20 đã đóng băng từ EOS2/EOS20, chỉ đổi cache, chunk512; preflight4 và 488 unittest/Ruff331 PASS.
Đã tạo worktree codex/lifemate-deploy, symlink tương đối outputs/models/data-local và lưu prompt v7 C.
Đã tạo đúng một lịch LifeMate v7 C — tiếp tục mỗi giờ; id lifemate-v7-c-ti-p-t-c-m-i-gi, ACTIVE.
State riêng outputs/deploy-state.json ghi atomic; không sửa state hoặc reservation A/B.
Đã merge A tại 3cb6e9a; full unittest 457 PASS, Ruff lint/format 314 file PASS; EOS20 preflight4 PASS.
Cả EOS20 và chunk2048 đã journal đúng một dòng/run; cuda.json giữ đầy đủ lịch sử, không sửa BEST.
Chunk2048 không cải thiện prefill đầu (6,6722 so6,3893 giây), lượt sau chậm1,4397 so0,4986 do cache làm tròn thô hơn; xem snapshot tại đúng prefix ổn định.
Report giữ fingerprint BEST/package/template, runtime, đối chiếu call/hash; không tạo summary thứ hai.
C2 v7-c-exactcache-a152-01 đã preflight4, chờ parent smoke20; không upload/push trước PASS. Bản chunk2048-a152 vẫn BLOCKED.
Public runner hỗ trợ exact-cache sau cổng152, giữ kiểm source/runtime; 489 unittest và Ruff331 PASS. Chưa chạy public.
Đã merge A tại a2f62f6; 486 unittest và Ruff329 PASS. Public chưa gửi; snapshot CUDA giữ nguyên.
A4 gold152 đang chạy bên A từ03:19:56; ASR FT đã bỏ vì timeout5 so1. C không sửa source hoặc state của A.
Không chạy model Mac, không dùng acc2/acc4/acc5, không dùng dev-B/validation, không ghi BEST.
ASR manifest đã sort file để tái lập hash, test byte-identical PASS; chỉ áp dụng snapshot CUDA mới, không sửa snapshot đang chạy.
## Giờ GPU (acc1, acc3)
Quota kiểm trực tiếp 02:26 VN: acc1 còn 24,04 giờ; acc3 còn 28,54 giờ trước EOS20.
Acc1: newest run ERROR xác minh03:27; ba404 là run tháng8–9 quá tuổi phiên12giờ. Blocker inventory đã giải quyết; không có job GPU active.
Nếu cả hai hết giờ thì chờ reset 07/11 07:00 VN; không mượn tài khoản B.
## Việc người dùng làm
acc3, notebook-zaic26-v7-c-exactcache-s20-01 và dataset lifemate-v7-c-exactcache-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; private.
acc3, notebook-zaic26-v6-cuda-eos-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, dataset lifemate-v7-c-prefill2048-s20-01 và notebook-zaic26-v7-c-prefill2048-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; private.
Link chứa tài khoản sẽ nằm trong metadata local outputs/kaggle và chat, không commit danh tính.
