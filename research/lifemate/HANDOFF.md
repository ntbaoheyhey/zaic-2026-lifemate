# HANDOFF v8.1 Phiên P — ACTIVE
## Đang làm
Việc1 đã xong; việc2 chờ R giao main FP16 đã kiểm chứng. Bộ nhớ tiếp tục: research/lifemate/P-NOW.md; chỉ thị mới: INBOX-P.md và codex-v8.1-P.md.
AGENTS đã gọn15dòng, bản đầy đủ giữ tại AGENTS-history.md; đúng lịch A mỗi giờ ACTIVE theo v8.1, lịch C đã gộp và không tạo lại.
## BEST
C1+L3+E5+L5+ASR2 FP16 + LLM gốc: Kaggle22,730263/152,10timeout,11zero-call,P95 30,267403giây; chưa qua cổng timeout≤3.
Dev-B2/6,validation0/2; chưa final_candidate, không dùng số Mac hoặc smoke để chọn BEST.
## Đã xong
Việc1 FLA+soft27,5 đủ152:20,737782,delta−1,992481,CI95[−4,781172;+0,532581],0timeout,13zero-call,P95 27,454426giây,0lỗi. Loại vì điểm giảm; claim done,journal đúng1row,BEST không đổi.
Soft24 và FLA riêng đã loại theo bảng research/lifemate/v8-p-latency-results.md; vLLM bị loại vì khởi động>90giây; LLM fast FT đã loại.
PIPELINE-01 public634 make_submission/validate PASS; người dùng đã nộp22,59,59timeout,58zero-call. Không chạy lại hoặc tuning public.
Docker outputs/release/pipeline-01/pipeline-01-chua-qua-cong-timeout.tar có SHA256/README,CPU2 và Kaggle smoke5 PASS; gate vẫn FAIL.
Code và docs/COLLABORATION.md đã push cho teammate cùng phát triển; không chuyển giao phiên.
Main: công cụ nhận export/private kernel/hash/tensor và stage trong Kaggle đã có;624unittest có data BTC,Ruff429file và preflight4 tổng hợp PASS, chưa chạy model main thật.
## Kế tiếp
R giao main checkpoint-000200/needs/hash/tensor; kiểm run.json khớp download-manifest.conversion. Chuẩn bị smoke20,full152 cùng ASR2 bằng scripts/prepare_merged_llm_audio.py.
Sau đánh giá, tạo main public634 theo user-main-ft-submission-01,smoke5/make_submission/validate; không tự nâng BEST. Tối đa2submission/ngày.
Đọc candidates.json theo thứ tự; mỗi ứng viên≤2run. BEST đổi mới tạo pipeline mới; Docker khi tăng≥2 hoặc final_candidate,dev-B khi tăng≥3 cùng nền.
## Kaggle
P không còn job running; FLA+soft27,5 acc2 COMPLETE18:08:25,đã chốt18:09:18. Không poll lại job terminal.
Shared state R18:12: main-merge-s1 acc8 và main-common-s2 acc5 COMPLETE,chưa handoff ready; fastpair-h150 acc6 RUNNING. P không poll/sửa job hoặc claim R.
## Ngân sách
FLA+soft27,5 dùng1,04h theo quota trước/sau,acc2 còn20,70h; soft24 dùng0,99h,acc3 còn20,77h; FLA152 dùng1,12h,acc5 còn25,48h tại lúc chốt; probe vLLM02 dùng0,12h.
Trước push kiểm quota và quyền private thật,claim mkdir/atomic,mỗi account1job,P≤3account,status cách≥10phút. Reset07/11 07:00VN theo v7.2.
## Reservation của phiên submission
PIPELINE-01 done; main public chờ export và đánh giá. Không có claim P đang chạy hoặc giữ chỗ mới.
## Đã bỏ qua vì bị cấm
Không model Mac/dọn disk/helper/browser,không tuning public/giả gate PASS/portal/Drive hoặc lịch mới; không sửa job R.
## Việc người dùng làm
Share notebook/dataset private cho group Zalo AI Challenge 2026 quyền xem; tự upload Docker hoặc nộp bản phù hợp. Không cần thao tác để P tiếp tục chờ R.
