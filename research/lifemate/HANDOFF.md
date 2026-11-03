# HANDOFF v7 Phiên A — 2026-11-04T02:26:09+07:00, commit nền 0afc5fc
## Đang làm (job Mac: PID, log, dự kiến xong)
A0 đã mở lại theo prompt v7; user_paused=false. A1 full152 đang chạy: supervisor PID 16908, worker 16909, bắt đầu 2026-11-04T02:27:03+07:00; đã kiểm command và start time thật.
Lịch cũ LifeMate v6 mỗi giờ đã ACTIVE, đọc prompt v7 A; không tạo lịch mới. Chỉ dừng khi người dùng nhắn dừng.
## BEST
C1+L3+E5+L5: gold 32,425856; audio 14,818296; timeout 1/152, P95 28,0554 giây. ASR/LLM chưa fine-tune. Hai file BEST giống nhau.
ASR fine-tune models/v6-asr-ft-8bit-01 đã qua bộ lọc CER 14,0752% so 20,6708%; tên 15/26 so 11/26; P95 ASR 1,9093 giây. Smoke agent2 đã qua; chưa chứng minh agent full152.
## Đã xong
A0: 457 unittest với DATA_ROOT, Ruff lint/format 311 file PASS; sáu file code/notebook cũ đã commit 0afc5fc để C tiếp quản, chưa push notebook Kaggle.
CLI chỉ chuẩn hoá đường dẫn provenance thành tương đối; không đổi cấu hình hay xử lý model. Full unittest và Ruff PASS trước commit.
Đã lưu codex-v7-A.md, viết AGENTS v7, sao chép outputs/BEST.json, tạo outputs/handoff; giữ nguyên metadata/reservation lịch sử và ngân sách.
A4 CPU: gold thiếu/không khớp 80/143 read (35 thiếu tên/số call, 45 sai argument); 70 trước write. Train có 905/1123 read trước write. Báo cáo read-call-gap-v7.json, 460 tests và Ruff PASS. Chưa sửa source đang chạy.
## Hàng đợi Mac
Log outputs/logs/v7-a1-asr-ft-audio-01.log; dự kiến khoảng 43 phút theo control, không phải cam kết. Không sửa source đang chạy.
A1 v7-a1-asr-ft-audio-01: BEST chỉ đổi ASR, 152 dev-A audio cùng control m4-l5-audio-v5-01; output mới, không lặp smoke đã qua.
A3 LLM từ B: gold152 qua gate v4 rồi audio152; ưu tiên trước public. A4 thiếu call đọc; A5 E5a rồi E13; A6 chỉ khi đủ gate.
A2 tạo public khi BEST đổi, tối đa hai/ngày, kiểm cuda.json tránh trùng; không đọc prediction public để tuning.
## Model từ phiên B đã đo / đang chờ
Chưa có outputs/handoff/models.json; không tự kiểm/push Kaggle. B sở hữu acc2/acc4/acc5, C acc1/acc3 và outputs/handoff/cuda.json.
Hai job LLM đã gửi trước v7; trạng thái hiện tại do B xác minh. Chưa có LLM fine-tune được A đo.
## Submission public (bản, cấu hình, timeout, 0 call, điểm nếu có)
pub-l5-01: L5, PASS634; 5 timeout, 149 mẫu 0 call; điểm người dùng báo 18,87000. Giữ pub-baseline-01 abandoned-by-user.
Reservation pub-l5-01/model-research-asr released; hai llm-backup waiting; không sửa metadata của phiên khác.
## Ngân sách
Dev-B 2/6, validation 0/2; chưa dùng thêm. Tổng tensor bảo thủ ASR FT + LLM hiện tại 5.471.715.840, LLM logic 4.539.265.536.
Không helper/browser/Kaggle push/Drive/portal/public dataset; không chạy lại thí nghiệm đã bỏ hay T009.
## Việc người dùng làm
B/C tiếp tục phần việc theo prompt riêng; A không chờ xác nhận. Notebook/dataset cần Share group Zalo AI Challenge 2026 quyền xem, vẫn private; người dùng tự upload portal khi có bản PASS.
Mốc BTC phải kiểm submission-checklist; không khẳng định mốc chưa xác minh.
