# HANDOFF Phiên 2 (Mac) — 2026-11-03T16:11:15+07:00, commit nền fb08208
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
M3 full 152 đang chạy: supervisor PID 20749, worker PID 20750, bắt đầu 2026-11-03T16:10:03+07:00.
Log outputs/logs/m3-a1-agent-audio-v5-01-worker.log; output outputs/m3-a1-agent-audio-v5-01.jsonl; dự kiến 43–46 phút trên M3.
Nguồn chỉ thị là codex-mega-prompt-v5-phien2.md; user_paused=false. Ngoại lệ lịch 15 phút theo yêu cầu mới.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST.json vẫn C1+L3+E5: native, block-repeated-calls, bank outputs/e5-fewshot-bank-v4-02, budget 2.048.
LLM Qwen3.5-4B MLX 4-bit, ASR Qwen3-ASR 0.6B MLX 8-bit, Vietnamese; không context/postprocess/adapter.
Gold 31,811821; audio 14,442356; timeout 8/152, P95 audio 30,0176 giây. Chưa có chất lượng agent mới.
Training bundle đúng cấu hình: outputs/e5-training-bundle-v4-01, 2.450 train + 91 loss-heldout.
## Task đã xong (mỗi task một dòng, kèm số chính)
M3 smoke 01 bị CLI từ chối trước model load; smoke 02 dùng manifest riêng và đã qua.
M0: v5 gates giữ legacy/v3/v4; state 11 khóa, archive v4 nguyên vẹn; BEST đúng cấu hình.
M1: 152 ID, 40 mẫu giảm: khác 24, không call 8, mất thực thể hiện tại 6, chỉ timeout audio 2.
M1: CER 20,6708%, WER 36,5317%; mất 15/26 slot tên/chuỗi. Không quy mọi lỗi khác cho ASR.
M2 control: đủ 534 audio, transcript khớp E5 534/534; recall tên 11/26, P95 ASR 1,7761 giây.
A1: original pin chuyển bf16, 782.426.112 phần tử tensor; models/qwen3-asr-0.6b-bf16-v5-01.
A1 full 152: CER 20,6176%, WER 36,2171%, recall 11/26, P95 ASR 2,8282; qua ASR filter, chưa promote agent.
A2 full 152: CER 20,5705%, recall 13/26, P95 ASR 3,1548; discard vì tăng thời gian hơn 1 giây.
M6 CPU: bank outputs/e5a-audio-fewshot-v5-01 có 530 train, T009 ASR, tối đa 892 token; chưa agent evaluation.
M6 chỉ đổi speech, giữ context/call/result/ranking. Không chạy lại T009.
M4 CPU: áp L5 patch đúng base hashes; min-generation-seconds=3 đã đăng ký, mặc định 0; chưa model run.
M5 CPU: E13 asr-aware-prompt có code/test, mặc định tắt; chưa chạy model hoặc đổi BEST.
E13 renderer đã có flag và test giữ nguyên target; chưa tạo training bundle cho ứng viên chưa giữ.
Bộ chấm summarize_v5_run.py đã có; chỉ nhận run complete đủ 152 ID, đối chứng lấy từ BEST, một summary.
Kiểm mới nhất: 348 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format xanh.
Tensor ứng viên bf16: LLM 4.670.665.216 + ASR 782.426.112 = 5.453.091.328, dưới giới hạn.
A2-short: CER 22,3103%, recall tên 14/26, P95 2,3322 giây; discard vì CER tăng.
## Task kế tiếp và hàng đợi
M3 chỉ thay ASR 8-bit thành bf16; giữ nguyên controller, LLM, bank và mọi giới hạn.
Khi xong: summarize_v5_run.py --candidate outputs/m3-a1-agent-audio-v5-01 --run-id M3-A1-agent-audio-v5-01 --output research/lifemate/m3-a1-audio-v5-summary.json.
Sau chấm mới ghi một journal row, cập nhật BEST nếu gate qua, state/HANDOFF/report, commit/push rồi M4.
Không có tổ hợp mới vì chỉ một biến thể ASR được giữ; không chạy lại A1 y hệt để chọn số đẹp.
A3 không chạy lại Vietnamese/greedy; API không beam, transcript control tối đa 60 token so cap 256.
A4 bỏ vì lỗi tên lớn hơn số/tiền/ngày; A5 đã dedup 534/534 audio, không lặp trong mẫu.
M3 xong thì M4 L5 gold/audio, M5 E13 audio, M6 E5a audio, M7 controller và M8 nếu đủ điều kiện.
E14 chưa có trigger trong 309 kết quả tool E5; E15 không có lỗi parser/blank ở 22 mẫu không call.
Mỗi model run đúng một journal row; source đang dùng bất biến; output cũ không ghi đè.
## Ngân sách (dev-B x/6)
Dev-B 2/6; M8 chỉ khi best tăng ít nhất 3 điểm audio. Validation 0/2 thuộc Phiên 1, không chạy ở Mac.
## Kết quả từ Phiên 1 đã đọc
Sau git fetch chưa có origin/codex/lifemate-cuda; không có outputs/kaggle/k5-*/results/.
Phiên 1 lo Kaggle/CUDA/LoRA/validation/bundle; không sửa .worktrees/ hoặc file của Phiên 1.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Lịch cũ 30 phút và một giờ vẫn PAUSED. Người dùng mới yêu cầu lịch 15 phút trong chat hiện tại.
Lịch lifemate-ti-p-t-c-m-i-15-ph-t đang ACTIVE, gửi đúng "tiếp tục công việc"; tôn trọng stop/pause mới.
Không helper/subagent/AI khác. Không dùng public prediction/điểm để tuning.
## Việc người dùng làm
Người dùng yêu cầu giữ phiên hoạt động, không kết thúc lượt, cập nhật M3 khoảng mỗi phút và chấm ngay khi xong.
Lịch 15 phút vẫn được giữ theo yêu cầu trước; đây không phải thay thế việc theo dõi trực tiếp.
