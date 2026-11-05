# P-NOW — v11 ACTIVE
## Việc đang làm
P1 DONE: main E5 là BEST; merge 5c8081b, pipeline commit 60d1e5c đã push; PR7 draft.
user_paused=false; inbox research2b đã nhận; v11 thay lệnh dừng D/L cũ.
Đúng 1 lịch A hourly ACTIVE trong chat v11; lịch D PAUSED; không tạo lịch mới.
Đĩa 457 GiB NORMAL; không có claim Kaggle mở; không sửa R.
## Bằng chứng
V2 outputs/v10-d/v2-score.json: mainE5 27,404971 vs22,730263; delta4,674708; CI95[-0,274671;10,176261].
Empty đúng3→6/11; timeout10→3; retention PASS. FS0 không đạt gain, không tạo634FS0.
Control Mac cùng ngày: outputs/v10-d/main-{gold,audio}152-01.jsonl; model models/v10-d-main-4bit.
Main gold31,469298/falseempty7; audio23,863304/falseempty8. Chỉ Kaggle được đổi BEST.
P2 khóa theo research/lifemate/v11-p2-plan.json; bank530, quota trainheldout150 không có ngưỡng hỗ trợ→tắt exception.
## Job đang chạy
BM25 main gold152: PID18318; outputs/v11-p/v11-p-main-bm25-gold152-01.log; khóaP hạn08:48:29+07.
P3 CPU2 frozen Docker PASS: 2 input/8dispatch/4arms; không model/ToolEnv.
## Bước kế tiếp
Khi BM25 gold xong: chấm so controlD (19core/model/selection khớp), ghi journal, nhả khóa cho R1.
## Hàng đợi
P2 quota rồi anchor gold152 sau R; goldΔ≥1 mới audio. Main BM25 chưa được quyết định giữ.
P3 runner/preparer + portable policy sẵn sàng; 711 fulltests+Ruff+CPU2 PASS, chưa push Kaggle.
P3 chỉ gửi control+≤3arm khi audioΔ>0/CIlo>−0,5/falseempty≤+2; CPU2+preflight4+quota/claim, max2run/arm.
P4 theo candidates.json; P_v11 đã ACK R dùng Mac ngay sau run hiện tại.
P5 DONE: notebook02+collector634 PASS cùng SHA của S; Dockerbuild/structural/tarSHA PASS; docs/handover/RESOURCES.md.
Tar duy nhất outputs/release/pipeline-02/pipeline-02-main-e5.tar; thiếu DriveDesktop mount nên giữlocal; A30/GPUcontainer chưađo.
Research1/2 DONE P11-008/012:24/32falseempty có≤1demorỗng; heldout demo/tool recall E5 38%,BM25/quota/anchor72%; khôngđổi P2.
## Giới hạn
Dev-B2/6; validation0/2; P6 ngày13–15/11; không trainfull; watchdog30; tensor5.321.691.648PASS; khôngupload nhãn/publictuning.
