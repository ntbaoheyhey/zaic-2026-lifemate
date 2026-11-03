# HANDOFF Phiên 2 (Mac) — 2026-11-03T17:09:42+07:00, commit nền 9acf2ca
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
ĐÃ TẠM DỪNG theo người dùng để mang máy ra ngoài. user_paused=true; không tự resume.
M4 gold đã dừng tại 14/152 cặp prediction/trace, exit 130 lúc 17:07:22 VN; không còn job model.
Đã kiểm PID 37881 và 37882 kết thúc; command/start time khớp trước khi gửi SIGTERM.
Output outputs/m4-l5-gold-v5-01.jsonl giữ nguyên; run.json ghi pause và source hashes vẫn khớp.
Mẫu đang dở có thể bị ngắt; không chấm hoặc điền kết quả cho mẫu đó. Giữ nguyên mọi dữ liệu đã ghi.
Lịch 15 phút đã PAUSED; các lịch cũ 30 phút và một giờ cũng PAUSED. Chỉ tiếp tục khi người dùng yêu cầu mới.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST vẫn C1+L3+E5: native, block-repeated-calls, bank outputs/e5-fewshot-bank-v4-02, budget 2.048 token.
LLM Qwen3.5-4B MLX 4-bit; ASR Qwen3-ASR 0.6B MLX 8-bit, Vietnamese; không context/postprocess/adapter.
Gold 31,811821; audio 14,442356; timeout 8/152, P95 audio 30,0176 giây.
Training bundle outputs/e5-training-bundle-v4-01 có 2.450 train + 91 loss-heldout; chưa cần render lại.
## Task đã xong (mỗi task một dòng, kèm số chính)
M0: v5 gates giữ legacy/v3/v4; state 11 khóa, archive v4 nguyên vẹn; BEST đúng cấu hình.
M1: 152 ID, 40 mẫu giảm; CER 20,6708%, mất 15/26 slot tên/chuỗi.
M2 control: 534 transcript khớp E5; recall tên/chuỗi 11/26, P95 ASR 1,7761 giây.
A1 bf16 qua ASR filter: CER 20,6176%, recall 11/26; sau đó trượt agent gate ở M3.
A2 context dài bị loại vì P95; A2-short bị loại vì CER tăng lên 22,3103%.
M3 đủ 152 audio: 15,911654, delta +1,469298, CI95 [−0,768405; 4,147165], timeout 9, lỗi thực thi 0.
M3 discard theo v5; BEST không đổi. Summary research/lifemate/m3-a1-audio-v5-summary.json.
M4 L5 code/test và gold smoke 10 đã qua, không timeout/lỗi; full gold dừng theo người dùng ở 14/152.
M5 E13 prompt và renderer có code/test, mặc định tắt; chưa chạy model.
M6 E5a bank có 530 train với T009 ASR, tối đa 892 token; giữ context/call/result/ranking, chưa evaluation.
Bộ chấm chỉ dùng gold filter của cùng candidate/code/config/control để nới gate audio; không sửa source model đang chạy.
Kiểm trước khi lưu: 350 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format xanh.
## Task kế tiếp và hàng đợi
Chờ người dùng yêu cầu tiếp tục. Trước resume đọc AGENTS/HANDOFF/state/BEST và kiểm PID, command/start time.
M4 gold resume dùng đúng command của queue M4-L5-gold-v5-01; không đổi source/model/data/IDs/flags.
Run này ĐÃ CÓ một journal row pending-completion; không thêm dòng thứ hai khi resume hoặc chấm xong.
Khi đủ 152, tạo một summary: research/lifemate/m4-l5-gold-v5-summary.json với --input-mode gold --gate latency.
Sau gold, chạy queue M4-L5-audio-v5-01 với ASR 8-bit; quyết định bằng v5 latency trên audio.
Sau M4: M5 E13 audio, M6 E5a audio, M7 controller và M8 nếu đủ điều kiện.
A3/A4/A5 chưa có việc hợp lệ mới; E14/E15 chưa đủ bằng chứng trigger hoặc lỗi parser.
## Ngân sách (dev-B x/6)
Dev-B 2/6; validation 0/2 thuộc Phiên 1. Không thêm held-out ở phiên này.
## Kết quả từ Phiên 1 đã đọc
origin/codex/lifemate-cuda có hai run K3 failed-before-model-load; chưa có phép đo GPU.
Chưa có outputs/kaggle/k5-*/results/. Không sửa nhánh, file hoặc .worktrees/ của Phiên 1.
## Đã bỏ qua vì bị cấm
pub-baseline-01 abandoned-by-user, không resume. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Không helper/subagent/AI khác. Mọi lịch LifeMate hiện PAUSED theo yêu cầu dừng mới nhất.
## Việc người dùng làm
Mang máy đi bình thường; khi sẵn sàng, yêu cầu tiếp tục. Không có model job hoặc lịch tự đánh thức đang hoạt động.
