# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T04:10:47.457344+07:00, commit nền 2e200b4
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc1: v7-c-exactcache-a152-01 SUBMITTED lúc04:04:12; kiểm từ04:14:12 VN; đủ152 audio, budget3h; chưa suy kết quả.
acc3: v7-c-fixedfp16-s2-02 SUBMITTED lúc04:05:33; kiểm từ04:15:33 VN; smoke2 policy FP16, budget15 phút.
Snapshot riêng từ EOS2/EOS20 chỉ đổi giữ đúng cuối prefix; chunk 512, model, prompt, few-shot và watchdog 30 giây giữ nguyên.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST C1+L3+E5+L5: audio Mac 14,818296; timeout 1/152; P95 28,0554 giây.
EOS20 T4/FP16: điểm 12,5 so Mac cùng 20 mẫu 15,0; timeout 2/20, không lỗi, 2 mẫu không call; P95 30,2898 giây.
Chunk2048 T4/FP16: điểm 12,5; timeout 4/20, không lỗi, 2 mẫu không call; P50 22,1307 / P95 30,2863 giây. Đã bỏ.
Exact-cache T4/FP16: điểm 12,5 so Mac20 15,0; timeout1/20, lỗi0, không call2, P50 19,8007/P95 29,8809. Smoke vận hành PASS.
Chưa có cổng CUDA152 PASS; smoke20 không chứng minh điểm đủ152. cuda.json giữ lịch sử, BEST không đổi.
## Submission public trên Kaggle
Chưa chạy. BEST trùng pub-l5-01 của A (634 mẫu,5 timeout,149 không call); không tạo trùng, không đọc prediction public.
Public runner giữ đúng dtype đã đo, frozen gate, shard 317, smoke5 và kiểm source/runtime; exact-cache chỉ sau cổng152 tương ứng.
## Docker
Runtime-only build01 lỗi index PyTorch thiếu setuptools81 đã ghim; thêm PyPI, giữ version; build02 mới sau test500/Ruff PASS.
prepare_cuda_release khóa package/runtime, ghép đúng Python và constraints từ freeze đã đo; CPU structural-smoke2 không model/prediction.
Bắt buộc cổng explicit FP16 trước A30 để tránh auto chuyển BF16; code có flag nhưng chưa đo CUDA flag mới.
seal_cuda_package đã dựng đúng59 file từ checkpoint local và metadata smoke, hash khớp; không nạp model. Chưa là release qua gate.
Cần cổng152 với release entrypoint và Docker CPU2 trước khuyến nghị; source/weight chỉ copy sau kiểm hash.
Smoke2 fixed-FP16 v7-c-fixedfp16-s2-02 đã gửi acc3 sau C2; giữ bản01 chưa chạy. Docker cuối vẫn cần cổng explicitFP16 full152.
## Đã xong / Kế tiếp
Đã merge A tại 35247e5 (chỉ HANDOFF); worktree codex/lifemate-deploy dùng symlink tương đối outputs/models/data-local.
Có đúng một lịch LifeMate v7 C — tiếp tục mỗi giờ, ACTIVE; prompt đọc HANDOFF/state/C và có lệnh dừng.
500 unittest với DATA_ROOT và PYTHONPATH=src, Ruff lint/format339 file PASS; chỉ commit/push nhánh deploy.
Exact-cache smoke20 và bản đủ152 đều preflight bốn bố cục PASS, không chạy model Mac.
C2 đã gửi sau smoke20 và preflight4 PASS; journal một dòng status submitted, chấm local sau khi hoàn tất; BEST hash giữ nguyên.
Bản chunk2048-a152 BLOCKED vì parent hồi quy; giữ nguyên artifact. EOS20/chunk2048/exact-cache đã journal đúng một dòng mỗi run.
Chunk2048 không giảm prefill đầu (6,6722 so 6,3893 giây), lượt sau chậm hơn (1,4397 so 0,4986); đây là căn cứ thử exact-cache.
A4 audio152 chạy bên A từ04:04:16, PID worker84456 đã kiểm command/start; không phải public634; C không nạp model Mac.
Không sửa source/state/reservation A/B, BEST, lịch sử CUDA, dev-B/validation hoặc outputs/submissions.
## Giờ GPU (acc1, acc3)
Quota sau exact-cache: acc1 còn24,04 giờ; acc3 còn27,66 giờ; kiểm trước upload C2.
Acc1 newest run ERROR đã xác minh; ba lỗi404 là run tháng8–9 quá tuổi phiên12 giờ. Không có GPU job active trên acc1.
Nếu cả hai hết giờ thì chờ reset 07/11 07:00 VN; không mượn acc2/acc4/acc5.
## Việc người dùng làm
acc3, notebook-zaic26-v7-c-fixedfp16-s2-02 và dataset cùng job: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Link ở metadata local outputs/kaggle/v7-c-fixedfp16-s2-02/{kernel/kernel-metadata.json,dataset/dataset-metadata.json}; không commit danh tính.
acc1, notebook-zaic26-v7-c-exactcache-a152-01 và dataset cùng job: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Định danh/link mở từ metadata local outputs/kaggle/v7-c-exactcache-a152-01/{kernel/kernel-metadata.json,dataset/dataset-metadata.json}; không commit danh tính.
acc3, notebook-zaic26-v7-c-exactcache-s20-01 và dataset lifemate-v7-c-exactcache-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, notebook-zaic26-v6-cuda-eos-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, notebook-zaic26-v7-c-prefill2048-s20-01 và dataset cùng job: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
Link chứa tài khoản chỉ ở metadata local outputs/kaggle và chat; không commit danh tính.
