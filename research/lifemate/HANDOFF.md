# HANDOFF v7.3 Phiên A — 2026-11-04T14:13:31+07:00 — ACTIVE
## Đang làm
Người dùng cho tiếp tục; user_paused=false, đúng lịch A mỗi giờ ACTIVE với v7.3. Ưu tiên PIPELINE-01; không tạo job trùng hoặc chạy model Mac.
P3 v73-a-pipeline01-s5-01: đã claim acc5,26,87h cao nhất đủ điều kiện; private dataset A0 đọc được. Full notebook và smoke5 cùng source/checkpoint; mỗi bản preflight4 PASS. Đã push14:13:39, RUNNING14:13:41; status tiếp từ14:23:41, private đã xác minh.
P4 Docker: C đã nhận pipeline-01 in_progress14:04:03. Request pin đúng source/runtime/checkpoint; A không build hoặc sửa state C.
## BEST
C1+L3+E5+L5+ASR2 FP16 + LLM gốc giữ nguyên. Control A1 Kaggle22,730263/152,10 timeout,0 lỗi,11 zero-call; P95 30,267403giây. Chưa qua cổng timeout≤3.
Ngân sách dev-B2/6, validation0/2; chưa final_candidate. Điểm Mac chỉ lịch sử.
## Đã xong
A0 trial acc3 COMPLETE14:01:56; provenance/source/model/runtime đạt, đủ634 ID, make_submission/validate PASS,0 điền mẫu,59 timeout,58 zero-call. So pub-l5-01:5 và149. Submission ở outputs/kaggle/v7-a-pub-asr2-trial-01/validated-submission/submission.jsonl.
Người dùng đã nộp A0, ảnh xác nhận public22.59000, SLM,04/11 14:05:49 VN; +3.72000 so pub-l5-01. Ghi nhận, không tuning public; vẫn chưa qua cổng timeout.
A2 fast retry03 acc2 COMPLETE14:01:57; score18,051901,delta−4,678363,CI95[−11,312226;1,780154]; timeout10→2,empty đủ điểm3→10. Loại do giảm chất lượng; không tạo PIPELINE-02.
A2 provenance đủ152 ID, source/runtime/pip/hash/tensor/PEFT dispatcher đạt. Scorer dựng lại chính xác template control cộng2 file adapter trước sealing; hash khác vì bổ sung adapter và thứ tự serialization, không bỏ kiểm hash.
A0/A2 mỗi run đúng1 journal và1 aggregate summary v73-a0-public-trial-summary.json/v73-a2-fast-summary.json. Claim done; GPU thực theo quota4,67h/0,85h (làm tròn0,01h), không lấy budget làm giờ thực.
Notebook notebooks/pipeline-01/lifemate-pipeline-01.ipynb chạy public→ASR→agent→make_submission→validate→result/submission.jsonl. README9 bước, không sửa tay; bản smoke chỉ5 mẫu đầu, không chạy lại634.
Full555 unittest với PYTHONPATH=scripts:src và LIFEMATE_DATA_ROOT PASS; Ruff lint/format374 file PASS. Các lần chấm CPU đầu lỗi đường dẫn/Python hệ thống đã xử lý bằng venv-full, không model Mac.
## Kế tiếp
Theo dõi đúng smoke5 acc5 đã push, private đã xác minh; status cách≥10phút. COMPLETE thì tải output nhẹ, kiểm đủ5/provenance/make_submission/validate; không dùng smoke public để tuning.
Theo dõi Docker request in_progress; chỉ chốt PIPELINE-01 khi có artifact/SHA256/README và bằng chứng của C. pipeline-01.md đã ghi phần còn thiếu.
A3 chờ B main acc7: log14:08 đạt249/307 update. Đánh giá theo thứ tự model B giao; BEST chỉ đổi theo so cặp Kaggle và guard.
P6 sau P2–P4: đọc kết quả C, chỉ một thay đổi agent mặc định tắt có test, smoke20 rồi152; không lặp convolution của C. E5a CPU đã chuẩn bị, chưa chạy.
## Kaggle
Pool acc1–acc7; mỗi phiên tối đa3 account, claim mkdir/atomic trước mọi push; không đọc accounts.json. A giữ1 claim acc5; không giải phóng claim B/C.
## Ngân sách
Quota30h/tuần, reset07/11 07:00VN; cần estimate+3h dự phòng. Notebook smoke cap1800s; mọi model run trên Kaggle.
## Reservation của phiên submission
| Tài khoản | Token | CLI | GPU | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | T4×2 |21,79h| Rảnh, quota14:10 |
| acc2 | OK | OK | T4×2 |21,75h| A2 COMPLETE, loại; quota14:10 |
| acc3 | OK | OK | T4×2 |22,19h| A0 COMPLETE, submission PASS; quota14:10 |
| acc4 | OK | OK | T4×2 |18,58h| B main cũ terminal; quota14:10 |
| acc5 | OK | OK | T4×2 |26,87h| A claim notebook smoke5; quota trước push |
| acc6 | OK | OK | ERROR |30h lịch sử| unavailable, cần quyền GPU/phone |
| acc7 | OK | OK | T4×2+Internet |27,57h lúc14:03| B main-resume; không chạm |
## Đã bỏ qua vì bị cấm
Không model Mac/dọn disk/helper/browser, không resume public Mac117/634, không tuning public, không giả gate PASS, không portal/Drive hoặc lịch mới.
## Việc người dùng làm
Share notebook lifemate-pipeline-01 trên acc5 và nguồn dataset A0 cho group Zalo AI Challenge 2026 quyền xem, giữ private. Acc6 cần kiểm quyền GPU/phone trước dùng.
