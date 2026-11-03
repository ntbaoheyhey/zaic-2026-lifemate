# HANDOFF — 2026-11-03T07:51:41+07:00, commit 94172c9
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
E5 full 152 đã xong và được giữ theo v4 delta ≥2; chuẩn bị E6 với cùng L3+E5, chỉ đổi model.
E5 PID 92486/92487 đã kết thúc, exit 0 lúc 07:44:00 VN; đã kiểm không còn model job.
E9 score 26,725146 so với C1+L3 29,515977; delta −2,790831, CI [−6,068961; 0,107939].
Log outputs/logs/e5-v4-dev-a-gold-01-worker.log; output outputs/e5-v4-dev-a-gold-01.jsonl và .run.json.
E9 timeout 13 so với 6, vượt guard +3; empty mất một mẫu full-score. V4 controller round 3, discard liên tiếp 0.
E5 score 31,811821, delta +2,295844, CI [−3,992899; 8,222144], timeout 6→5; không gọi là tăng có ý nghĩa thống kê.
Làm trực tiếp trong chat này, không helper/subagent, không điều phối phiên cũ. Không có hạn ngày.
Nhánh codex/lifemate-autopilot; draft PR #7 vào main. Dữ liệu qua LIFEMATE_DATA_ROOT.
## Cấu hình tốt nhất (controller, flags, model, adapter; điểm dev-A gold/audio)
Best C1+L3+E5: native, L3, --fewshot-bank outputs/e5-fewshot-bank-v4-02 --fewshot-token-budget 2048; chưa adapter.
Best gold 31,811821, timeout 5, P95 29,3629 s; audio/dev-B/CUDA của E5 chưa đo. C1+L3 cũ audio 14,427831.
CLI mặc định native, flag tùy chọn tắt; baseline còn chọn được bằng --controller baseline.
C1 control không L3: gold 29,088346; audio 14,098884; dev-B 31,5. Không gán số này cho C1+L3.
G1 v3 trượt latency vẫn được giữ trong lịch sử; G1 v4 đã chốt C1 từ số cũ, không dùng thêm dev-B.
## Task đã xong (mỗi task một dòng, kèm kết quả chính)
T0 xong: v4_assess và CLI native; legacy/v3 giữ nguyên trong research/lifemate/v4-regate.json.
T009 ASR train được người dùng chấp nhận: 1080 nguồn, 3516 audio; không chạy lại.
T1/G3 PASS: research/lifemate/p4-g3.json; 3389 train, 162 loss-heldout, cap 8072, completion-only.
T2/E7 xong: audio tăng 6,379585 điểm so baseline nhưng G2 FAIL do timeout 8 so với 4, vượt guard +3.
E8 mất 19/46 slot gold-present; 331 gold-absent. E11 skip vì nhóm số/tiền/ngày không lớn nhất.
T3 xong: top 5 lỗi gold/audio ở research/lifemate/e7-c1-audio-summary-v4-01.json; điểm mẫu dùng thang 0..1.
T4/L3 KEEP: delta +0,427632, CI [0; 1,118421], timeout 9→6; research/lifemate/l3-v4-summary.json.
T4/L4 DISCARD: delta +0,263158, CI [0; 0,789474], timeout 9→9, P95 30,0843 s so với 30,0214 s.
L4 đủ 152 mẫu, exit 0 lúc 03:39:30 VN; research/lifemate/l4-v4-summary.json, đúng một dòng journal.
Không thử kết hợp L3+L4 vì L4 không được giữ. L3 vẫn được dùng trong best mới; E9/E10/L4 tắt.
T5 runner có pin BF16, tensor audit, checkpoint resume; base 4.659.865.088, adapter dự kiến 16.232.448 tham số.
T6-K đã chuẩn bị hai job riêng cho acc2/acc3, chỉ khác LR 1e-4 và 5e-5; chưa có số train CUDA.
BF16 lỗi Metal resource limit (499000), 0 optimizer step, không checkpoint; summary và một dòng journal đã lưu.
Kiểm gần nhất: 299 unittest, 5 Torch CPU loss/gradient checks, Ruff lint và format xanh.
## Task kế tiếp và hàng đợi job
4-bit cũng lỗi Metal resource limit (499000), 0 optimizer step và không checkpoint; đã ghi summary/journal.
T5 bị chặn bởi tài nguyên Metal ở cả BF16/4-bit. T6 chuyển sang CUDA acc2/acc3; T7 chờ adapter thật.
E9 đã ghi research/lifemate/e9-v4-summary.json và đúng một dòng journal; giữ C1+L3.
E10 đã ghi research/lifemate/e10-v4-summary.json và một journal row; E6 local đã tích hợp JSON protocol; parser XML khớp 472 lượt cũ, không chạy model khi audit.
E5 bank đã có: outputs/e5-fewshot-bank-v4-02, 530 train-only trajectories, 54 loss-heldout loại hết, chưa model evaluation.
E5/E6 đã tích hợp sau khi job audio kết thúc; không áp lại integration.patch. Full 289 tests + 5 Torch CPU, Ruff xanh.
Bank-01 bỏ do đếm nhầm mapping tokenizer; chưa dùng model. Bank-02 đúng token; token-only 152 dev-A đều chọn 3 ví dụ, max +2047 token.
T8 tiếp E5/E6 theo taxonomy; dừng nhánh sau 5 discard liên tiếp, không áp plateau v3.
T9 bản mới có 152 dev-A, 10 parity references, 229 file pins; initial-state kiểm qua ToolEnv, cần số CUDA thật.
T11 đã chuẩn bị job audio→prediction offline cho acc5: 152 dev-A, 534 audio, 764 hashes; chưa chạy GPU nên chưa hoàn tất.
ASR gốc đã tải và chuyển đổi giữ byte: 938.008.576 phần tử, 612 tên/shape khớp model meta; unique native 782.426.112.
ASR đã đối chiếu 78 câu tokenizer và 4 audio tổng hợp với Qwen gốc; token IDs/mask khớp, FFT lệch tối đa 1,94e-5.
Đã sửa prompt ASR theo Qwen gốc và metadata/RoPE; research/lifemate/asr-portability-audit-v4-01.json. CUDA/parity thực chưa đo.
Header/hash checkpoint thật đã kiểm: LLM 4.659.865.088 + ASR conservative 938.008.576 = 5.597.873.664, dưới 6B.
T12 báo cáo tiến độ v4 đã cập nhật đủ 89 dòng journal; docs/submission-checklist.md đã có, cổng cuối vẫn chờ CUDA/validation.
C1+L3 audio: delta +6,708533 so baseline, CI [2,629037; 11,245265], timeout 8 so với 4; G2 fail.
Audio/gold 48,88%; research/lifemate/l3-audio-v4-summary.json, một journal row, không thêm held-out.
## Ngân sách (dev-B x/6, validation y/2)
Dev-B 2/6; validation 0/2, khóa tới T10 sau CUDA. Giữ nguyên historical charges và provenance.
Mỗi model run đúng một dòng journal và tối đa một summary; held-out reserve và journal trước chạy.
EntryPoint flat/nested và package offline C1+L3 đã chuẩn bị ở outputs/deployment-c1l3-v4-01; Docker build local đang chạy, chưa CUDA.
E5 mới cần portable bank/renderer và package mới; các gói C1+L3 bên dưới chỉ còn là đối chứng, không gán điểm cho E5.
## Job Kaggle (job, tài khoản, trạng thái)
Chưa có CLI hoặc credential ở lần kiểm hiện tại; chưa upload/chạy GPU. Thư mục results chưa có file mới.
Acc1: kaggle/jobs/t9-latency-c1l3/README.md, dataset mới ở outputs/kaggle/t9-latency-c1l3/dataset-02.
Acc2: kaggle/jobs/t6k-lora-c1l3-main/README.md; dataset-02 có 3389+162 ví dụ train gốc, 8 hash đã kiểm.
Acc3: kaggle/jobs/t6k-lora-c1l3-lr5e5/README.md; dataset-02 đã kiểm, chỉ đổi LR; GPU/dtype phải khớp acc2.
Hai runner có completion-only loss, checkpoint optimizer/RNG và resume; unit test không chứng minh GPU chạy được.
Acc5: kaggle/jobs/audio-c1l3-v4-01/README.md, dùng dataset-04 với ASR đã sửa và Transformers 5.13.0; 764 file pins và 152 initial-state hashes qua ToolEnv; chưa chạy CUDA.
Acc4 chờ adapter; acc6 dự phòng. Credential luôn nằm ngoài repo.
Portal Rule/Submission Guidance đã đọc: A30, offline, output result/submission.jsonl; Docker/entrypoint chưa xác minh.
Verifier CUDA không đọc environment bytes; initial hash kiểm bằng chính ToolEnv của mẫu.
## Đã bỏ qua vì bị cấm (mục 1.2)
Không merge/force-push, chi tiền, thêm model/data ngoài allowlist, nộp portal hoặc hai model job trên Mac.
Heartbeat mỗi giờ được user 03/11 cho phép trong chat này; lịch 30 phút cũ vẫn PAUSED. Không thêm lịch khác.
Tôn trọng pause/stop mới nhất; hiện user_paused=false. Không tự khôi phục sau một yêu cầu dừng mới.
## Việc người dùng làm sau
Acc1/acc2/acc3/acc5 có thể upload bundle và notebook private theo README; kết quả về outputs/kaggle/<job-id>/results/.
Chỉ train đã lọc và dev-A được đưa lên Kaggle; không dev-B/validation hoặc raw label/final_state.
