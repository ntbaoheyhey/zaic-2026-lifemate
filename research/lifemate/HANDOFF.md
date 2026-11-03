# HANDOFF Phiên 2 (Mac) — 2026-11-03T16:00:26+07:00, commit nền c8d861f
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
A2 context full152 đã xong; chuẩn bị A2-short chỉ giảm context budget2048→512. Không còn model job đang chạy.
Nguồn chỉ thị là codex-mega-prompt-v5-phien2.md; user_paused=false. Không tạo lịch định kỳ.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST.json vẫn C1+L3+E5: native, block-repeated-calls, bank outputs/e5-fewshot-bank-v4-02, budget2048.
LLM Qwen3.5-4B MLX4bit, ASR Qwen3-ASR0.6B MLX8bit, Vietnamese; không context/postprocess/adapter.
Gold31,811821; audio14,442356; timeout8/152, P95audio30,0176 giây. Chưa có chất lượng agent mới.
Training bundle đúng cấu hình: outputs/e5-training-bundle-v4-01, 2450 train +91 loss-heldout.
## Task đã xong (mỗi task một dòng, kèm số chính)
M0: v5 gates giữ legacy/v3/v4; state11 khóa, archive v4 nguyên vẹn; BEST đúng cấu hình.
M1: 152 ID, 40 mẫu giảm: khác24, không call8, mất thực thể hiện tại6, chỉ timeout audio2.
M1: CER20,6708%, WER36,5317%; mất15/26 slot tên/chuỗi. Không quy mọi lỗi khác cho ASR.
M2 control: đủ534 audio, transcript khớp E5 534/534; recall tên11/26, P95ASR1,7761 giây.
A1: original pin chuyển bf16, 782.426.112 phần tử tensor; models/qwen3-asr-0.6b-bf16-v5-01.
A1 full152: CER20,6176%, WER36,2171%, recall11/26, P95ASR2,8282; qua ASR filter, chưa promote agent.
A2 full152: CER20,5705%, recall13/26, P95ASR3,1548; discard vì tăng thời gian hơn1 giây.
M6 CPU: bank outputs/e5a-audio-fewshot-v5-01 có530 train, T009 ASR, max892 token; chưa agent evaluation.
M6 chỉ đổi speech, giữ context/call/result/ranking. Không chạy lại T009.
M4 CPU: áp L5 patch đúng base hashes; min-generation-seconds=3 đã đăng ký, mặc định0; chưa model run.
M5 CPU: E13 asr-aware-prompt có code/test, mặc định tắt; chưa chạy model hoặc đổi BEST.
Kiểm mới nhất:344 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format xanh.
## Task kế tiếp và hàng đợi
A2-short: smoke10 rồi full152; lý do là A2 tăng recall nhưng vượt guard latency. Chỉ đổi độ dài context.
Nếu short qua, kết hợp với bf16 và kiểm ASR một lần; sau đó M3 live agent audio cùng152 ID, gate v5.
A3 không chạy lại Vietnamese/greedy; API không beam, transcript control tối đa60 token so cap256.
A4 bỏ vì lỗi tên lớn hơn số/tiền/ngày; A5 đã dedup534/534 audio, không lặp trong mẫu.
M3 xong thì M4 L5 gold/audio, M5 E13 audio, M6 E5a audio, M7 controller và M8 nếu đủ điều kiện.
E14 chưa có trigger trong309 kết quả tool E5; E15 không có lỗi parser/blank ở22 mẫu không call.
Mỗi model run đúng một journal row; source đang dùng bất biến; output cũ không ghi đè.
## Ngân sách (dev-B x/6)
Dev-B2/6; M8 chỉ khi best tăng ít nhất3 điểm audio. Validation0/2 thuộc Phiên1, không chạy ở Mac.
## Kết quả từ Phiên 1 đã đọc
Sau git fetch chưa có origin/codex/lifemate-cuda; không có outputs/kaggle/k5-*/results/.
Phiên1 lo Kaggle/CUDA/LoRA/validation/bundle; không sửa .worktrees/ hoặc file của Phiên1.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Không helper/subagent/AI khác hoặc lịch định kỳ. Không dùng public prediction/điểm để tuning.
## Việc người dùng làm
Chưa cần thao tác. Người dùng hỏi ETA: vòng ASR vài phút; agent audio đầy đủ khoảng45–60 phút; các vòng chính vài giờ.
