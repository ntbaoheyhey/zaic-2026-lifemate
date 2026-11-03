# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T05:35:37+07:00, commit nền 464a0fa
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc1: exactcache-a152-01 COMPLETE; đã tải/chấm/kiểm provenance. Không còn job GPU C chạy trên acc1.
acc3: v7-c-fs1024-s20-01 SUBMITTED lúc 2026-11-04T05:34:52+07:00; T4/FP16,20 mẫu, dự kiến khoảng20 phút. Status cách ít nhất10 phút.
Snapshot riêng từ EOS2/EOS20 chỉ đổi giữ đúng cuối prefix; chunk 512, model, prompt, few-shot và watchdog 30 giây giữ nguyên.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST C1+L3+E5+L5: audio Mac 14,818296; timeout 1/152; P95 28,0554 giây.
EOS20 T4/FP16: điểm 12,5 so Mac cùng 20 mẫu 15,0; timeout 2/20, không lỗi, 2 mẫu không call; P95 30,2898 giây.
Chunk2048 T4/FP16: điểm 12,5; timeout 4/20, không lỗi, 2 mẫu không call; P50 22,1307 / P95 30,2863 giây. Đã bỏ.
Exact-cache T4/FP16: điểm 12,5 so Mac20 15,0; timeout1/20, lỗi0, không call2, P50 19,8007/P95 29,8809. Smoke vận hành PASS.
C2 exact-cache152 T4/FP16 FAIL: điểm12,719298 so Mac14,818296 (−2,098997); timeout12/152, lỗi0, không call23; P50 19,895/P95 30,297 giây.
## Submission public trên Kaggle
Chưa chạy. BEST trùng pub-l5-01 của A (634 mẫu,5 timeout,149 không call); không tạo trùng, không đọc prediction public.
Public runner giữ đúng dtype đã đo, frozen gate, shard 317, smoke5 và kiểm source/runtime; exact-cache chỉ sau cổng152 tương ứng.
## Docker
Runtime-only build02 linux/amd64 đã xong: lifemate-runtime:v7-c-py313-02; runtime offline PASS Python3.13.16/Torch2.11.0+cu130 và package đã ghim.
prepare_cuda_release khóa package/runtime, ghép đúng Python và constraints từ freeze đã đo; CPU structural-smoke2 không model/prediction.
Explicit FP16 smoke2 T4 PASS: 0 timeout, 0 lỗi, 0 không call; P50 13,499/P95 17,144 giây; policy thực tế float16. Chưa có cổng152.
Đã seal package FP16 explicit: outputs/release/v7-c-fixedfp16-smoke-package-01, 59 file khớp hash CUDA; SHA a3d82ff50faae845851c3c4577400e45cf5b75aee6db028a8fe4d17ad101c765. Chưa qua gate.
Docker CPU structural2 PASS: 2 input, 2 audio, không model/prediction; đây là package smoke, final release vẫn cần cổng152 đúng entrypoint.
Fixed-FP16 smoke2 PASS, full152 fixedfp16-a152-01 đã preflight nhưng BLOCKED vì C2 fail; giữ nguyên artifact, chưa push.
## Đã xong / Kế tiếp
Đã merge origin/codex/lifemate-autopilot tại 3a107c8; chỉ aggregate/HANDOFF, giữ nguyên frozen source các job đang chạy.
Có đúng một lịch LifeMate v7 C — tiếp tục mỗi giờ, ACTIVE; prompt đọc HANDOFF/state/C và có lệnh dừng.
503 unittest với DATA_ROOT và PYTHONPATH=src, Ruff lint/format341 file PASS; preflight mới chặn title/slug lệch trước upload.
Exact-cache smoke20/full152 qua preflight4; explicit-FP16 smoke2 đã xong; không chạy model Mac.
Soi5 mẫu đã xong: 3 khác ASR, 2 cùng ASR/context nhưng hành động khác; chưa chứng minh lỗi template/EOS.
Đã push fs1024-s20-01: chỉ giảm few-shot2048→1024, frozen exact-cache; preflight4 PASS.
Fs1024-a152-01 trên acc1 đã chuẩn bị/preflight4 PASS; chỉ push sau smoke PASS, BEST còn nguyên và acc1 rảnh.
Bản chunk2048-a152 BLOCKED vì parent hồi quy; giữ nguyên artifact. EOS20/chunk2048/exact-cache đã journal đúng một dòng mỗi run.
Chunk2048 không giảm prefill đầu (6,6722 so 6,3893 giây), lượt sau chậm hơn (1,4397 so 0,4986); đây là căn cứ thử exact-cache.
A đã loại A4 sau audio; đang chạy ASR2 agent audio152, supervisor PID90141 đã kiểm. BEST vẫn C1+L3+E5+L5, chưa final_candidate.
Không sửa source/state/reservation A/B, BEST, lịch sử CUDA, dev-B/validation hoặc outputs/submissions.
## Giờ GPU (acc1, acc3)
Quota sau exact-cache: acc1 còn24,04 giờ; acc3 còn27,50 giờ; kiểm trước upload C2.
Acc1 newest run ERROR đã xác minh; ba lỗi404 là run tháng8–9 quá tuổi phiên12 giờ. Không có GPU job active trên acc1.
Nếu cả hai hết giờ thì chờ reset 07/11 07:00 VN; không mượn acc2/acc4/acc5.
## Việc người dùng làm
acc3, notebook-zaic26-v7-c-fs1024-s20-01 và dataset lifemate-v7-c-fs1024-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private. Link trong metadata local cùng job.
acc3, notebook thật notebook-zaic26-v7-c-fixedfp16-s2-01 và dataset v7-c-fixedfp16-s2-02: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Link ở metadata local outputs/kaggle/v7-c-fixedfp16-s2-02/{kernel/kernel-metadata.json,dataset/dataset-metadata.json}; không commit danh tính.
acc1, notebook-zaic26-v7-c-exactcache-a152-01 và dataset cùng job: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Định danh/link mở từ metadata local outputs/kaggle/v7-c-exactcache-a152-01/{kernel/kernel-metadata.json,dataset/dataset-metadata.json}; không commit danh tính.
acc3, notebook-zaic26-v7-c-exactcache-s20-01 và dataset lifemate-v7-c-exactcache-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, notebook-zaic26-v6-cuda-eos-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, notebook-zaic26-v7-c-prefill2048-s20-01 và dataset cùng job: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Link chứa tài khoản chỉ ở metadata local outputs/kaggle và chat; không commit danh tính.
