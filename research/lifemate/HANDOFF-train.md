# HANDOFF v8 Phiên R — 2026-11-04T18:39:59+07:00 — PAUSED
## Đang làm
- Người dùng yêu cầu “save handoff and pause”; user_paused=true, lịch R/B cũ lifemate-v7-b-ti-p-t-c-m-i-gi PAUSED, đã kiểm thực tế. Không poll/push/train/gộp/nghiên cứu đến khi được cho tiếp tục.
- R giữ worktree train, nhánh codex/lifemate-train; P sở hữu đánh giá dev-A/BEST/submission. Không đổi vai trò, không helper/browser/model Mac/dọn disk.
## BEST và yêu cầu người dùng
- BEST do P quản lý: C1+L3+E5+L5+ASR2 + LLM gốc; control Kaggle22,730263, public22,59, cổng timeout FAIL. R không đổi BEST.
- Request user-main-ft-submission-01 trong candidates.json: dùng main FT + ASR2 để sinh634 trên Kaggle. Export đã kiểm, status waiting-R1-diagnostic; chưa có candidate ready, không tự đổi BEST.
## Đã xong
- Main v7-b-main-resume-01 COMPLETE307/307, selected checkpoint-000200 theo native train-heldout loss0,06768958; hash4file/tensor/CRC PASS.
- Smoke gộp v8-r-main-merge-s1-01 acc8 và common2 v8-r-main-common-s2-01 acc5 COMPLETE/PASS; T4×2/FP16/PEFT0.18.1, không chứng minh chất lượng.
- Full v8-r-main-merge-fp16-02 acc8 COMPLETE và verified18:35:124 lớp merge/hash PASS, LLM4.539.265.536; tổng với ASR khai báo5.477.274.112. Không tải weights9GB về Mac. Claim done, dùng0,09h/còn29,46h.
- Export run hash2d4ceff9d6d555078f9955648a2aa961317ea90aa15f5d5f3f47ba64c401ee1c. Metadata ở outputs/kaggle/v8-r-main-merge-fp16-02/results/merged-llm-fp16; private source/version1 trong candidates.json.
- Sửa đồng nhất run.json và download-manifest conversion; 526unittest với data BTC, Ruff377file PASS. P export_binding chấp nhận metadata thật; không model run/sửa file P. Finding tích hợp P resolved.
- Common48 v8-r-main-common48-01 acc5 COMPLETE/verified18:37:main loss0,06979343 vs fast0,08844079; cùng48mẫu/1262token/hash/GPU/dtype/runtime. Claim done, dùng0,16h/còn25,24h; không suy ra điểm audio.
- GitHub Git Operations phục hồi18:31, push PASS. Code0915b3f, trạng thái6c69020, kết quả9eaec85 đều đã push origin/codex/lifemate-train; blocker cũ resolved.
- R2 paired350: recall tên64,09→74,03%; CER11,9247→12,0612%, không đạt cổng CER. Chưa giao ready, cờ mặc định tắt; không chọn luật theo heldout.
- R3/R4 đã chuẩn bị rules/postproc/replay mặc định tắt, học từ931train ngoàiheldout150; chờ prediction R1. R5 hoàn tất research-v8.md; R6 chờ kết luận R1.
## Kaggle còn chạy
- v8-r-fastpair-h150-01 acc6, private version1, push16:58:03, RUNNING tại lần kiểm18:30:54; budget14400s. Không kiểm lại khi pause. Claim running giữ nguyên; không hủy/push trùng.
- So fast C1+L3+E5+L5 với fewshot0 trên150train-heldout-agent cố định, không trùng train/few-shot. Smoke s2-03 PASS trước full; kết quả chưa có, chưa kết luận nguyên nhân empty.
## Kế tiếp sau khi được tiếp tục
- Đọc AGENTS/HANDOFF/state/models/candidates; kiểm PID/command/starttime thật. Khôi phục đúng lịch R hiện có, không lịch mới. Đối chiếu job R trước mọi push.
- Poll fastpair qua scripts/check_training_jobs.py; nếu terminal, thu output nhẹ bằng outputs/kaggle/collect-v8-research.local.py và chấm scripts/score_research_agent_pair.py; không poll cách dưới15phút.
- R1: train vốn cóE5; fewshot0 là ablation. ASR nguồn no-call fast60,71%/main58,68% vs train7,84%; chưa chứng minh nguyên nhân audio. Không nhân ASR-mix4 nguyên trạng.
- Ghi kết luận R1≤10dòng/needs; hoàn tất draft outputs/kaggle/v8-r-main-candidate-draft.local.json, register main provenance vào models.json và candidate atomic vào candidates.json khi đủ điều kiện; giữ metadata P.
- Sau R1 giao P yêu cầu public634 đúng main đã kiểm; P đánh giá/smoke/pipeline. Main common48 là loss, không thay cổng audio. Chưa tạo submission trong R.
- Replay R3/R4 từng yếu tố bằng scripts/score_research_postprocess.py trên prediction150, chấm F1/state/empty/timeout; R6 tùy kết luận, không train full nếu chưa đúng lệnh.
## Ngân sách và reservation
- Pool acc1–acc8; acc6 đã GPU recheck PASS, dùng được. R tối đa4 account; khóa mkdir/atomic trước mọi claim/push, chọn quota cao nhất đủ estimate+3h, không đụng claim P.
- Lúc pause R chỉ giữ claim running acc6; acc5/acc8 đã done. Quota đã đo acc5=25,24h, acc8=29,46h; quota acc6 tiếp tục bị job đang chạy trừ, không đo lại khi pause.
## Đã bỏ qua vì bị cấm
- Không model Mac, dev-A để chọn, tải/gửi lại9GB, ghi BEST/submission, merge main, force-push, sửa worktree/lịch P hoặc mở job trong lúc pause.
## Việc người dùng làm
- Share notebook/dataset main-merge-fp16-02 acc8, main-common48-01 acc5 và fastpair-h150-01 acc6 cho group Zalo AI Challenge 2026 quyền xem, giữ private; link chỉ lưu trong state local.
- Nhắn tiếp tục khi muốn R thu kết quả/chấm và giao main cho P. Kaggle vẫn tự chạy khi chat/lịch R pause.

- 2026-11-04T19:33:06+07:00: người dùng cho tiếp tục v9; đã nhận INBOX v9/v8.2, R-NOW là bộ nhớ hiện hành; chỉ thị pause cũ hết hiệu lực.
