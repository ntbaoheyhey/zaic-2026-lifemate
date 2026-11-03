# HANDOFF v6 — 2026-11-04 00:27 VN, commit nền d63aa4b
## Đang làm
Hai smoke LLM đã tải đủ kết quả và qua kiểm hash checkpoint-000005: acc2 v6-ft-fast-s5-01 cap6144, acc4 v6-ft-main-s5-01 cap8072; mỗi job 5 update hữu hạn, chưa có heldout-selected adapter.
Chuẩn bị continuation một epoch bằng scripts/prepare_p2_llm_continuation.py; chỉ push sau khi API xác nhận job trước terminal từ 00:29:54. Checkpoint mỗi 5 update, heldout mỗi 50, dừng sớm sau 3 lần không cải thiện.
Mac vẫn do pub-l5-01 giữ, PID 20543/20544 bắt đầu 23:06:27; reservation active, ETA cũ 02:45:46. Không sửa reservation hoặc snapshot của phiên đó.
## BEST
C1+L3+E5+L5; gold 32,425856, audio 14,818296; timeout 1/152, P95 28,0554 giây. Qwen3.5-4B MLX4 + Qwen3-ASR MLX8, chưa giữ fine-tune.
## Đã xong
A đã merge nhánh CUDA; giữ nguyên worktree và lịch sử CUDA.
ASR đã fine-tune 396 update/1 epoch, heldout loss 0,739245→0,516233; FP16 gộp kiểm 196 lớp ở models/p2-asr-ft-396-fp16-v5-02. Không train lại.
B CPU đủ 152 mẫu/534 audio: CER 14,0972%, WER 23,2403%, tên/chuỗi 15/26, số 14/17, tiền tệ 2/3; control CER 20,6708%, tên 11/26. Còn gate MLX và agent audio.
C smoke nhanh: 1.044 train/48 heldout; 1.031,58 giây train, median ổn định 149,370 giây/update; peak hai GPU 3,998/3,214 GiB.
C smoke chính: đủ 2.450 train/91 heldout; 1.219,49 giây train, median ổn định 178,685 giây/update; peak 4,452/3,737 GiB. Cùng LR 1e-4, FLA 0.6.0, hai T4/FP16.
Hai smoke đã có đúng một journal row mỗi job; summary gốc nằm trong outputs/kaggle/<job>/results/lora-smoke/summary.json. Checkpoint5 chưa được heldout chọn, không gọi là adapter chất lượng.
C6 exporter CPU kiểm từng lớp và converter MLX4 đã có; chưa gộp LLM thật. Base HF local đã kiểm với smoke FLA trước.
D warmup: 1/2 timeout, P95 30,3389 giây; cache mới COMPLETE lúc 00:26:27, 1/2 timeout, P95 30,2661 giây, peak quan sát 10,312 GiB ở 1/2 mẫu; vẫn trượt latency. Đã journal cả hai.
D convolution acc1 v6-cuda-conv-s2-01 kiểm 00:19 RUNNING, kiểm tiếp từ 00:29:53.
Đóng gói nay giữ inference limits trong BEST; 454 unittest với data root và Ruff lint/format xanh, đã push d63aa4b. Watchdog giữ 30 giây.
## Kế tiếp
Chuẩn bị hai continuation mới, preflight bốn bố cục, kiểm terminal/quota/tài khoản không có job khác rồi push private acc2/acc4; main resume acc5 khi hết phiên.
Ước tính nhanh: 131×149,370/3600=5,435 giờ; chính: 307×178,685/3600=15,238 giờ trên hai T4, chưa gồm setup/eval/I/O. Đã xong 5 update mỗi nhánh; giờ GPU thiết bị là gấp đôi, quota lấy từ API.
Adapter được heldout chọn: CPU merge, MLX4, đếm tensor, FT1 state; Mac rảnh đo ASR-only audio, LLM-only gold/audio, FT1 audio theo gate. BEST chưa đổi.
B MLX chờ reservation released; B2 sau B; E5a rồi E13 sau ưu tiên fine-tune. Không chạy lại R1/T009.
BEST đổi đủ gate thì tự tạo tối đa hai public/ngày; Kaggle chỉ khi đúng config/GPU qua 152 dev-A, còn lại Mac snapshot/smoke5/full. Không sử dụng bốn file Kaggle submission chưa tracked khi chưa kiểm gate mới.
## Kaggle
Quota đọc 00:24: acc2 dùng1,30h/còn28,70h; acc4 dùng0,41h/còn29,59h. Acc1 lúc00:08 dùng5,13h; acc3 lúc00:15 dùng0,73h; acc5 dùng0,98h là số cũ, cần kiểm trước dùng.
Mọi notebook/dataset private; link và danh tính chỉ ở metadata local ngoài Git. Token chỉ đọc từ access_token theo kaggle/accounts.local.json; CLI từ ~/.kaggle-venv/bin/kaggle.
## Ngân sách
Dev-B 2/6, validation 0/2; không dùng thêm. Tensor logic hiện tại 5.321.691.648; gồm phụ lượng tử 5.471.715.840; FT1 phải đếm lại.
## Reservation của phiên submission
pub-l5-01 active; model-research-asr released; hai llm-backup waiting. Giữ nguyên mọi metadata/reservation của phiên khác.
## Đã bỏ qua vì bị cấm
Không MPS job mới khi reservation active; CPU ASR là ngoại lệ được người dùng cho phép. Không browser, helper, lịch mới, public Kaggle, portal, Drive, trả phí hoặc merge main.
## Việc người dùng làm
Mở Share cho notebook/dataset mới, thêm group Zalo AI Challenge 2026 quyền xem; giữ private. Link các smoke đã gửi chat; continuation chưa push, sẽ gửi link ngay khi push.
Chưa có bundle CUDA cuối đã kiểm; mốc freeze 16/11 chưa xác minh. Người dùng tự upload submission đã PASS khi có.
