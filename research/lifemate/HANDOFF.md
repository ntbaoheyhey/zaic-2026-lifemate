# HANDOFF v7 Phiên A — 2026-11-04T06:47:08+07:00, code 3aa29a8
## Đang làm
ĐÃ DỪNG theo yêu cầu: đọc, lưu handoff, chuyển việc submission sang Kaggle rồi dừng; không làm việc mới. State user_paused=true; lịch cũ A đã PAUSED.
Kiểm ps PID/PPID, command và start time thật lúc 06:44:57: không có job model trên Mac. Không chạy model, ASR CPU, merge hoặc conversion mới.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên trong hai BEST: audio Mac 18,283873, gold 32,425856; timeout 2/152, P95 27,3591 giây. Đây là bằng chứng lịch sử, chưa có BEST Kaggle mới.
ASR epoch2 đã giữ theo delta +3,465577; CI95 [−1,732340;8,958893], empty đủ điểm 5→4. LLM gốc Qwen3.5-4B chưa fine-tune; chưa final_candidate.
## Đã xong
CPU đã xong: hash, tensor, train-only và tokenizer LLM nhanh; 5.082 chuỗi khớp token ID/decode, không nạp model.
A1 vòng1 bỏ do timeout; A4 current-read bỏ do audio giảm; ASR2 audio Mac đã ghi đúng một summary/journal. Không thêm model run trong lần bàn giao này.
Public Mac pub-asr2-01 dừng lúc 06:39, returncode130, 117/634 mẫu; PID94873/94874 đã hết. Giữ output, không resume hoặc điền mẫu. Reservation A đã released.
## Kế tiếp
Chỉ khi người dùng cho tiếp tục: áp dụng codex-v7-kaggle-follow-up.md, ghi đè phần xung đột của codex-v7-A.md.
A dùng acc1; trước hết control C1+L3+E5+L5 ASR/LLM gốc trên152 dev-A audio CUDA sửa EOS; dùng smoke20 đã xác nhận từ C, nếu thiếu mới smoke20.
Mọi so giữ/bỏ trên Kaggle cùng T4×2, FP16 và pip; ghi platform/gpu/dtype. Sau control mới A1 ASR vòng1, A3 LLM/tổ hợp, A4/A5. Không chạy hàng đợi MLX cũ.
B phụ trách acc2/acc4/acc5; C acc3. Chỉ mượn tài khoản khi accounts.json có dòng nhường. Không tự sửa state/reservation B/C.
## Kaggle
Đã giao yêu cầu pub-asr2-kaggle-request-01 tại outputs/handoff/public-requests.json, status=requested, executor=C/acc3, config/hash/BEST commit đã đóng băng.
CHƯA PUSH job public: chưa có gate CUDA152 đạt cho ASR2. C dùng evidence152 của A đúng cấu hình/GPU/runtime rồi mới smoke5/full634; không chạy gate trùng.
Smoke ASR2 v7-c-asr2-s20-01 của C: trạng thái cuối đã ghi RUNNING lúc06:34:32 trên acc3; không poll hoặc thay đổi khi dừng. Full152 đã chuẩn bị chưa phải gate đạt.
B còn LLM chính theo state cũ; LLM-fast đã xong. models.json chưa có kaggle_source cho ASR2/LLM-fast; B phải giao nguồn private và hash, không vòng tải9GB qua Mac.
## Ngân sách
Dev-B2/6, validation0/2; không charge mới. Quota ghi lần cuối của C: acc1 còn22,87h, acc3 còn27,21h; chưa kiểm lại, không coi là quota hiện tại.
Theo follow-up: mỗi tài khoản30h/tuần, reset07/11 07:00 VN; mỗi tài khoản một GPU job, dưới3h không gửi job dài. Không lấy số Mac để tuyên bố tốc độ A30.
## Reservation của phiên submission
Giữ nguyên mọi reservation/metadata; không có reservation active trong lần kiểm. pub-l5-01 và pub-asr2-01 released; reservation nghiên cứu khác waiting và không tự khởi chạy.
## Đã bỏ qua vì bị cấm
Không khởi chạy public trước gate; không làm control/A3 hoặc công việc mới sau lệnh dừng; không sửa outputs/submissions, public-submissions.md hoặc state B/C.
## Việc người dùng làm
Khi C push notebook/dataset private, Share group Zalo AI Challenge 2026 quyền xem. Người dùng tự nộp portal; chưa tạo submission mới.
Muốn A làm tiếp thì nhắn tiếp tục; lịch A đang PAUSED. Không tự mở lịch mới hoặc bật lịch B/C.
