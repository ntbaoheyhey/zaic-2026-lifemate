# HANDOFF — 2026-11-03T01:42:39+07:00, commit b4bacdc
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
T2 E7 đang chạy; T4 đã chuẩn bị ngoài source, T5 runner đã có code/test. Nguồn duy nhất: research/lifemate/codex-mega-prompt-v4.md.
E7 full152 chạy: PID 9967/9968, start 2026-11-03T01:08:01+07:00; dự kiến 35–50 phút.
Log outputs/logs/e7-c1-dev-a-audio-01-worker.log; output outputs/e7-c1-dev-a-audio-01.jsonl; source snapshot G2 và live giữ bất biến.
Làm trực tiếp trong một chat, không dùng điều phối phiên, helper hoặc subagent. Không có hạn ngày.
Nhánh codex/lifemate-autopilot; draft PR #7 vào main. Không merge hoặc force-push.
Dữ liệu đọc qua LIFEMATE_DATA_ROOT; models/ theo configs/models.json.
## Cấu hình tốt nhất (controller, flags, model, adapter; điểm dev-A gold/audio)
C1: native, flags tùy chọn tắt, Qwen3.5-4B MLX4bit và Qwen3-ASR-0.6B8bit, chưa adapter.
CLI đã đổi mặc định native theo v4; baseline vẫn chọn được bằng --controller baseline.
Dev-A gold 29.088346; audio chưa đo. Dev-B gold 31.5, gain +6.981061 so baseline.
V4 chọn theo điểm, empty giảm tối đa2, timeout M3 tăng tối đa3; CUDA thật vẫn cần kiểm T9.
G1 v3 fail latency được giữ nguyên trong lịch sử; G1 v4 promote C1, không dùng thêm dev-B.
## Task đã xong (mỗi task một dòng, kèm kết quả chính)
T0 xong: v4_assess, CLI native, 243 tests xanh; legacy/v3 giữ nguyên; research/lifemate/v4-regate.json.
Regate E1 được giữ; E2n, E3n và L1 vẫn discard. Journal G1-v4-decision-01 đã append.
ASR train T009 hoàn tất 1080 nguồn/3516 audio, được người dùng chấp nhận; không chạy lại.
G2 baseline audio đã chấm: 7.719298/100,4 timeout,P9524.5846s; không rerun.
E7 smoke10 PASS về crash:1 timeout/0 lỗi; full152 đã launch; smoke không là evidence chất lượng.
T1 xong: G3 PASS, research/lifemate/p4-g3.json; ready3389 train+162 loss-heldout, cap8072, không rerun.
T5 runner scripts/train_lora.py đã có: BF16/4bit pin, tensor budget, LoRA124 modules, checkpoint resume.
247 unittest và Ruff xanh; chưa load model hoặc chạy smoke50. Khi chạy phải giữ nguyên source/provenance.
T3 đã xếp top5 nhóm gold trong state; đang chờ E7 để xếp audio và chọn thứ tự T8.
Đang tải checkpoint HF BF16 đúng allowlist; PID12144, log outputs/logs/v4-qwen35-bf16-download-01.log.
Download là I/O, không load model; đối chiếu start01:17:37 VN và command thực vì Python đã exec từ đường dẫn .venv.
## Task kế tiếp và hàng đợi job
T2 E7 được ưu tiên ngay sau T0; dùng snapshot outputs/g2-source-01 và command trong state.queue.
Giữ snapshot bất biến; source live và launcher cũng giữ nguyên trong lúc job chạy để resume an toàn.
T1 đã dùng lại bundle outputs/p4-g3-bundle-01; hashes khớp, không tạo lại ASR/export.
Sau đó T4 L3/L4, T5 smoke, T6 train nếu phù hợp, T7 adapter eval, T8 controller, T10 validation.
T8 không áp plateau v3; dừng nhánh sau5 discard liên tiếp. Mỗi run một yếu tố và cùng IDs với control.
CPU làm T3, chuẩn bị T4 trong outputs/v4-t4-prepared, rồi jobs Kaggle; không sửa live source.
L4 preregister X=8s từ ceil(P75=7.9061s) của466 model turns C1, gồm prefill+decode.
T4 staged code có10 test mới và243 regression xanh; chưa tích hợp vào source đang chạy.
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
