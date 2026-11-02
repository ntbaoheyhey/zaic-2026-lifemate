# HANDOFF — 2026-11-03T04:34:00+07:00, commit 2972f24
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
T8 đang chạy E9 full 152 dev-A gold so với C1+L3; nguồn chỉ thị research/lifemate/codex-mega-prompt-v4.md.
Supervisor PID 55550, worker PID 55553; bắt đầu 2026-11-03T04:32:35+07:00. Đã kiểm PID, command và start time.
Worker: lifemate.cli infer, native, --block-repeated-calls --ask-policy-fix; các flag khác tắt.
Log outputs/logs/e9-v4-dev-a-gold-01-worker.log; output outputs/e9-v4-dev-a-gold-01.jsonl và .run.json.
E9 smoke đủ 10 mẫu, không timeout/lỗi, actual call giữ nguyên; full dự kiến 35–45 phút.
Giữ nguyên source, config, model và dữ liệu trong provenance; làm việc CPU độc lập khi smoke chạy.
Làm trực tiếp trong chat này, không helper/subagent, không điều phối phiên cũ. Không có hạn ngày.
Nhánh codex/lifemate-autopilot; draft PR #7 vào main. Dữ liệu qua LIFEMATE_DATA_ROOT.
## Cấu hình tốt nhất (controller, flags, model, adapter; điểm dev-A gold/audio)
C1+L3: native, --block-repeated-calls, models/qwen3.5-4b-4bit; chưa có adapter.
Dev-A gold 29,515977, timeout 6, P95 29,9205 s. Audio, dev-B và CUDA của C1+L3 chưa đo.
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
Không thử kết hợp L3+L4 vì L4 không được giữ. Best vẫn là C1+L3.
T5 runner có pin BF16, tensor audit, checkpoint resume; base 4.659.865.088, adapter dự kiến 16.232.448 tham số.
T6-K đã chuẩn bị hai job riêng cho acc2/acc3, chỉ khác LR 1e-4 và 5e-5; chưa có số train CUDA.
BF16 lỗi Metal resource limit (499000), 0 optimizer step, không checkpoint; summary và một dòng journal đã lưu.
Kiểm gần nhất: 272 unittest, 3 Torch CPU loss/gradient checks, Ruff lint và format xanh.
## Task kế tiếp và hàng đợi job
4-bit cũng lỗi Metal resource limit (499000), 0 optimizer step và không checkpoint; đã ghi summary/journal.
T5 bị chặn bởi tài nguyên Metal ở cả BF16/4-bit. T6 chuyển sang CUDA acc2/acc3; T7 chờ adapter thật.
T8 lấp slot trống: E9 rồi E10/E5/E6 theo taxonomy; dừng nhánh sau 5 discard liên tiếp, không áp plateau v3.
T9 đã build C1+L3 mới: 152 dev-A, 10 parity references, 229 hashes và không đổi source; cần số CUDA thật.
T11 đã chuẩn bị job audio→prediction offline cho acc5: 152 dev-A, 534 audio, 764 hashes; chưa chạy GPU nên chưa hoàn tất.
ASR gốc đã tải và chuyển đổi giữ byte: 938.008.576 phần tử, 612 tên/shape khớp model meta; unique native 782.426.112.
Processor synthetic 1 giây audio chạy CPU được; còn warning regex/rope/kwargs, cần parity trước khi chốt. Không load model ASR/CUDA.
Header/hash checkpoint thật đã kiểm: LLM 4.659.865.088 + ASR conservative 938.008.576 = 5.597.873.664, dưới 6B.
## Ngân sách (dev-B x/6, validation y/2)
Dev-B 2/6; validation 0/2, khóa tới T10 sau CUDA. Giữ nguyên historical charges và provenance.
Mỗi model run đúng một dòng journal và tối đa một summary; held-out reserve và journal trước chạy.
## Job Kaggle (job, tài khoản, trạng thái)
Chưa có CLI hoặc credential ở lần kiểm hiện tại; chưa upload/chạy GPU. Thư mục results chưa có file mới.
Acc1: kaggle/jobs/t9-latency-c1l3/README.md, dataset mới ở outputs/kaggle/t9-latency-c1l3/dataset.
Acc2: kaggle/jobs/t6k-lora-c1l3-main/README.md; dataset-02 có 3389+162 ví dụ train gốc, 8 hash đã kiểm.
Acc3: kaggle/jobs/t6k-lora-c1l3-lr5e5/README.md; dataset-02 đã kiểm, chỉ đổi LR; GPU/dtype phải khớp acc2.
Hai runner có completion-only loss, checkpoint optimizer/RNG và resume; unit test không chứng minh GPU chạy được.
Acc5: kaggle/jobs/audio-c1l3-v4-01/README.md; dataset-02 đã bỏ gold transcript, watchdog 30 giây gồm ASR và LLM.
Acc4 chờ adapter; acc6 dự phòng. Credential luôn nằm ngoài repo.
## Đã bỏ qua vì bị cấm (mục 1.2)
Không merge/force-push, chi tiền, thêm model/data ngoài allowlist, nộp portal hoặc hai model job trên Mac.
Heartbeat mỗi giờ được user 03/11 cho phép trong chat này; lịch 30 phút cũ vẫn PAUSED. Không thêm lịch khác.
Tôn trọng pause/stop mới nhất; hiện user_paused=false. Không tự khôi phục sau một yêu cầu dừng mới.
## Việc người dùng làm sau
Acc1/acc2/acc3/acc5 có thể upload bundle và notebook private theo README; kết quả về outputs/kaggle/<job-id>/results/.
Chỉ train đã lọc và dev-A được đưa lên Kaggle; không dev-B/validation hoặc raw label/final_state.
