# HANDOFF v7 Phiên A — 2026-11-04T06:56:44+07:00, code 114573b
## Đang làm
Người dùng yêu cầu khởi tạo submission, rồi xác nhận rõ: “Tạo bản submission thử trên Kaggle, cho phép bỏ gate hiện tại”. A chỉ tiếp quản một bản thử ASR2 private634 trên acc3; không mở lại nghiên cứu A3/A5 hoặc lịch tự chạy.
Job v7-a-pub-asr2-trial-01 đang đóng gói/preflight; chưa push. C không tạo trùng yêu cầu pub-asr2-kaggle-request-01. Quyền bỏ gate nằm trong trial_authorization, gắn đúng job và fingerprint smoke20.
Mac chỉ CPU đóng gói/test; không có model Mac. Output pub-asr2-01 dừng117/634 giữ nguyên, không resume.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên: audio Mac18,283873, gold32,425856; timeout2/152, P9527,3591giây. Số Mac lịch sử, chưa có BEST Kaggle mới.
Không đổi model, controller, few-shot2048, max_tokens256 hoặc watchdog30; ASR2 FP16 từ checkpoint792, LLM gốc. Bản thử không được ghi là qua gate hoặc final_candidate.
## Đã xong
Smoke v7-c-asr2-s20-01 COMPLETE đã tải và kiểm provenance:20 mẫu,3 timeout,0 execution error, P9530,298935giây; fail operational smoke≤1timeout. Điểm tính timeout17,5; không dùng smoke hoặc so Mac để giữ/bỏ.
Đã ghi đúng một summary/journal cho smoke20. Runtime T4/FP16, Torch2.11.0+cu130, Python3.13.16, Transformers5.13.0; đã đóng băng hash model/source.
Chế độ trial cần xác nhận người dùng đúng reference; mặc định gate vẫn bắt buộc. Full634 giữ đúng thứ tự ID, không đưa nhãn vào input; smoke5 vẫn chặn lỗi thực thi, state không rõ hoặc thay model/runtime.
543 unittest với DATA_ROOT và Ruff lint/format toàn repo PASS; CPU tokenizer trước đó xong5.082 chuỗi, không lệch token/decode.
## Kế tiếp
Hoàn tất preflight4, commit/push code, upload dataset private và push notebook trial acc3; ghi trạng thái/khe GPU trước push, không chạy trùng job.
Sau job: tải prediction/traces, make_submission và validate đúng634 ID; mô tả rõ trial chưa qua gate. Không dùng public để tuning; người dùng tự nộp portal.
Control/đánh giá A acc1, train B acc2/acc4/acc5 vẫn chờ lệnh tiếp tục riêng. Ngoại lệ acc3 chỉ bản thử này; không sửa state/reservation hoặc lịch B/C.
## Kaggle
Acc3 kiểm trực tiếp còn26,86h/30h, inventory mới nhất ASR2 smoke đã COMPLETE; acc1 còn22,87h. Mỗi tài khoản chỉ một GPU job; public trial dùng T4×2, FP16, cùng pip với reference.
Các notebook/dataset luôn private. Lịch cũ A vẫn PAUSED; không thêm lịch. State A active chỉ scope public thử, không phục hồi hàng đợi nghiên cứu.
## Ngân sách
Dev-B2/6, validation0/2; không charge mới. Một bản public thử trong giới hạn tối đa2/ngày; không bỏ bất kỳ historical journal/charge nào.
## Reservation của phiên submission
Giữ nguyên mọi reservation và metadata khác. Các reservation public Mac đã released; các reservation nghiên cứu waiting không tự chạy.
## Đã bỏ qua vì bị cấm
Không chạy Mac, không đổi BEST, không giả gate PASS, không sửa output public cũ, không đọc public prediction để tuning, không nộp portal/Drive.
## Việc người dùng làm
Sau push, Share notebook và dataset private cho group Zalo AI Challenge 2026 quyền xem; tự nộp portal khi có file validate PASS. Bản thử này chấp nhận rủi ro timeout theo xác nhận của người dùng.
