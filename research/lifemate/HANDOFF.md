# HANDOFF Phiên 2 (Mac) — 2026-11-03T22:19:51+07:00, commit nền dc875d8
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
ĐANG TẠM DỪNG theo người dùng; state user_paused=true. Giữ job acc3 chạy tiếp, không tự khởi chạy bước mới.
M4 audio hoàn tất 152/152 lúc 20:26:20, returncode=0; supervisor/worker cũ 62266/62267 đã thoát.
L5 giữ theo v5 latency: audio 14,818296, delta +0,375940, CI95 [0; 1,127820]; timeout 8→1, P95 28,0554 giây.
R1 smoke 10 đã hoàn tất, 0 execution errors, 0 timeout, actual calls khớp; 5 event gom read.
R1 full gold xong 152/152, hai PID đã thoát; delta −0,111975, gold-filter-fail, không chạy audio.
ASR đã fine-tune đủ 396 bước, một epoch; model tại models/p2-asr-ft-396-fp16-v5-02, kiểm đúng 196 lớp gộp.
Acc2 p2-ft-llm-efficient-s5-v5-01 COMPLETE: 5 update thành công/40 ví dụ, 1.229,84 giây; peak 6,60/5,77 GiB.
Acc3 p2-ft-llm-fla-s5-v5-01 được giữ chạy: thử 5 update với FLA, cap6144, timeout 3.600 giây; chưa full epoch.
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
P2: 367 tests với dữ liệu, một kiểm gradient Torch riêng và Ruff xanh; hai notebook qua preflight bốn bố cục.
M5 E13 prompt/renderer đã có code/test, chưa evaluation. M6 E5a có 530 train từ T009 ASR, chưa evaluation.
## Task kế tiếp và hàng đợi
Yêu cầu mới ưu tiên fine-tune hai model; ASR xong, LLM đã học thử đúng 5 bước, chưa xong epoch.
Cap6144 chỉ giữ 1.044 ví dụ/386 nguồn; cap8072 giữ đủ 2.450 ví dụ/803 nguồn trong bundle E5 đã kiểm.
State p2_v5.m7_read_batch giữ base/patch/integrated hash; không áp lại patch đã tích hợp.
R1 gold đã journal một dòng và một summary. E13/E5a cùng R1 audio giữ chờ theo ưu tiên người dùng.
Chỉ sau yêu cầu tiếp tục mới: đọc kết quả FLA; nếu qua mới thử cap8072. Không resume checkpoint6144 vào dữ liệu8072.
Cap8072 đã upload dataset private trên acc2 nhưng CHƯA push kernel; không chạy khi đang pause.
Đang sửa chưa commit ba file: prepare_p2_llm_recovery.py, prepare_p2_llm_continuation.py và notebook cap8072 để báo tiến độ.
Cần full test/Ruff, kiểm preflight, cập nhật kernel copy và run.json hash trước khi launch bản notebook mới.
Các thay đổi chung khác trong working tree không do phiên này tạo; không ghi đè hoặc commit lẫn.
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
Phiên đang dừng; acc3 tiếp tục độc lập và tự kết thúc lượt thử. Chờ người dùng yêu cầu tiếp tục; BEST chưa đổi.
