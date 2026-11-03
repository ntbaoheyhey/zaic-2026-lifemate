# HANDOFF Phiên 2 (Mac) — 2026-11-03T21:32:09+07:00, commit nền a2273a8
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
Ưu tiên mới: fine-tune cả LLM và ASR trước; 5 job prompt/controller chưa chạy đã được giữ chờ trong state.
M4 audio hoàn tất 152/152 lúc 20:26:20, returncode=0; supervisor/worker cũ 62266/62267 đã thoát.
L5 giữ theo v5 latency: audio 14,818296, delta +0,375940, CI95 [0; 1,127820]; timeout 8→1, P95 28,0554 giây.
R1 smoke 10 đã hoàn tất, 0 execution errors, 0 timeout, actual calls khớp; 5 event gom read.
R1 full gold xong 152/152, hai PID đã thoát; delta −0,111975, gold-filter-fail, không chạy audio.
ASR đã fine-tune đủ 396 bước, một epoch; model tại models/p2-asr-ft-396-fp16-v5-02, kiểm đúng 196 lớp gộp.
LLM p2-ft-llm-efficient-s5-v5-01 đã gửi acc2 lúc 21:32:09; timeout 3.600 giây, chờ 5 optimizer update thành công.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST mới C1+L3+E5+L5: native, block-repeated-calls, min-generation-seconds=3; bank E5-v4-02, budget 2.048 token.
LLM Qwen3.5-4B 4-bit; ASR Qwen3-ASR 0.6B 8-bit, Vietnamese; không context/postprocess/adapter.
Gold 32,425856; audio 14,818296; timeout 1/152, P95 audio 28,0554 giây. CI lower điểm bằng 0, không nói tăng điểm có ý nghĩa thống kê.
Prompt không đổi; bundle outputs/e5-training-bundle-v4-01 có 2.450 train + 91 loss-heldout, training_render_needed=false.
## Task đã xong (mỗi task một dòng, kèm số chính)
M0: v5 gates giữ legacy/v3/v4; state 11 khóa, lịch sử v4 nguyên vẹn.
M1: 152 ID, 40 mẫu giảm; CER 20,6708%, mất 15/26 slot tên/chuỗi.
M2: control khớp E5 534/534; chỉ A1 bf16 qua ASR filter; hai context bị loại.
M3 A1: 15,911654, delta +1,469298, CI [−0,768405; 4,147165], timeout 9; discard theo v5.
M4 gold: 32,425856, delta +0,614035, CI [0; 1,622807], timeout 5→1; diagnostic pass, một journal row cũ được giữ.
M4 audio: keep-v5-latency; summary research/lifemate/m4-l5-audio-v5-summary.json, đã journal đúng một dòng.
R1 đã tích hợp cờ batch-grounded-reads mặc định tắt; full gold trượt, không đưa vào BEST.
P2: 365 tests với dữ liệu và Ruff xanh; QLoRA retry qua CPU preflight bốn bố cục; không có kết luận chất lượng mới.
M5 E13 prompt/renderer đã có code/test, chưa evaluation. M6 E5a có 530 train từ T009 ASR, chưa evaluation.
## Task kế tiếp và hàng đợi
Yêu cầu mới ưu tiên fine-tune hai model; ASR xong, LLM retry dùng SDPA efficient và loss scale128.
K3 NF4 trước chưa có optimizer update do tràn số/hết 900 giây. Retry giữ nguyên dữ liệu/cap6144/layer/LR.
State p2_v5.m7_read_batch giữ base/patch/integrated hash; không áp lại patch đã tích hợp.
R1 gold đã journal một dòng và một summary. E13/E5a cùng R1 audio giữ chờ theo ưu tiên người dùng.
Khi QLoRA smoke qua, resume cùng provenance tới 50 update rồi hoàn tất epoch; không đổi dữ liệu hoặc cờ giữa resume.
Nếu BEST đổi tiếp, sửa cờ kế thừa của các queue chưa chạy; mỗi thí nghiệm một yếu tố, giữ source đang dùng bất biến.
## Ngân sách (dev-B x/6)
Dev-B 2/6; validation 0/2 thuộc Phiên 1. M8 chưa đủ điều kiện: tăng audio so E5 chỉ +0,375940, dưới +3.
## Kết quả từ Phiên 1 đã đọc
K5 đã train 3.166 audio, 396 bước; loss heldout 0,739245→0,516233. Job lỗi chỉ khi lưu generation config.
Đã cứu adapter 5.046.272 tham số bằng Torch CPU/PEFT; sửa export greedy và kiểm gộp, chưa đo CER/recall hoặc agent audio.
Chưa có quality/latency inference CUDA đầy đủ. Không sửa file/nhánh/.worktrees của Phiên 1.
Notebook baseline người dùng gửi v11: Qwen3-4B/baseline, 132/634 timeout (20,82%), latency fail; khác BEST, không dùng public để tuning.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume; không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Không helper/subagent/AI khác. Không tạo lịch mới; tôn trọng mọi pause/stop mới.
## Việc người dùng làm
Chưa cần thao tác; ASR đã fine-tune và xuất xong, tiếp tục LLM. BEST chưa đổi vì adapter chưa qua quality gate.
