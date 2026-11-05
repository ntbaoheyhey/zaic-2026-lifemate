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
P BM25audio152-01 RUNNING từ08:04:45,deadline09:59:45VN;pid43159/43160;supervisor outputs/v11-p/v11-p-main-bm25-audio152-01-supervisor.
P3 CPU2-03 frozenDocker PASS:2input×4arms/8actualcalls/8ToolEnv;stubLLM/ASR,khôngquality/latency.
## Bước kế tiếp
Theo dõi BM25audio worker.log; xong chạy outputs/v11-p/score-mac-retrieval.local.py <prediction> audio; trả lượtMac choR.
## Hàng đợi
P2 BM25audio→quota/anchor gold; supervisor plans sẵn; goldΔ≥1 mới audio; khôngđổi ngưỡng.
P3 sẵn:724tests/Ruff,CPU2PASS; p3-best-fp16-01.json;8acc đọcnguồnOK,acc8quota27,14h/4metadataSHA PASS.
P3 chỉ gửi control+≤3arm khi audioΔ>0/CIlo>−0,5/falseempty≤+2; CPU2+preflight4+quota/claim, max2run/arm.
P4 R1gold +0,292<1→dừng audio; repair opt-in đã có, chờ lượt sauP2; trảMac choR sauBM25audio.
P5 DONE: notebook02+collector634 PASS cùng SHA của S; Dockerbuild/structural/tarSHA PASS; docs/handover/RESOURCES.md.
Tar duy nhất outputs/release/pipeline-02/pipeline-02-main-e5.tar; thiếu DriveDesktop mount nên giữlocal; A30/GPUcontainer chưađo.
Research9 CPU REJECT: request-only gold302=302/421,audio286>272/416 nhưng empty96>94;khôngtune/model;P2 giữ nguyên.
## Giới hạn
Dev-B2/6; validation0/2; P6 ngày13–15/11; không trainfull; watchdog30; tensor5.321.691.648PASS; khôngupload nhãn/publictuning.
