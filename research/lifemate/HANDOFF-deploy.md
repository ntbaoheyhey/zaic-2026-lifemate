# HANDOFF v7 Phiên C (Deploy) — 2026-11-04T09:08:08+07:00, nền A 9fad8e8
ĐÃ TIẾP TỤC theo người dùng “tiếp tục việc của bạn, không cần dọn disk”; không dọn dung lượng.
Lịch C lifemate-v7-c-ti-p-t-c-m-i-gi ACTIVE, giữ đúng lịch cũ; dừng khi người dùng nhắn dừng.
## Job Kaggle đang chạy
A đang quản lý trial v7-a-pub-asr2-trial-01 trên acc3; đọc state A/request mới nhất, không tạo trùng hoặc sửa state A.
Lần status A gần nhất 2026-11-04T09:01:42+07:00: RUNNING; C không query trùng, acc3 đang bận.
ASR2 smoke v7-c-asr2-s20-01 đã COMPLETE; C xác minh lại output và provenance local, không chạy model mới.
Run này đã có đúng một journal row tại experiments.jsonl của A và một summary; không thêm row/summary thứ hai.
## Cổng CUDA / BEST
BEST giữ nguyên C1+L3+E5+L5+ASR2; không sửa BEST, state/reservation A/B hoặc source đóng băng đang chạy.
ASR2 smoke20:3 timeout,0 lỗi,0 mẫu zero-call,P95=30,298935giây; chưa đạt smoke, chưa có gate152.
Reporter mới chỉ so Kaggle; kiểm cùng BEST/config/152ID/package/GPU/dtype/runtime/pip freeze, chấm cả timeout.
Thiếu tham chiếu Kaggle152 của A thì gate đóng; báo cáo cũ so Mac không cấp public/Docker mới.
Để tiếp nhận run152 của A, dùng --results/--deployment-run và --reference-results/--reference-deployment-run cùng run.
C không chạy trùng đánh giá acc1; số Mac chỉ lịch sử. Chờ A cung cấp control và run đúng BEST.
## Submission public trên Kaggle
Trial634 do người dùng cho phép bỏ gate riêng một lần; A đã khởi chạy, C không tạo bản thứ hai.
Không dùng prediction/điểm public để tuning; A đang tiếp tục xử lý trial, C chỉ theo dõi handoff.
## Docker
Runtime-only linux/amd64 Python3.13.16/Torch2.11.0+cu130 và CPU structural-smoke2 đã PASS trước đây.
Chưa có Docker cuối: cần gate152 đúng BEST, fixed FP16, cùng entrypoint và version trên Kaggle.
## Đã xong / Kế tiếp
Đã fetch và merge origin/codex/lifemate-autopilot 9fad8e8; code mới chặn gate so Mac, giữ ngoại lệ trial đúng phạm vi.
Full550 unittest với DATA_ROOT và PYTHONPATH=src:scripts PASS; Ruff lint/format370 file PASS; không model run mới.
PID94873/99026/99324 không còn; state A/B không có reservation active/job model local lúc kiểm.
B còn thiếu kaggle_source cho ASR2/LLM fast; không tải model lớn về Mac rồi upload lại.
Chờ A gate152 và acc3 rảnh; sau đó smoke sửa một yếu tố nếu cần, public hợp lệ, Docker cuối.
## Giờ GPU
acc3 còn26,63/30 giờ, query09:05 ngày04/11; reset07/11 07:00 VN. Dưới3 giờ không gửi job dài.
A acc1; B acc2/acc4/acc5; C chỉacc3. accounts.json chưa có dòng nhường; không mượn tự ý.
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
