# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T06:28:14+07:00, commit nền cff557f
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, dự kiến xong)
acc3 ASR2-s20-01 đã push version1 lúc06:24:13, T4/FP16, budget3600 giây; kiểm status sớm nhất06:34:13.
Dataset ASR2 smoke acc3 READY; full152 đã upload private acc1, chờ server xử lý và smoke; chưa push GPU.
Hai gói preflight4 PASS và khớp BEST/hash notebook; giữ inference source exact-cache và few-shot2048.
## Cổng CUDA (cấu hình, GPU, điểm, timeout, P95, qua/không)
BEST mới C1+L3+E5+L5+ASR2: Mac18,283873; timeout2/152; P95 27,3591 giây. Chưa có CUDA152 cho ASR2.
Các số sau thuộc BEST cũ C1+L3+E5+L5, Mac14,818296; không dùng để tuyên bố BEST mới qua cổng.
EOS20 T4/FP16: điểm12,5 so Mac20 15; timeout2, lỗi0, không call2; P95 30,290 giây.
Chunk2048 T4/FP16: timeout4/20, điểm12,5, P95 30,286; đã bỏ, full152 BLOCKED.
Exact-cache20: điểm12,5; timeout1, lỗi0, không call2; P50 19,801/P95 29,881; smoke vận hành PASS.
Exact-cache152 FAIL: điểm12,719298, delta−2,098997; timeout12/152, lỗi0, không call23; P95 30,297.
Fs1024 smoke20: điểm12,5; timeout0, lỗi0, không call3; P50 18,343/P95 28,969. Chưa có chất lượng152.
Fs1024-a152-01 BLOCKED do BEST đổi; giữ artifact, không push. Mỗi model run đã có đúng một journal row.
## Submission public trên Kaggle
A đang tạo pub-asr2-01 full634 trên Mac, PID94873 bắt đầu05:57:12. C không tạo trùng; không đọc prediction public.
C3 vẫn cần đúng BEST/GPU qua cổng152, kiểm registry A và tổng tối đa2/ngày trước smoke5/shard317.
## Docker
Runtime-only linux/amd64 lifemate-runtime:v7-c-py313-02: offline Python3.13.16/Torch2.11.0+cu130 PASS.
CPU structural-smoke2 PASS, không load model. Không build/run Docker CPU trong lúc A public634 đang chạy.
Fixed-FP16 smoke2 trên BEST cũ PASS; package outputs/release/v7-c-fixedfp16-smoke-package-01 đã seal59 file.
Full fixedfp16-a152-01 cũ BLOCKED sau C2 fail; Docker cuối vẫn cần đúng BEST mới qua CUDA152 bằng entrypoint cuối.
## Đã xong / Kế tiếp
Đã fetch/merge origin/codex/lifemate-autopilot tại a0b8f7a; giữ source/output cũ, không merge main.
ASR2 FP16: 782426112 tensor elements, hash7 file và run.json khớp B; base revision và licence Apache-2.0 kiểm từ HF pin.
Helper mới khóa BEST↔handoff B↔FP16 export↔CUDA; setup chỉ tải LLM gốc và xác minh ASR đã gộp, không tải lại ASR gốc.
543 unittest sau merge A bd03282 với DATA_ROOT và PYTHONPATH=src:scripts, Ruff lint/format PASS; preflight4 đọc/checksum, không model Mac.
Kế tiếp: tải/chấm ASR2 smoke20, rồi acc1 CUDA152 nếu smoke PASS và BEST không đổi; watchdog30 không nâng.
Soi5 mẫu cũ: 3 khác ASR; 2 cùng ASR/context nhưng hành động khác. Chưa chứng minh lỗi template/EOS, không sửa theo mẫu.
Lịch duy nhất LifeMate v7 C — tiếp tục mỗi giờ ACTIVE; giữ để bắt BEST mới, dừng lịch/phiên khi người dùng nhắn dừng.
## Giờ GPU (acc1, acc3)
Acc1 còn22,87 giờ, acc3 còn27,21 giờ lúc06:12; inventory mới và job gần nhất của cả hai COMPLETE.
Nếu cả hai hết giờ thì chờ reset07/11 07:00 VN; không mượn acc2/acc4/acc5.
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
