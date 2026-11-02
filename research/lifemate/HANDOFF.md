# HANDOFF — 2026-11-03T03:02:44+07:00, commit 017bac4
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
T4 đang chấm L3 đã hoàn tất và chạy L4 smoke riêng trên C1. Nguồn chỉ thị: research/lifemate/codex-mega-prompt-v4.md.
L4 full152 đang chạy: PID 40719/40720, start 2026-11-03T03:02:44+07:00; dự kiến35–45 phút.
Log outputs/logs/l4-v4-dev-a-gold-01-worker.log; output outputs/l4-v4-dev-a-gold-01.jsonl; source live giữ bất biến.
E7 output và snapshot G2 giữ nguyên; score/decision nằm ở research/lifemate/e7-c1-audio-summary-v4-01.json.
Làm trực tiếp trong một chat, không dùng điều phối phiên, helper hoặc subagent. Không có hạn ngày.
Nhánh codex/lifemate-autopilot; draft PR #7 vào main. Không merge hoặc force-push.
Dữ liệu đọc qua LIFEMATE_DATA_ROOT; models/ theo configs/models.json.
## Cấu hình tốt nhất (controller, flags, model, adapter; điểm dev-A gold/audio)
Best làm việc C1+L3: native, --block-repeated-calls, Qwen3.5-4B MLX4bit; chưa adapter.
Dev-A gold29.515977, timeout6, P9529.9205s; audio/dev-B/CUDA của cấu hình này chưa đo.
CLI đã đổi mặc định native theo v4; baseline vẫn chọn được bằng --controller baseline.
C1 không L3 là control cố định: gold29.088346, audio14.098884, dev-B31.5; không gán số này cho C1+L3.
V4 chọn theo điểm, empty giảm tối đa2, timeout M3 tăng tối đa3; CUDA thật vẫn cần kiểm T9.
G1 v3 fail latency được giữ nguyên trong lịch sử; G1 v4 promote C1, không dùng thêm dev-B.
## Task đã xong (mỗi task một dòng, kèm kết quả chính)
T0 xong: v4_assess, CLI native, 243 tests xanh; legacy/v3 giữ nguyên; research/lifemate/v4-regate.json.
Regate E1 được giữ; E2n, E3n và L1 vẫn discard. Journal G1-v4-decision-01 đã append.
ASR train T009 hoàn tất 1080 nguồn/3516 audio, được người dùng chấp nhận; không chạy lại.
G2 baseline audio đã chấm: 7.719298/100,4 timeout,P9524.5846s; không rerun.
T2/E7 xong: score tăng nhưng G2 FAIL vì8 timeout>control4+3; P9530.0188s.
Audio/gold48.47%, cảnh báo ASR; E8 lost19/46 gold-present,331 gold-absent; không đánh đồng.
E11 skip: mất4 slot số,0 tiền/ngày so15 tên/text; T3 top5 gold/audio trong summary/state.
T1 xong: G3 PASS, research/lifemate/p4-g3.json; ready3389 train+162 loss-heldout, cap8072, không rerun.
T5 runner scripts/train_lora.py đã có: BF16/4bit pin, tensor budget, LoRA124 modules, checkpoint resume.
258 unittest và Ruff xanh, đã sửa kiểm tensor BF16; chưa load model hoặc chạy smoke50. Khi chạy phải giữ nguyên source/provenance.
T3 hoàn tất top5 gold/audio; tiếp T8 theo E9 rồi E10 và các giả thuyết được dữ liệu ủng hộ.
Checkpoint HF BF16 đã tải đúng pin;4,659,865,088 tensor elements, LoRA dự kiến16,232,448/124modules.
Download là I/O, không load model; đối chiếu start01:17:37 VN và command thực vì Python đã exec từ đường dẫn .venv.
## Task kế tiếp và hàng đợi job
E7 đã chốt, không chạy lại. L3 full152 exit0; đang chấm từ outputs/l3-v4-dev-a-gold-01.*.
Giữ snapshot bất biến; source live và launcher cũng giữ nguyên trong lúc job chạy để resume an toàn.
T1 đã dùng lại bundle outputs/p4-g3-bundle-01; hashes khớp, không tạo lại ASR/export.
Sau đó T4 L3/L4, T5 smoke, T6 train nếu phù hợp, T7 adapter eval, T8 controller, T10 validation.
T8 không áp plateau v3; dừng nhánh sau5 discard liên tiếp. Mỗi run một yếu tố và cùng IDs với control.
CPU đang viết scripts/train_lora_cuda.py cho T6-K; còn review/test trước commit, không chạy GPU trên Mac.
L4 preregister X=8s từ ceil(P75=7.9061s) của466 model turns C1, gồm prefill+decode.
L3 KEEP: gold+0.427632, CI[0;1.118421], timeout9→6; research/lifemate/l3-v4-summary.json.
L4 smoke10 PASS; full152 chạy riêng trên C1, L3 tắt. Nếu L4 được giữ mới thử kết hợp theo v4.
## Ngân sách (dev-B x/6, validation y/2)
Dev-B2/6; validation0/2, khóa tới T10 có kết quả CUDA. Historical charges giữ nguyên.
Mỗi model run đúng1 journal row và tối đa1 summary; provenance ở run.json; không tạo giấy tờ launch/plan riêng.
Held-out phải reserve state và journal trước chạy, final summary được dẫn từ dòng đó; không sửa dòng lịch sử.
## Job Kaggle (job, tài khoản, trạng thái)
Chưa có CLI hoặc credential được phát hiện; chuẩn bị job cho acc1 đến acc6 rồi tiếp tục việc Mac.
T9 acc1 đã chuẩn bị: kaggle/jobs/t9-latency-c1/README.md; dataset ở outputs/kaggle/t9-latency-c1/dataset.
Chưa upload hoặc chạy GPU. Đã kiểm229 hashes và compile notebook; chỉ metadata/code được commit.
T6-K train dùng checkpoint HF gốc; T11 cần audio→prediction offline, watchdog và chạy thử thực trên acc5.
## Đã bỏ qua vì bị cấm (mục 1.2)
Không chạy điều phối phiên cũ, không helper/AI khác, không hai model job cùng lúc, không nộp portal.
Lịch30 phút cũ vẫn PAUSED. User03/11 đã yêu cầu và bật heartbeat1 giờ trong chính chat này.
Heartbeat lưu HANDOFF/state rồi tiếp tục v4; tôn trọng pause/stop mới nhất, không khởi trùng job.
ID lịch: lifemate-l-u-handoff-v-ti-p-t-c-m-i-gi. Không thêm model/data ngoài allowlist hoặc chi tiền.
## Việc người dùng làm sau
Acc1 có thể chạy job T9 theo README tiếng Việt; kết quả đặt ở outputs/kaggle/t9-latency-c1/results/.
Chỉ dữ liệu train đã lọc và dev-A được đưa lên Kaggle; không dev-B,validation,nhãn hoặc final_state.
