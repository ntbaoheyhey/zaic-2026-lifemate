# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T06:36:36+07:00, commit nền 6aaeb71
TẠM DỪNG theo yêu cầu người dùng; chỉ tiếp tục khi người dùng nói “tiếp tục”.
Lịch lifemate-v7-c-ti-p-t-c-m-i-gi đã PAUSED; không hủy job Kaggle, không mở job mới.
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc3, notebook-zaic26-v7-c-asr2-s20-01: version1 push06:24:13, T4/FP16, budget3600 giây.
Lần status cuối06:34:32: RUNNING. Chỉ query lại từ06:44:32; khi tiếp tục kiểm job cũ trước, không push trùng.
Dataset ASR2 smoke acc3 và full152 acc1 đều private READY/version1; upload đã xong, không còn PID upload.
acc1 v7-c-asr2-a152-01 chưa push GPU; preflight4 PASS, chờ smoke PASS và BEST không đổi.
ASR2 smoke chưa tải/chấm/journal; khi hoàn tất tải results rồi ghi đúng một summary và một journal row.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST C1+L3+E5+L5+ASR2: Mac18,283873; timeout2/152; P95 27,3591 giây. Chưa có CUDA152 cho ASR2.
Các số sau thuộc BEST cũ C1+L3+E5+L5, Mac14,818296; không chứng minh BEST mới qua cổng.
EOS20 T4/FP16: điểm12,5; timeout2; lỗi0; không call2; P95 30,290 giây.
Chunk2048: timeout4/20, điểm12,5; đã bỏ. Exact-cache20: điểm12,5; timeout1; không call2; P95 29,881.
Exact-cache152 FAIL: điểm12,719298, delta−2,098997; timeout12/152; lỗi0; không call23; P95 30,297.
Fs1024 smoke20: điểm12,5; timeout0; lỗi0; không call3; P95 28,969. Full152 cũ BLOCKED do BEST đổi.
## Submission public trên Kaggle
A đang giữ reservation pub-asr2-01 full634 trên Mac; lần kiểm PID94873/94874 bắt đầu05:57:12 và reservation06:29.
C không tạo public trùng; C3 vẫn cần đúng BEST/GPU qua cổng152, registry A và tổng tối đa2/ngày.
## Docker
Runtime-only linux/amd64 lifemate-runtime:v7-c-py313-02: offline Python3.13.16/Torch2.11.0+cu130 PASS.
CPU structural-smoke2 PASS, không load model; không build/run Docker CPU khi A public634 chạy.
Fixed-FP16 smoke2 BEST cũ PASS; package outputs/release/v7-c-fixedfp16-smoke-package-01 seal59 file.
Docker cuối chưa đủ điều kiện: cần BEST mới qua CUDA152 bằng entrypoint cuối, rồi CPU smoke và export/hash.
## Đã xong / Kế tiếp
Merge origin/codex/lifemate-autopilot bd03282 vào C; commit merge8b42d83; không merge main.
543 unittest với DATA_ROOT và PYTHONPATH=src:scripts, Ruff lint/format PASS; chỉ kiểm CPU, không model Mac.
ASR2 FP16: 782426112 tensor elements, hash7 file/run.json khớp B, licence Apache-2.0 tại revision ghim.
BEST↔handoff B↔FP16↔CUDA được khóa; giữ source exact-cache/few-shot2048 và watchdog30 cho ASR2 smoke.
Khi người dùng tiếp tục: đọc state/BEST/models, kiểm PID/reservation; kiểm/download/chấm smoke cũ, rồi quyết định C2.
## Giờ GPU (acc1, acc3)
Lần query06:12: acc1 còn22,87 giờ, acc3 còn27,21 giờ; số acc3 chưa trừ ASR2 smoke đang chạy.
Nếu cả hai hết giờ thì chờ reset07/11 07:00 VN; không dùng acc2/acc4/acc5.
## Việc người dùng làm
acc1, dataset ASR2-a152-01: https://www.kaggle.com/datasets/nguynlthanhhuy/lifemate-v7-c-asr2-a152-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, ASR2-s20-01: notebook https://www.kaggle.com/code/hangnguyen12345/notebook-zaic26-v7-c-asr2-s20-01; dataset https://www.kaggle.com/datasets/hangnguyen12345/lifemate-v7-c-asr2-s20-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, dataset lifemate-v7-c-asr2-s20-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, v7-c-fs1024-s20-01: notebook https://www.kaggle.com/code/hangnguyen12345/notebook-zaic26-v7-c-fs1024-s20-01; dataset https://www.kaggle.com/datasets/hangnguyen12345/lifemate-v7-c-fs1024-s20-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, v7-c-fixedfp16-s2-02: notebook https://www.kaggle.com/code/hangnguyen12345/notebook-zaic26-v7-c-fixedfp16-s2-02; dataset https://www.kaggle.com/datasets/hangnguyen12345/lifemate-v7-c-fixedfp16-s2-02; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc1, v7-c-exactcache-a152-01: notebook https://www.kaggle.com/code/nguynlthanhhuy/notebook-zaic26-v7-c-exactcache-a152-01; dataset https://www.kaggle.com/datasets/nguynlthanhhuy/lifemate-v7-c-exactcache-a152-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, v7-c-exactcache-s20-01: notebook https://www.kaggle.com/code/hangnguyen12345/notebook-zaic26-v7-c-exactcache-s20-01; dataset https://www.kaggle.com/datasets/hangnguyen12345/lifemate-v7-c-exactcache-s20-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, v7-c-prefill2048-s20-01: notebook https://www.kaggle.com/code/hangnguyen12345/notebook-zaic26-v7-c-prefill2048-s20-01; dataset https://www.kaggle.com/datasets/hangnguyen12345/lifemate-v7-c-prefill2048-s20-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
acc3, v6-cuda-eos-s20-01: notebook https://www.kaggle.com/code/hangnguyen12345/notebook-zaic26-v6-cuda-eos-s20-01; dataset https://www.kaggle.com/datasets/hangnguyen12345/lifemate-v6-cuda-eos-s2-01; mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private.
