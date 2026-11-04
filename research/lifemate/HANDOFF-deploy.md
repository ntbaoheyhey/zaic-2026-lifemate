# HANDOFF v7.3 Phiên C — 2026-11-04T14:37:55+07:00 — ACTIVE
## Đang làm
Người dùng đã cho tiếp tục; C user_paused=false, đúng lịch C ACTIVE. Ưu tiên PIPELINE-01.
PIPELINE-01 done; image linux/amd64, CPU structural2 và Kaggle smoke5 PASS, không model Mac.
Tar 13.506.831.360 byte đã xuất, manifest Docker/OCI đúng image và SHA256 9c7c7599…34cfa19.
Smoke5 v73-c-pipeline01-s5-01 COMPLETE; 5 mẫu,0 timeout,0 lỗi,57 version pip khớp; claim acc3 done.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên. Control A152:22,730263điểm,10timeout,0lỗi; gate FAIL.
PIPELINE-01 được ngoại lệ build trước gate/final_candidate; README/tên release ghi “chưa qua cổng timeout”.
57 file/source/checkpoint hash-match gói A 260c70bd…; giữ watchdog30 và runtime v7-c-py313-02.
Source gốc tự chọn FP16 trên T4 và BF16 trên A30; A30 chưa kiểm, không tuyên bố tương đương.
## Đã xong
Full581 unittest có DATA_ROOT, Ruff lint/format389file và preflight4 PASS; code đã push nhánh deploy.
CPU2 kiểm2 input/2 audio, không nạp model/prediction. Release ở outputs/release/pipeline-01.
Đã đối chiếu schema,entrypoint/package hash,Python3.13.16/T4 FP16; hash lại tar và cập nhật SHA256SUMS.
Request done; README9bước, verification.json/kaggle-smoke5.json có bằng chứng. Giữ nguyên manifest lúc build.
Flaconv-s20-02 ERROR trước mẫu đầu: cache Qwen là view, FLA đổi thành contiguous; đã ghi đúng1journal.
Đã sửa copy cache cập nhật về view gốc; synthetic CUDA kế tiếp kiểm cả hai bố cục; chưa có số chất lượng.
## Kế tiếp
PIPELINE-01 đã sẵn sàng để người dùng tự upload Drive; giữ gate FAIL, không lấy smoke5 thay gate152.
Flaconv-s20-03 là lần3: nếu lỗi thì dừng nhánh, giữ artifact; không gửi full152 khi smoke chưa đạt.
## Kaggle
Flaconv-s20-03 acc1 RUNNING lúc14:36:13; next_status_after=2026-11-04T14:46:13+07:00.
Pool acc1–acc7; C giữ tối đa3, mkdir lock+claims atomic trước mọi push; chọn quota cao nhất đủ ước tính+3giờ.
Không đọc accounts.json; không sửa claim running của A/B. Acc6 unavailable; acc7 B main-resume.
## Ngân sách
Quota lúc claim: pipeline acc3 22,19giờ/ước tính0,5; latency acc1 21,79giờ/ước tính1. Reset07/11 07:00VN.
Smoke5 notebook chạy587,59giây (~0,1632giờ); đây là thời gian log, chưa đối chiếu quota tính phí.
## Reservation của phiên submission
Public634 trial do A quản lý; C không tạo public hoặc đọc prediction public để tuning.
## Đã bỏ qua vì bị cấm
Không model Mac, dọn disk, helper/browser, sửa BEST/state A/B, portal/Drive; không nâng watchdog.
## Việc người dùng làm
Acc3: Share notebook/dataset v73-c-pipeline01-s5-01 cho group Zalo AI Challenge 2026 quyền xem; giữ private.
Acc1: Share notebook/dataset v7-c-asr2-flaconv-s20-03 cho cùng group quyền xem; giữ private.
Link chứa danh tính chỉ ở metadata local. Người dùng tự upload Docker lên Drive sau khi nhận bàn giao.
