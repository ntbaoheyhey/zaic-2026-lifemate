# HANDOFF v7 Phiên A — 2026-11-04T05:03:17+07:00, commit nền 4d937e4
## Đang làm (job Mac: PID, log, dự kiến xong)
ASR2 agent audio152 đang chạy: supervisor90141/worker90142, bắt đầu 2026-11-04T05:03:17+07:00; PID/command/start thật đã kiểm. Log outputs/logs/v7-a1-asr2-agent-audio-152-01.log. Smoke2 qua,0 timeout/lỗi thực thi; dự kiến khoảng45 phút. BEST chỉ đổi ASR.
## BEST
C1+L3+E5+L5 không đổi: gold32,425856; audio14,818296; timeout1/152, P95 28,0554 giây. ASR/LLM chưa fine-tune. Hai file BEST giống nhau.
## Đã xong
A0 hoàn tất: prompt v7, AGENTS, outputs/BEST, handoff và WIP Kaggle/EOS20 bàn giao C đã commit/push.
A1 ASR FT vòng1 full152: audio17,521075, delta+2,702780, CI95[−3,120479;8,192961]; timeout5 so1. BỎ vì vượt guard+3; không tạo public.
A4 CPU: gold80/143 read chưa khớp (35 thiếu call,45 sai argument),70 trước write;46/68 mẫu thiếu read có history. Train905/1123 read trước write; chỉ aggregate.
A4 --current-read-prompt mặc định tắt, không ép call/retry. Gold152:31,644215, delta−0,781642. Audio152:13,870614, delta−0,947682, CI95[−3,189223;1,268797]; timeout1, P95 27,7544. BỎ, giữ flag tắt.
464 unittest với DATA_ROOT và Ruff PASS ở code commit gần nhất. Mỗi run đúng một journal row và tối đa một summary; không sửa source trong gold/audio.
A4 argument diagnostic:38 cặp read lệch argument cùng tên duy nhất;23 cặp thêm optional,12 lệch chuỗi strict,4 fuzzy,1 thiếu optional (chồng lấp).25 trường thừa đều không rỗng, không khớp default; chưa chứng minh nguyên nhân ngữ nghĩa.
ASR2 B giao đã kiểm full hash MLX8/FP16, đúng base/revision/licence, layer merge và tensor; không nạp model. E5a530 ví dụ và hash T009 đã kiểm, đều thuộc train1081.
ASR2 Mac ASR152 PASS: CER12,871473%, tên17/26, P95 1,912602 giây so control1,776083; mọi audio turn đủ. ASR smoke2/full đều journal một lần, summary giữ ở outputs; chưa kết luận chất lượng agent.
## Hàng đợi Mac
Ưu tiên LLM B sẵn: gold152 theo v4 và guard ask_plus_action/rare rồi audio152. Chưa có handoff LLM.
ASR2 ASR smoke2/152 và agent smoke2 đều qua; agent audio152 đang chạy. Chấm bằng summarize_v5_run.py --gate iteration, so m4-l5-audio-v5-01; không dùng gate controller nới lỏng. Chưa tạo summary/journal full audio.
E5a rồi E13 trên BEST sau fine-tune; queue mới, không dùng resume cũ. Nếu BEST đổi trước lượt chạy thì cập nhật cấu hình kế thừa.
A2 khi BEST đổi, tối đa hai/ngày; kiểm cuda.json tránh trùng, đánh giá model B sẵn trước public. Dev-B khi audio hơn L5≥3; validation khi B xong và A3 đã đo hết.
## Model từ phiên B đã đo / đang chờ
outputs/handoff/models.json giao asr-ft-epoch2-01 lúc04:35:12: models/v7-b-asr2-8bit-01 và models/v7-b-asr2-fp16-01. CPU CER13,0063%, tên17/26; chưa đo tốc độ Mac hoặc chất lượng agent.
Hai LLM còn train theo train-state; A không gọi Kaggle, không sửa state/handoff B/C. Chưa merge B/C vì BEST chưa đổi và chưa cuối ngày.
## Submission public (bản, cấu hình, timeout, 0 call, điểm nếu có)
pub-l5-01: L5, PASS634;5 timeout,149 mẫu0call; điểm người dùng báo18,87000. Không đọc prediction public hoặc dùng điểm tuning; pub-baseline-01 abandoned-by-user.
C handoff discard-prefill2048-regression; CUDA152 chưa qua, chưa có public Kaggle. Không suy số Mac/smoke thành A30.
Reservation pub-l5-01/model-research-asr released; hai llm-backup waiting. Giữ metadata phiên khác; active mới chặn job Mac mới. Giữ worktree/lịch sử CUDA.
## Ngân sách
Dev-B2/6, validation0/2 chưa dùng thêm. Tensor thật LLM4.539.265.536;ASR782.426.112;tổng bảo thủ5.471.715.840.
## Việc người dùng làm
Không cần xác nhận để A tiếp tục. Người dùng tự Share notebook/dataset group Zalo AI Challenge 2026 quyền xem, giữ private; tự upload portal khi có bản PASS.
Chưa có bản public mới; mốc BTC theo submission-checklist, chưa khẳng định mốc chưa xác minh. Lịch cũ ACTIVE đúng prompt v7 A đã kiểm.
