# HANDOFF v7.3 Phiên A — 2026-11-04T12:44:50+07:00 — PAUSED
## Đang làm
Người dùng yêu cầu tạm dừng; user_paused=true, đúng lịch A mỗi giờ đã PAUSED. Giữ job Kaggle và claim đang chạy, không push/nghiên cứu tiếp; không sửa lịch/state B/C.
A2: v71-a-llm-fast-a152-03 trên acc2, push 12:29:12, RUNNING 12:29:14, private đã xác minh; kiểm tiếp từ 12:39:14. Chỉ đổi LLM sang fast PEFT checkpoint131, cùng control152, ASR2 FP16 và watchdog30.
A0: v7-a-pub-asr2-trial-01 trên acc3, private version1, RUNNING 12:37:30; kiểm tiếp từ 12:47:30. Ngoại lệ bỏ gate đúng một trial634; chưa có submission hoàn tất.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên. Control Kaggle A1: 22,730263 điểm/152, 10 timeout, 0 lỗi, 11 mẫu không call; P50 19,351575/P95 30,267403 giây. Gate public FAIL vì timeout >3.
Mac audio18,283873/gold32,425856 chỉ là lịch sử. Hai BEST chưa đổi; chưa final_candidate.
## Đã xong
A1 v7-c-asr2-a152-01 COMPLETE; provenance/input/runtime đạt. Summary v71-a1-kaggle-control-summary.json và đúng một row journal; cuda.json đã có control để C dùng, không chạy trùng. GPU thực khoảng1,08h theo quota22,87→21,79; claim acc1 done.
A2 run01 ERROR trước mẫu đầu, worker EOFError; dùng0,13h. Run02 ERROR trước mẫu đầu, dùng0,12h; startup frames xác định PEFT0.21.2 dispatch_torchao đòi TorchAO>=0.16 trong khi control có0.10.0. Mỗi run đúng một journal/summary; output giữ nguyên, claim failed.
Retry03 chọn trực tiếp PEFT Linear chuẩn sau kiểm124 target đúng kiểu Linear/Parameter, CUDA FP16, không subclass/quantized. Không đổi pip hoặc sửa source control. Full555 unittest với PYTHONPATH=scripts/LIFEMATE_DATA_ROOT và Ruff370 file PASS; dispatcher từ wheel PEFT0.21.2 kiểm bằng stub đạt, không nạp model/tensor Mac.
Retry03 giữ chỗ acc2 dưới mkdir lock sau inventory/quota:22,60h cao nhất trong account rảnh đủ3h+3h. Preflight4 PASS; notebook SHA256 0e9f1dac4f60d518618c09c6d13b7dbac2fd3f9dea67ab1bb5689694f473e65a; code commit4c32fc5. Dùng lại dataset adapter private của run02, bytes/hash giống hệt; không upload thêm weights.
Adapter61,96MiB và3 hồ sơ tải bằng key owner được người dùng cho phép; hash/license/base/checkpoint đạt,16.232.448 tham số/124 layer. Không tải base9GB. Control và A2 đều chủ động dùng CUDA_VISIBLE_DEVICES=0 trên cấu hình T4; so cùng GPU/dtype/pip.
CPU A4: control có83/143 call đọc chưa khớp (44 thiếu tên/số lượng,39 sai argument), chỉ2 mẫu zero-call với gold chỉ đọc. read-call-gap-v72-kaggle.json; ưu tiên model train, không lặp current-read.
E5a v72-a-e5a-s2-01 đã đóng gói CPU:530 ví dụ train,895 user-turn đổi sang T009 ASR; call/result/ranking giữ nguyên. Preflight4 PASS, smoke2 cap900s; chưa claim/upload/push. Chờ A2 và kiểm lại BEST trước chạy; không có journal model run.
## Kế tiếp
Chờ người dùng cho tiếp tục. PIPELINE-01 chưa hoàn tất; ưu tiên v7.3 khi trở lại, vẫn ghi “chưa qua cổng timeout”. Các bước dưới đây chỉ thực hiện sau lệnh tiếp tục.
Poll A0/A2 cách ít nhất10 phút theo next_status_after bằng outputs/kaggle/v72-a-inventory-01/status.py; không tạo job trùng hoặc sửa snapshot đang chạy.
A2 xong: dùng download_outputs.py lấy output nhẹ; score_returned.py trong thư mục run03 kiểm152 ID, hash/tensor/explicit dispatcher, pip và source/input rồi paired bootstrap, guard empty/timeout. Scorer dùng snapshot113 file đã kiểm hash từ run01. Chưa quyết giữ/bỏ trước khi đủ provenance.
Nếu A2 lỗi: tải llm-adapter-startup.jsonl và log nhẹ, không tải weights; xác định nguyên nhân trước retry. Hai lần startup lỗi đã có bằng chứng; không lặp mù khi chạm quy tắc3 lỗi.
A0 xong: finalize_returned.py kiểm đủ634 ID, make_submission/validate PASS, rồi ghi trial chưa qua gate và timeout/0call so với5/149; cập nhật public-submissions.md và claim. Không đọc public prediction để tuning.
A3: B main đang resume trên acc7, chưa có model mới. Dev-B chỉ sau gain>=3; validation khi B hết train và A3 đã đo hết. Khi BEST đổi: đồng bộ hai BEST, yêu cầu public cho C, merge B/C, full unittest/Ruff và draft PR#7.
## Kaggle
Notebook/dataset private, một GPU job/account. A giữ acc2/acc3, tối đa3 account/phiên; mọi push phải claim atomic. Control notebook b9242b716b8a50fcd05c2270924e469c6c1169c8b592cc0f8ea1653dcf10e566 không đổi.
## Ngân sách
Dev-B2/6, validation0/2 giữ nguyên. Quota30h/tuần, reset07/11 07:00 VN. A2 cap10800s, trial cap25200s; không dùng budget làm giờ thực.
## Reservation của phiên submission
Pool acc1–acc7 v7.2; không đọc accounts.json, không giải phóng claim B/C. Acc6 unavailable theo smoke B.
| Tài khoản | Token | CLI | GPU | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4 |21,79h| Control COMPLETE; quota lúc claim retry03 |
| acc2 | OK | OK | T4 |22,60h| Trước retry03 đang RUNNING |
| acc3 | OK | OK | T4 |25,30h lịch sử| Trial A còn chạy; chưa chốt giờ thực |
| acc4 | OK | OK | T4×2 |18,58h| B main cũ terminal; quota lúc claim retry03 |
| acc5 | OK | OK | T4 |27,05h trước claim| Claim C convolution; không chạm |
| acc6 | OK | OK | ERROR |30h lịch sử| B đánh unavailable; cần kiểm quyền GPU/phone |
| acc7 | OK | OK | T4×2+Internet |29,84h trước run| B main-resume; không chạm |
## Đã bỏ qua vì bị cấm
Không model Mac/dọn disk/helper/browser, không resume public Mac117/634, không tuning public, không giả gate PASS, không portal/Drive hoặc lịch mới.
## Việc người dùng làm
Share notebook v71-a-llm-fast-a152-03 và dataset adapter run02 trên acc2 cho group Zalo AI Challenge 2026 quyền xem; tương tự control/trial. Acc6 cần kiểm quyền GPU/phone, chưa dùng tới khi smoke đạt.
