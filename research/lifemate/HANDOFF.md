# HANDOFF v7 Phiên A — 2026-11-04T04:35:12+07:00, commit nền 1761313
## Đang làm (job Mac: PID, log, dự kiến xong)
A4 audio152 đang chạy: supervisor84455/worker84456, bắt đầu 2026-11-04T04:04:16+07:00; PID/command/start thật đã kiểm. Đã ghi 105/152 mẫu lúc 2026-11-04T04:35:12+07:00; source hash không đổi. Log outputs/logs/v7-a4-current-read-audio-01.log. Chưa có metric audio.
A4 yêu cầu gold rồi audio; điều kiện gold-pass riêng adapter A3. Đã sửa điều kiện hàng đợi trước khi tính metric gold (commit35247e5); gate audio2.1 không đổi.
## BEST
C1+L3+E5+L5 không đổi: gold32,425856; audio14,818296; timeout1/152, P95 28,0554 giây. ASR/LLM chưa fine-tune. Hai file BEST giống nhau.
## Đã xong
A0: lưu prompt v7, AGENTS, outputs/BEST, handoff; WIP Kaggle/EOS20 bàn giao C đã commit/push. CLI provenance dùng đường dẫn tương đối.
A1 ASR FT MLX8 full152: audio17,521075, delta+2,702780, CI95[−3,120479;8,192961]; timeout5 so1. BỎ vì vượt guard+3; không tạo public.
A4 CPU: gold80/143 read chưa khớp (35 thiếu call,45 sai argument),70 trước write;46/68 mẫu thiếu read có history. Train905/1123 read trước write; chỉ aggregate.
A4 --current-read-prompt mặc định tắt, không ép call/retry; smoke2 qua,0 timeout. Một launch --limit bị CLI chặn trước nạp model đã journal riêng, run mới dùng subset manifest.
A4 gold152:31,644215, delta−0,781642, CI95[−4,057018;2,473058]; timeout2 so1, P95 27,8959. Gold không tăng điểm; chưa kết luận audio, chưa promote.
464 unittest với DATA_ROOT và Ruff PASS. Mỗi run đúng một journal row và tối đa một summary; source không đổi trong gold.
A4 CPU bổ sung trên gold control:38 cặp read lệch argument có cùng tên duy nhất;23 cặp thêm optional,12 lệch chuỗi strict,4 fuzzy,1 thiếu optional (nhóm chồng lấp).25 trường thừa đều không rỗng, không khớp default khai báo; chưa chứng minh nguyên nhân ngữ nghĩa.
## Hàng đợi Mac
A3 ưu tiên nếu B giao LLM đã kiểm hash/tensor: gold152 theo v4 và guard ask_plus_action/rare rồi audio152. Hiện chưa có handoff model.
A4 audio152 trên BEST chỉ thêm current-read-prompt; chọn theo v7 audio2.1. E5a rồi E13 trên BEST sau A4/A3, queue mới không dùng resume cũ.
E5a bank530 ví dụ train gốc và hash T009 đã kiểm. Chưa chạy model E5a/E13; nếu BEST đổi trước lượt chạy thì cập nhật cấu hình kế thừa.
A2 chỉ khi BEST đổi, tối đa hai/ngày; kiểm cuda.json tránh trùng, đánh giá model B sẵn trước public. Dev-B khi audio hơn L5≥3; validation khi B xong và A3 đã đo hết.
## Model từ phiên B đã đo / đang chờ
Chưa có outputs/handoff/models.json. B đã xuất ASR vòng 2 và đang đo ASR trên CPU; hai LLM vẫn RUNNING theo train-state. A không gọi/push Kaggle; chờ handoff hoàn chỉnh, kiểm pin/hash/tensor trước A3.
Chưa merge nhánh B/C vì BEST chưa đổi và chưa cuối ngày; không sửa handoff/state của B/C. Giữ worktree và lịch sử CUDA.
## Submission public (bản, cấu hình, timeout, 0 call, điểm nếu có)
pub-l5-01: L5, PASS634;5 timeout,149 mẫu0call; điểm người dùng báo18,87000. Không đọc prediction public hoặc dùng điểm tuning; pub-baseline-01 abandoned-by-user.
C handoff hiện discard-prefill2048-regression; CUDA152 chưa qua, chưa có public Kaggle. Không suy số Mac/smoke thành A30.
Reservation pub-l5-01/model-research-asr released; hai llm-backup waiting. Giữ metadata phiên khác; active mới chặn job Mac mới.
## Ngân sách
Dev-B2/6, validation0/2 chưa dùng thêm. Tensor thật LLM4.539.265.536;ASR782.426.112;tổng bảo thủ5.471.715.840.
## Việc người dùng làm
Không cần xác nhận để A tiếp tục. Người dùng tự Share notebook/dataset group Zalo AI Challenge 2026 quyền xem, giữ private; tự upload portal khi có bản PASS.
Chưa có bản public mới; mốc BTC theo submission-checklist, chưa khẳng định mốc chưa xác minh.
