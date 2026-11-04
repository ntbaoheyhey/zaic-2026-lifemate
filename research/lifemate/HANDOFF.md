# HANDOFF v7 Phiên A — 2026-11-04T08:52:13+07:00, code 2ccc11d
## Đang làm
Đã khởi tạo v7-a-pub-asr2-trial-01 trên Kaggle acc3, private, version1; push08:51:27, trạng thái RUNNING08:51:28. Job tự smoke5 dev-A rồi chạy đủ634 public; chưa có file submission hoàn tất.
Người dùng cho phép bỏ gate hiện tại và nhắn tiếp tục đẩy lên. Ngoại lệ chỉ một trial ASR2 này; quality_gate_passed=false, không đổi BEST hoặc final_candidate.
A đã lưu state, user_paused=true, lịch A vẫn PAUSED; dừng tại đây, không mở nghiên cứu hoặc job khác. Job Kaggle đã gửi tiếp tục chạy độc lập.
## BEST
C1+L3+E5+L5+ASR2 giữ nguyên: audio Mac18,283873, gold32,425856; timeout2/152, P9527,3591giây. Đây là số Mac lịch sử, chưa có BEST Kaggle mới.
Trial dùng ASR2 FP16 checkpoint792, LLM gốc, few-shot2048, max_tokens256, watchdog30; model/source/runtime đóng băng theo smoke20.
## Đã xong
Smoke v7-c-asr2-s20-01 COMPLETE:20 mẫu,3 timeout,0 execution error, P9530,298935giây; fail operational smoke, chưa qua gate CUDA152. Đã có đúng một summary/journal cho smoke20.
Code trial 2ccc11d đã push:543 unittest với LIFEMATE_DATA_ROOT và Ruff lint/format toàn repo PASS; gói634 preflight cả4 bố cục PASS, giữ đúng ID và không upload nhãn/final_state.
Dataset private version1 đã upload và READY; phản hồi403 ban đầu hết sau khi Kaggle xử lý. Notebook version1 đã push, kiểm lại remote is_private=true.
Run/provenance: outputs/kaggle/v7-a-pub-asr2-trial-01/run.json. Chưa ghi dòng kết quả trial khi chưa có outcome; không thêm launch/receipt row vào experiments.jsonl.
Mac không chạy model; CPU tokenizer đã xong5.082 chuỗi, không lệch token/decode. Public Mac pub-asr2-01 dừng117/634 giữ nguyên, không resume.
## Kế tiếp
Chờ lệnh người dùng. Khi được yêu cầu, kiểm job hiện tại không trước09:01:28 ngày04/11; không push lại hoặc tạo trùng. Tải output vào outputs/kaggle/v7-a-pub-asr2-trial-01/results.
Sau khi job xong: kiểm aggregate/provenance, make_submission và validate đủ634 ID, mô tả trial chưa qua gate; ghi đúng một kết quả journal và tối đa một summary. Không đọc public prediction để tuning.
Control A acc1, train B acc2/acc4/acc5 và mọi nghiên cứu khác vẫn chờ lệnh riêng. Không sửa state/reservation hoặc bật lịch B/C.
## Kaggle
Acc3 còn26,86/30 giờ GPU trước push; job cũ ASR2 smoke COMPLETE, không có notebook mới hơn trong inventory. Trial yêu cầu T4×2, FP16; giới hạn25200giây, cùng Python/Torch/pip/model/source với reference.
Nguồn đối chiếu: Torch2.11.0+cu130, Python3.13.16, Transformers5.13.0. Smoke5 vẫn chặn lỗi thực thi, state không rõ hoặc model/runtime khác; timeout được ghi thật, không đổi watchdog.
Notebook/dataset private; yêu cầu pub-asr2-kaggle-request-01 đã được A thực hiện, C không tạo trùng. Không tạo lịch theo dõi mới.
## Ngân sách
Dev-B2/6, validation0/2, không charge mới. Đã khởi tạo một public trial; vẫn giữ giới hạn tối đa2 bản/ngày, không tuning từ public.
## Reservation của phiên submission
Giữ nguyên hash reservation A, state B/C, handoff models/cuda và cả hai BEST. Không khôi phục reservation public Mac đã released.
## Đã bỏ qua vì bị cấm
Không model Mac, không sửa output public cũ, không giả gate PASS, không đổi BEST, không mở nghiên cứu/lịch mới, không nộp portal/Drive.
## Việc người dùng làm
Share notebook và dataset private cho group Zalo AI Challenge 2026 quyền xem. Khi có file make_submission/validate PASS, người dùng tự nộp portal; bản thử này được cho phép bỏ gate, chưa có chứng nhận chất lượng CUDA152.
