# P-NOW — v11 ACTIVE
## Việc đang làm
P1 DONE: mainE5BEST; merge5c8081b đãpush;705tests+RuffPASS; P2gold đangchạy.
user_paused=false theo lệnh v11; nhận inbox research2b. Lệnh dừng D/L cũ đã được v11 thay.
Lịch A mỗi giờ ACTIVE đã chuyển chat v11; lịch D PAUSED; không tạo lịch mới.
Đĩa 474GiB NORMAL; không có claim Kaggle mở; D đã nhả khóa Mac.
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
Chấm BM25main gold152 khi xong, nhả khóa cho R1; trong lúc chờ hoàn thiện Docker/notebook02.
## Hàng đợi
P1 merge/push DONE; PR7draft cập nhật. CodeP2 5581e76 push; label-free quota-config tests PASS. R1 xin Mac sau run này, đã ACK handoff.
P2: BM25thuần đanggold; quota-calibration-01 train-heldout150 khôngđủsupport≥5/precision≥.9→khôngngoạilệempty;1E5đangtest.
P3 Kaggle control+≤3arm chỉ khi Mac delta>0/CIlo>−0,5/falseempty≤+2; CPU2+preflight4+claim.
P4 candidates.json; P5 notebook02+634revalidatePASS cùngSHA; Docker02buildDONE,đangstructural; P6 13–15/11.
Research1xong:24/32BM25falseempty có≤1demorỗng;quotakhônggiảithíchđa số. P11-004/008; giữP2locked.
## Giới hạn
Dev-B2/6;validation0/2;không trainfull; không sửa R; không upload nhãn; watchdog30; tensor headers5,321,691,648PASS; 62files+fullweightSHAkhớpV2;Docker02build+structuralPASS; tar đangxuất.
Research2 nguồnMin2022 đãkiểm; P11-011: auditCPU trainheldout demo/tool coverage, khôngđổi P2locked.
