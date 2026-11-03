# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T06:45:05+07:00, commit nền 3968980
TẠM DỪNG theo yêu cầu mới “đọc rồi lưu handoff rồi dừng”; chỉ tiếp tục khi người dùng yêu cầu.
Lịch lifemate-v7-c-ti-p-t-c-m-i-gi PAUSED. Chưa push/query job mới sau follow-up; không hủy job cũ.
## Chỉ thị mới đã đọc và lưu
research/lifemate/codex-v7-C-kaggle-only.md ghi đè các điểm xung đột của prompt v7 C.
Mọi model run, gộp adapter/chuyển đổi đều trên Kaggle; Mac chỉ code/test/preflight/đóng gói/chấm nhẹ/Docker cấu trúc.
A dùng acc1; B dùng acc2/acc4/acc5; C CHỈ acc3. Mượn tài khoản phải có outputs/handoff/accounts.json.
Mọi so giữ/bỏ dùng Kaggle cùng T4×2, dtype và version pip; số Mac chỉ là lịch sử.
C dùng CUDA152 của A, không chạy trùng; nhận public qua outputs/handoff/public-requests.json, chạy acc3.
## Job Kaggle đang chạy (trạng thái cuối đã biết)
acc3 notebook-zaic26-v7-c-asr2-s20-01: version1 push06:24:13, T4/FP16, budget3600 giây.
Lần status cuối06:34:32: RUNNING; chưa biết trạng thái hiện tại. Chỉ query từ06:44:32 khi được tiếp tục.
Smoke chưa tải/chấm/journal; tải results rồi ghi đúng một summary/journal row, không so trực tiếp với Mac.
Dataset smoke acc3 và full152 acc1 đều private READY/version1; không còn upload local.
Gói outputs/kaggle/v7-c-asr2-a152-01 CHƯA push, chuyển A quản lý; đây là ứng viên ASR2, không phải control ASR gốc.
## Cổng CUDA / BEST
outputs/BEST.json vẫn C1+L3+E5+L5+ASR2; C không sửa BEST. Follow-up giao A dựng control ASR/LLM gốc trên Kaggle.
BEST Mac18,283873 và timeout2/152 chỉ giữ lịch sử, không dùng quyết định cổng mới.
BEST cũ: EOS20 điểm12,5/timeout2; exact-cache20 điểm12,5/timeout1; fs1024 smoke20 điểm12,5/timeout0.
Exact-cache152 cũ điểm12,719298, timeout12/152, lỗi0; chưa đạt ngưỡng timeout. Delta với Mac cũ không áp dụng nữa.
Chưa có cổng CUDA152 hợp lệ cho BEST mới. Reporter hiện còn nhánh so Mac: cần thay trước khi chấm/cấp gate mới.
## Submission public trên Kaggle
A đã dừng pub-asr2-01 Mac và released reservation06:41:40; giữ kết quả dở như lịch sử, không chạy tiếp trên Mac.
public-requests.json và accounts.json chưa tồn tại lúc đọc06:43:52; C không tự tạo yêu cầu public hay mượn tài khoản.
## Docker
Runtime-only linux/amd64 lifemate-runtime:v7-c-py313-02: offline Python3.13.16/Torch2.11.0+cu130 PASS.
CPU structural-smoke2 PASS; fixed-FP16 smoke2 BEST cũ PASS. Chưa có Docker cuối qua entrypoint152.
Mac được build/CPU cấu trúc2 với nice; chất lượng/tốc độ kiểm Kaggle acc3, cùng entrypoint/pip.
## Đã xong / Kế tiếp
Nhánh C tại3968980 đã push; fetch thấy A3aa29a8 nhưng CHƯA merge vì người dùng yêu cầu dừng.
Lần code check gần nhất:543 unittest với DATA_ROOT, Ruff lint/format PASS. Không code/model run mới trong follow-up.
ASR2 FP16 đã kiểm782426112 tham số, hash7 file/run.json khớp B, licence Apache-2.0 tại revision ghim.
B đã bàn giao asr-ft-epoch2-01 và llm-ft-fast-01; chưa có kaggle_source lúc đọc, đợi B bổ sung theo follow-up.
Khi tiếp tục: đọc follow-up/state/BEST/models/accounts/requests; kiểm PID/reservation; xử lý smoke acc3 cũ trước.
## Giờ GPU
Lần query06:12: acc3 còn27,21 giờ trước ASR2 smoke; phải query lại khi tiếp tục. Không gửi job dài khi dưới3 giờ.
Quota reset07/11 07:00 VN; acc1 thuộc A, không tự dùng. C không có ngoại lệ chạy model trên Mac.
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
