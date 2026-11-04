# HANDOFF v7.2 Phiên A — 2026-11-04T12:12:42+07:00 — ACTIVE
## Đang làm
Người dùng đã cho tiếp tục. user_paused=false; đúng lịch A mỗi giờ ACTIVE đã xác minh, không tạo lịch mới. Mac chỉ làm CPU nhẹ và Kaggle CLI.
A2: run01/run02 ERROR trước mẫu đầu, đã journal đúng một row/run; dùng0,13h/0,12h GPU. Run02 xác định PEFT0.21.2 probe TorchAO0.10.0 rồi ImportError. Đã sửa explicit standard Linear với guard CUDA FP16; retry03 preflight4 PASS, chờ claim/push.
A0: v7-a-pub-asr2-trial-01 trên acc3, private version1, RUNNING12:17:22; kiểm tiếp từ12:27:22. Ngoại lệ bỏ gate đúng một trial634; chưa có submission hoàn tất.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên. Mốc Kaggle A1 hợp lệ:22,730263 điểm/152,10 timeout,0 lỗi,11 mẫu không call, P5019,351575/P9530,267403giây. Gate public FAIL vì timeout>3.
Mac audio18,283873/gold32,425856 chỉ là lịch sử. Hai BEST chưa đổi; chưa final_candidate.
## Đã xong
A1 v7-c-asr2-a152-01 COMPLETE; provenance/input/runtime kiểm đạt. Aggregate research/lifemate/v71-a1-kaggle-control-summary.json, đúng một row experiments.jsonl; cuda.json đã có control để C dùng, không chạy trùng.
Control SHA256 b9242b716b8a50fcd05c2270924e469c6c1169c8b592cc0f8ea1653dcf10e566 giữ nguyên. GPU thực khoảng1,08h theo quota22,87→21,79, độ phân giải0,01h; claim acc1 done.
A2 tải bằng key chủ sở hữu được người dùng cho phép: adapter61,96MiB và3 hồ sơ, không tải9GB base. Hash/license/base/checkpoint đạt,16.232.448 tham số/124 lớp LoRA; model được nạp trên Kaggle.
Giữ chỗ acc2 dưới mkdir lock sau kiểm inventory/quota:22,85h cao nhất trong các account rảnh đủ3h+3h dự phòng. Acc2 đọc được dataset control private acc1; chỉ upload adapter nhỏ, dataset READY.
Retry03 giữ pip/control nguyên trạng, chọn PEFT Linear chuẩn cho124 layer đã kiểm kiểu/dtype/device. Full555tests và Ruff370file PASS; kiểm dispatcher từ wheel PEFT0.21.2 bằng stub đạt, không nạp tensor/model Mac.
CPU A4: control Kaggle có83/143 call đọc chưa khớp (44 thiếu tên/số lượng,39 sai argument), chỉ2 mẫu zero-call với gold chỉ đọc. Báo cáo read-call-gap-v72-kaggle.json; ưu tiên LLM train, không lặp current-read đã loại.
E5a CPU đã kiểm530 ví dụ train,895 user-turn đổi sang T009 ASR; call/result/ranking giữ nguyên, hash nguồn đạt. Chờ A2 trước thí nghiệm mới.
## Kế tiếp
Poll riêng A0/A2 cách ít nhất10phút theo next_status_after; helper outputs/kaggle/v72-a-inventory-01/status.py bỏ qua job terminal. Không tạo job trùng hoặc sửa snapshot đang chạy.
A2 xong: tải output nhẹ vào results; chạy outputs/kaggle/v71-a-llm-fast-a152-01/score_returned.py với control152, kiểm toàn bộ pip/source/input/hash/tensor rồi paired bootstrap và guard empty/timeout. Chưa quyết giữ/bỏ trước khi đủ provenance.
A0 xong: make_submission/validate đủ634ID; ghi trial chưa qua gate và timeout/0call so với5/149; cập nhật public-submissions.md, claim acc3 done. Không đọc public prediction để tuning.
A3 theo nguồn private/hash B giao; main B đang resume, chưa có main model mới. A4 chỉ CPU phân tích dev-A/train khi chờ. Dev-B sau gain≥3; validation khi B hết train và A3 đo hết.
Nếu BEST đổi: đồng bộ hai BEST, yêu cầu public cho C, merge nhánh B/C rồi full unittest/Ruff và push draft PR#7.
## Kaggle
T4×2 FP16; cùng152 ID và pip để so cặp. Notebook/dataset private. Claim A bận acc2/acc3; mỗi account một job GPU, tối đa3 account/phiên.
## Ngân sách
Dev-B2/6, validation0/2 giữ nguyên. Quota30h/tuần, reset07/11 07:00VN; A2 cap10800s, trial cap25200s. Không dùng budget làm giờ thực.
## Reservation của phiên submission
Pool acc1–acc7 v7.2; không đọc accounts.json. Không giải phóng claim B/C; acc6 unavailable theo smoke B.
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4×2 | 21,79h | A control COMPLETE; quota trước claim A2 |
| acc2 | OK | OK | T4×2 | 22,60h | Run02 failed0,12h; retry03 chờ claim |
| acc3 | OK | OK | T4×2 | 25,30h lúc10:25 | Trial A còn chạy; quota cần refresh |
| acc4 | OK | OK | T4×2 | 18,58h | Main cũ B đã terminal; quota trước claim A2 |
| acc5 | OK | OK | T4×2 | 27,23h lúc11:30 | Claim C convolution; không chạm |
| acc6 | OK | OK | ERROR | 30h lịch sử | B đánh unavailable, chờ quyền GPU/phone |
| acc7 | OK | OK | T4×2+Internet | Cần refresh | Claim B main-resume; không chạm |
## Đã bỏ qua vì bị cấm
Không model Mac/dọn disk/helper/browser, không resume public Mac117/634, không tuning public, không giả gate PASS, không portal/Drive hoặc lịch mới.
## Việc người dùng làm
Share notebook A2 và dataset adapter trên acc2 cho group Zalo AI Challenge 2026 quyền xem; tương tự control/trial. Acc6 cần kiểm quyền GPU/phone; chưa dùng tới khi smoke đạt.
