# HANDOFF v6 — 2026-11-04T02:16:35+07:00, commit nền 1cf3ec9
## Đang làm
ĐÃ TẠM DỪNG theo yêu cầu người dùng: “dừng lại lưu handoff”, chờ người dùng tự tối ưu và gửi prompt mới. State user_paused=true; không tự resume, kiểm Kaggle, tải kết quả, push notebook hoặc chạy job mới.
Lịch LifeMate v6 mỗi giờ đã PAUSED. Chỉ tiếp tục khi người dùng có chỉ thị mới; không tạo lịch khác.
Mac không còn job model của phiên này. ASR agent smoke đã kết thúc 02:15:17 ngày 04/11, exit 0; không chạy full agent audio.
Kaggle đã gửi từ trước, chưa huỷ: acc2 v6-ft-fast-epoch-01 và acc4 v6-ft-main-epoch-01. CLI gần nhất 02:07:54/02:07:53 xác nhận RUNNING; chưa kiểm lại sau lệnh dừng, không khẳng định tiến trình hiện tại.
Hai continuation resume checkpoint-000005 đã kiểm hash; LR 1e-4, FLA 0.6.0, 2 T4/FP16, checkpoint mỗi 5 update, heldout mỗi 50, dừng sau 3 lần không cải thiện; budget mỗi phiên 39.600 giây.
## BEST
C1+L3+E5+L5, chưa thay đổi: gold 32,425856, audio 14,818296; timeout 1/152, P95 28,0554 giây. Qwen3.5-4B MLX4 + Qwen3-ASR MLX8; chưa giữ fine-tune.
## Đã xong
A đã merge nhánh CUDA; giữ nguyên worktree và lịch sử CUDA, không dùng lại phiên riêng.
ASR đã train xong 396 update/1 epoch, heldout loss 0,739245→0,516233; FP16 gộp kiểm 196 lớp ở models/p2-asr-ft-396-fp16-v5-02. Không train lại.
B CPU đủ 152 mẫu/534 audio: CER 14,0972%, WER 23,2403%, tên/chuỗi 15/26, số 14/17; control CER 20,6708%, tên 11/26. P95 CPU không thay gate MLX.
B đã chuyển BF16 và MLX8, kiểm hash và 782.426.112 tham số ASR; tổng thận trọng MLX8 cùng LLM 5.471.715.840. Artifact models/v6-asr-ft-bf16-01 và models/v6-asr-ft-8bit-01; provenance outputs/v6-asr-ft-convert-<precision>-01/run.json.
B MLX8 đủ 152 dev-A/534 audio đã PASS bộ lọc: CER 14,0752% so control 20,6708% (giảm 6,5956 điểm phần trăm), WER 23,3189%, tên/chuỗi 15/26 so 11/26, số 14/17; P95 1,9093 so 1,7761 giây. Summary outputs/v6-asr-ft-8bit-dev-a-01/summary.json.
B ASR-only agent audio smoke 2 mẫu đã xong: 0 timeout, 0 lỗi, max 17,7874 giây; provenance outputs/v6-asr-ft-agent-smoke2-01.run.json. Chưa chạy agent audio đủ 152, chưa kết luận tăng điểm hoặc đổi BEST.
C smoke nhanh: 1.044 train/48 heldout, median ổn định 149,370 giây/update. Smoke chính: 2.450 train/91 heldout, median 178,685 giây/update. Mỗi smoke 5 update hữu hạn; chưa có checkpoint được heldout chọn từ continuation.
C6 exporter CPU và converter MLX4 có test; chưa gộp LLM thật. FT1 chưa đánh giá, chưa đổi BEST.
D cũ: warmup/cache smoke đều 1/2 timeout; convolution 2/2 timeout; cache20 có 9/20 timeout, 20/20 mẫu không call, proxy 0. Đã journal; không lặp lại cấu hình lỗi.
D EOS mới v6-cuda-eos-s2-01 COMPLETE: 0/2 timeout, 0 lỗi, 0 mẫu không call; P95 16,8046 giây, peak 10,4574 GiB, proxy 50 bằng Mac cùng 2 ID. State hash/pin/source đã kiểm; chỉ PASS vận hành, chưa là cổng CUDA 152.
457 unittest PASS với LIFEMATE_DATA_ROOT: outputs/logs/v6-asr-eos20-tests-01.log; Ruff lint và format PASS 311 file. Không sửa source đang dùng bởi job.
Các conversion ASR, smoke ASR, full ASR, smoke agent và EOS2 đều đã có đúng một dòng journal mỗi run.
## Kế tiếp
Chờ prompt mới. Sau khi được resume: đọc AGENTS/HANDOFF/state/BEST, kiểm PID/command/start time và reservation; kiểm acc2/acc4 đúng CLI/token trước khi quyết định tải hoặc resume.
Bước Mac ưu tiên đã sẵn sàng: BEST chỉ đổi ASR sang models/v6-asr-ft-8bit-01, agent audio đủ 152 dev-A, flags/bank/LLM giữ đúng BEST. Dùng output mới; smoke đã PASS, không lặp lại vì log.
Có adapter LLM: CPU merge kiểm từng lớp, MLX4 và đếm tensor; ghi FT1 vào state rồi đo LLM-only gold/audio và FT1 audio cùng 152 ID. Chọn theo v6 mục 2; tổ hợp qua gate thì gói FP16 cho D.
D EOS20 mới PREPARED, CHƯA PUSH: kaggle/jobs/v6-cuda-eos-s20-01/ còn untracked, bản local ở outputs/kaggle/v6-cuda-eos-s20-01/kernel/. Preflight bốn bố cục PASS; dùng nguyên dataset/source snapshot EOS2, chỉ đổi số mẫu 2→20. Khi resume phải commit notebook trước push; không gọi Kaggle trong lúc pause.
Ước tính từ smoke: epoch nhanh 5,435 giờ, chính 15,238 giờ, chưa setup/eval/I/O. Main dự kiến resume acc5 sau acc4 với cùng GPU/dtype/version/hash; chưa phải ETA mới đã xác minh.
B2 sau B khi Mac rảnh; E5a rồi E13 sau ưu tiên fine-tune. Phân tích lỗi chỉ train/dev-A; không tuning public hoặc chạy lại R1/T009.
Còn untracked từ trước: scripts/kaggle_submission_entrypoint.py, scripts/kaggle_submission_job.py, scripts/prepare_kaggle_submission.py, tests/test_kaggle_submission.py. Không sửa hoặc commit các file này trong lượt dừng.
## Kaggle
Quota gần nhất acc3 lúc 02:07 còn 28,54/30 giờ; các tài khoản khác xem accounts trong state. Chưa kiểm lại quota sau lệnh dừng; acc2/acc4 tiếp tục tiêu quota nếu vẫn train.
Acc1 terminal theo kiểm trước; acc3 EOS2 terminal và EOS20 chưa gửi; acc5 dành resume main. Mỗi tài khoản một GPU job; không gửi job dài khi còn dưới 3 giờ.
Notebook/dataset luôn private; link/danh tính chỉ ở metadata local ngoài Git. Status cách ít nhất 10 phút, không browser.
## Ngân sách
Dev-B 2/6, validation 0/2, không dùng thêm. Tensor logic hiện tại 5.321.691.648; gồm phụ lượng tử 5.471.715.840; FT1 phải đếm lại, LLM dưới 5B, tổng dưới 6B.
## Reservation của phiên submission
pub-l5-01 và model-research-asr released; hai llm-backup waiting. Giữ nguyên metadata của phiên khác; bất kỳ reservation active mới nào đều chặn job Mac mới khi resume.
pub-l5-01 PASS 634/634, 5 timeout, 149 mẫu không call, không điền bổ sung; output thuộc phiên submission. Điểm public người dùng báo 18,87000, +0,01000 so pub-c1-01; chỉ ghi tổng thể.
## Đã bỏ qua vì bị cấm
Không helper, browser, public Kaggle, portal, Drive, chi tiền, merge main hoặc lịch mới. Không chỉnh theo từng mẫu public; không dùng validation để dò cấu hình. Không khởi chạy tiếp sau lệnh pause.
## Việc người dùng làm
Gửi prompt mới khi muốn tiếp tục. Hai LLM Kaggle đã gửi chưa bị huỷ; lần kiểm gần nhất vẫn RUNNING. Không cần train lại ASR.
Mở Share cho notebook/dataset acc2 v6-ft-fast-epoch-01, acc4 v6-ft-main-epoch-01 và acc3 v6-cuda-eos-s2-01; thêm group Zalo AI Challenge 2026 quyền xem, giữ private. Link đã gửi chat/ở metadata local.
Chưa có bundle CUDA cuối đã kiểm; mốc freeze 16/11 chưa xác minh. Người dùng tự upload submission đã PASS.
