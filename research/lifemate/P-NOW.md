# P-NOW — v11 ACTIVE
## Việc đang làm
P1 DONE: mainE5BEST; merge5c8081b đãpush;701tests+RuffPASS; P2gold đangchạy.
user_paused=false theo lệnh v11; nhận inbox research2b. Lệnh dừng D/L cũ đã được v11 thay.
Lịch A mỗi giờ ACTIVE đã chuyển chat v11; lịch D PAUSED; không tạo lịch mới.
Đĩa 499GiB NORMAL; không có claim Kaggle mở; D đã nhả khóa Mac.
## Bằng chứng đã có
V2: outputs/v10-d/v2-score.json; mainE5 27,404971 vs22,730263; delta4,674708 CI95[-0,274671;10,176261]; timeout3vs10.
Empty audit PASS3→6/11; V2 retention PASS, đã promote. FS0 không đạt gain; không tạo634FS0.
D hoàn tất; outputs/handoff/research-v10.json. Main gold31,469298; falseempty7.
Control main MLX: models/v10-d-main-4bit; outputs/v10-d/main-gold152-01.jsonl; audio xem handoffD.
BM25 trên base audio+7,653509 nhưng falseempty17→32; cần P2 trên main.
S đã tạo mainE5 public634; request done-by-S; public26,44 chỉ là đối chiếu, không chọn theo public.
## Job đang chạy
v11-p-main-bm25-gold152-01 RUNNING PID18318,khóaP đến2026-11-05T08:48:29+07:00;152gold main;controlD cùng ngày.
## Bước kế tiếp
Theo dõi BM25maingold152; chuẩn bị quota-call và1E5 trên train-heldout; chấm khi job xong.
## Hàng đợi
P1 merge/push DONE; PR7draft cập nhật. CodeP2 fd0d7fa push; label-free quota-config đangtest bổsung.
P2: BM25thuần đanggold; quota-calibration-01 train-heldout150 khôngđủsupport≥5/precision≥.9→khôngngoạilệempty;1E5đangtest.
P3 Kaggle control+≤3arm chỉ khi Mac delta>0/CIlo>−0,5/falseempty≤+2; CPU2+preflight4+claim.
P4 candidates.json; P5 đang dựng pipeline-02 từ đúngV2 hashes; S634 config/runtime/mainmatched,khôngrerun; P6 13–15/11.
Research≤45phút: BM25 falseempty+15; phân bố demo call/empty gây bias? nguồnZhao2021/Rubin2022; train-heldout.
## Giới hạn
Dev-B2/6;validation0/2;không trainfull; không sửa R; không upload nhãn; watchdog30; tensor headers5,321,691,648PASS; chờSHAđúngV2góiDocker.
