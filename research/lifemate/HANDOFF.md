# HANDOFF — 2026-11-03T01:00:32+07:00, commit d507982
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
T0 hoàn tất: 243 unittest, Ruff lint và format xanh; đang commit/push. Nguồn duy nhất: research/lifemate/codex-mega-prompt-v4.md.
Không có job model đang chạy; kiểm scripts/job_status.py và PID/start time trước launch.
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
G2 baseline audio có đủ152 prediction/trace,534 ASR và provenance khớp; chưa chấm, không rerun.
G3 artifacts T017 có đủ slot,ASR variants,leakage,tokens/render/bundle; thiếu p4-g3.json và chốt gate.
Trainer CPU đã có completion loss,checkpoint/RNG/optimizer; runner thật và smoke50 còn thiếu.
## Task kế tiếp và hàng đợi job
T2 E7 được ưu tiên ngay sau T0; dùng snapshot outputs/g2-source-01 và command trong state.queue.
Giữ snapshot bất biến; source live và launcher cũng giữ nguyên trong lúc job chạy để resume an toàn.
T1 chốt G3 bằng bundle outputs/p4-g3-bundle-01 trong lúc E7 chạy; không tạo lại ASR/export nếu hashes khớp.
Sau đó T4 L3/L4, T5 smoke, T6 train nếu phù hợp, T7 adapter eval, T8 controller, T10 validation.
T8 không áp plateau v3; dừng nhánh sau5 discard liên tiếp. Mỗi run một yếu tố và cùng IDs với control.
CPU làm T1/T3, chuẩn bị patch tiếp theo ngoài source đang chạy, chuẩn bị jobs Kaggle.
## Ngân sách (dev-B x/6, validation y/2)
Dev-B2/6; validation0/2, khóa tới T10 có kết quả CUDA. Historical charges giữ nguyên.
Mỗi model run đúng1 journal row và tối đa1 summary; provenance ở run.json; không tạo giấy tờ launch/plan riêng.
Held-out phải reserve state và journal trước chạy, final summary được dẫn từ dòng đó; không sửa dòng lịch sử.
## Job Kaggle (job, tài khoản, trạng thái)
Chưa có CLI hoặc credential được phát hiện; chuẩn bị job cho acc1 đến acc6 rồi tiếp tục việc Mac.
Bundle C1 CUDA gold có sẵn outputs/cuda-latency-c1-06; T9 cần đóng gói job acc1, chưa đo GPU.
T6-K train dùng checkpoint HF gốc; T11 cần audio→prediction offline, watchdog và chạy thử thực trên acc5.
## Đã bỏ qua vì bị cấm (mục 1.2)
Không chạy điều phối phiên cũ, không helper/AI khác, không hai model job cùng lúc, không nộp portal.
Tác vụ định kỳ cũ đã PAUSED; không tạo lịch/heartbeat mới. Không thêm model/data hoặc chi tiền.
## Việc người dùng làm sau
Tài khoản Kaggle chưa có credential: sẽ nhận job private với README tiếng Việt khi đóng gói xong.
Chỉ dữ liệu train đã lọc và dev-A được đưa lên Kaggle; không dev-B,validation,nhãn hoặc final_state.
