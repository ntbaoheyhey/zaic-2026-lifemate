# P-NOW — v9 ACTIVE, 2026-11-04T20:17:12+07:00
## Việc đang làm
Người dùng đã tiếp tục và báo nguồn đã có trong group; user_paused=false. Lịch A hiện có đã ACTIVE mỗi giờ; đang kiểm quyền đọc thực.
V1 xong: merge train952938a; disk_guard18a7cee đã push; AGENTS14dòng,656unittest+Ruff PASS; disk518,92GiB/NORMAL,2Docker images.
V2 đã chuẩn bị outputs/kaggle/v9-p-main-pair-a152-01, chưa claim/push; smoke20×2 rồi audio152×2,worker dùng chung,watchdog30 giữ actual calls/reload khi timeout.
Code V2 chưa commit: scripts/paired_main_audio.py, scripts/prepare_paired_main_audio.py, tests/test_paired_main_audio.py;660unittest có data BTC+Ruff PASS.
CPU2 Docker structural PASS với đúng torch2.11/cu130,transformers5.13,tokenizers0.22.2,accelerate1.12,numpy2.1.3,FLA0.6;stub ASR/LLM,không modelMac.
Preflight4 PASS; notebookSHA bfc56531f35c254c072e53cb2e6c7a006b6bce5612212537b97a389bbfe0ad71; chưa upload dataset.
## Job và quyền nguồn
P không có job Kaggle/Mac hoặc claim đang chạy; V4 chưa bắt đầu. Không huỷ job Kaggle nào khi dừng.
Main export acc8 đã đọc được từacc1–4,6 lúc20:18VN sau user share group;đang kiểm quota/inventory trước claim.
ASR2 nguồn acc5 đọc được từacc1–4,nhưng acc8 trả403. Không đổi public hoặc thao tác browser.
Inventory20:19:acc5/7/8 có ASR riêng,đã ghi unknown;acc1–4,6 rảnh. acc6 đọc được cả main+ASR2,quota28,27h cao nhất,được chọn V2.
R fastpair-h150 acc6 đã done theo claim19:36; không sửa/poll job R. Inventory/source evidence: outputs/kaggle/v9-p-account-check-01.
Quota20:18 acc1/2/3/4/5/6/7=21,49/20,70/20,77/18,58/24,30/28,27/23,45h;evidence outputs/kaggle/v9-p-account-check-02.
## Bước kế tiếp
Đọc INBOX/P-NOW/state/claims/df;bật lại đúng lịch A;kiểm source main acc1–4 và inventory thực;ghi unknown5/7 nếu vẫn mở/chưa claim.
Hoàn tất commit/push V2 sau gate (660 đã PASS);CPU2+preflight4 đã PASS; cập nhật metadata owner rồi preflight trước atomic claim,push một lần private,T4×2/FP16.
Control nguồn phục hồi mới outputs/kaggle/v9-p-main-control-source-01,ASR hardlink đúnghash;không sửa snapshot cũ hoặc tải weights main.
Đã nhận inbox19:40: S ở .worktrees/sub tạo main+E5 public634/3shard; P không làm trùng. V3 P chỉ tạo634 nếu FS0 thắng E5;không chạm S.
Sau V2 chạy và khi Mac khóa rảnh:V4 BEST gold152 rồi audio152 timeout60; chưa tạo khóa/job.
## Số liệu chốt
BEST C1+L3+E5+L5+ASR2 + LLM gốc:Kaggle22,730263/152,10timeout,11zero-call,P9530,267403;timeout gateFAIL;public22,59;BEST không đổi.
Main checkpoint000200 verified4.539.265.536tensor,tổngASR5.477.274.112,124lớp;metadata ở candidates.json verified_export và outputs/kaggle/v8-r-main-merge-fp16-02/results/merged-llm-fp16.
Đã loại FLA+soft27,5−1,99;soft24−1,55;FLA riêng−0,66;vLLM startup>90s;fastFT. Không đánh đổi điểm lấy latency;A30 chưa đo.
Dev-B2/6,validation0/2;chưa final_candidate;chỉ train full khi đúng lệnh người dùng.
