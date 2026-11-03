# HANDOFF v7 Phiên A — 2026-11-04T03:19:57+07:00, commit nền 4345d3c
## Đang làm (job Mac: PID, log, dự kiến xong)
A4 gold152 đang chạy: supervisor59796/worker59797, bắt đầu 2026-11-04T03:19:56+07:00; identity PID/command/start đã kiểm. Log outputs/logs/v7-a4-current-read-gold-01.log. Dự kiến khoảng40 phút theo control, chưa đo đủ.
user_paused=false; lịch cũ v6 ACTIVE. Smoke2 đã qua; source giữ nguyên trong khi gold chạy. Chấm gold đủ152 để chẩn đoán rồi audio152 theo v7 A4; gate audio2.1 quyết định BEST. Gold-pass prerequisite trong2.2 áp dụng adapter A3. BEST chưa đổi.
## BEST
C1+L3+E5+L5 không đổi: gold32,425856; audio14,818296; timeout1/152, P95 28,0554 giây. ASR/LLM chưa fine-tune. Hai file BEST giống nhau.
## Đã xong
A0: lưu prompt v7, AGENTS, bản sao outputs/BEST, thư mục handoff; WIP code Kaggle/EOS20 bàn giao C đã commit/push. CLI provenance dùng đường dẫn tương đối.
A1 full152 chỉ thay ASR FT MLX8: audio17,521075, delta+2,702780, CI95[−3,120479;8,192961]; 5 timeout so1, P95 29,5311. BỎ vì vượt guard timeout+3 dù đủ ngưỡng tăng điểm. Empty guard qua; không tạo public.
A1 đủ ID/data/config; source/hash được kiểm; đúng một journal row và summary research/lifemate/v7-a1-asr-ft-audio-summary.json. Không chạy lại để tìm số đẹp.
A4: một launch bị CLI chặn --limit trước nạp model; journal riêng, sửa bằng subset manifest và run ID mới; không đổi source hay output.
A4 CPU: gold80/143 read chưa khớp (35 thiếu tên/số call,45 sai argument),70 trước write;46/68 mẫu thiếu read có history. Train905/1123 read trước write. read-call-gap-v7.json chỉ aggregate.
464 unittest với DATA_ROOT và Ruff PASS; gồm 4 test A4 về mặc định, CLI, pipeline và actual-call accounting. E5a bank530 ví dụ train gốc, hash transcript T009 đã kiểm; chưa chạy model E5a/E13.
## Hàng đợi Mac
A3 ưu tiên khi B giao LLM: gold152 qua gate v4 và guard ask_plus_action/rare rồi audio152. Chưa có model sẵn.
A4 prompt đọc bằng chứng hiện tại: smoke rồi gold và audio; chỉ giữ theo gate audio v7. Điều kiện hàng đợi được sửa trước khi tính bất kỳ metric gold nào, theo đúng mụcA4. E5a rồi E13 sau đó trên BEST.
A2 chỉ khi BEST đổi; tối đa hai/ngày, kiểm cuda.json tránh trùng, ưu tiên đánh giá B đang chờ. Dev-B chỉ khi BEST hơn L5≥3; validation khi B xong và A3 đã đo hết.
## Model từ phiên B đã đo / đang chờ
Chưa có outputs/handoff/models.json tại lần kiểm sau A1. B sở hữu acc2/acc4/acc5; A không gọi/push Kaggle. LLM handoff sẽ có mlx_4bit, fp16_merged, hash và tensor; A kiểm lại trước chạy.
Đã fetch nhánh B/C; chưa merge vì BEST chưa đổi. Không sửa file handoff/state của B/C.
## Submission public (bản, cấu hình, timeout, 0 call, điểm nếu có)
pub-l5-01: L5, PASS634;5 timeout,149 mẫu0call; điểm người dùng báo18,87000. Không đọc prediction public hoặc dùng điểm tuning; giữ pub-baseline-01 abandoned-by-user.
C handoff lúc02:50:19: EOS20 trượt timeout, chưa qua CUDA152, chưa có public. Không suy số Mac/smoke thành A30.
Reservation pub-l5-01/model-research-asr released; hai llm-backup waiting; giữ metadata phiên khác. Mọi active mới chặn model Mac mới.
## Ngân sách
Dev-B2/6, validation0/2, chưa dùng thêm. Tensor thật kiểm từ header: LLM4.539.265.536;ASR782.426.112;tổng bảo thủ5.471.715.840.
Không helper/browser/Kaggle push/Drive/portal/public dataset; không đổi allowlist hoặc train lại ASR trong A.
## Việc người dùng làm
Không cần xác nhận để A tiếp tục. Người dùng tự Share notebook/dataset group Zalo AI Challenge 2026 quyền xem, giữ private; tự upload portal khi có bản PASS.
Chưa có bản public mới; mốc BTC theo submission-checklist, chưa khẳng định mốc chưa xác minh.
