# HANDOFF v6 — 2026-11-04 00:35 VN, commit nền 3ef7d8cb78757a9c74db239e2a2b9b3cc4b7764e
## Đang làm
Người dùng yêu cầu ghi HANDOFF; không yêu cầu dừng job. Hai continuation LLM đã push private thành công, state ghi SUBMITTED; chưa xác nhận RUNNING, chưa có số update mới ngoài checkpoint5 của smoke.
Acc2: v6-ft-fast-epoch-01, cap6144, gửi 04/11 lúc 00:32:48; kiểm status từ 00:42:48 VN. Acc4: v6-ft-main-epoch-01, cap8072, gửi 00:32:56; kiểm từ 00:42:56 VN. Không push lại.
Cả hai resume checkpoint-000005 đã kiểm hash; LR 1e-4, FLA 0.6.0, hai T4/FP16, giới hạn phiên 39.600 giây; preflight bốn bố cục PASS. Checkpoint mỗi 5 update, heldout mỗi 50, dừng sau 3 lần không cải thiện.
Mac vẫn chạy pub-l5-01: PID 20543/20544, start 03/11 23:06:27, đã đối chiếu command lúc 00:35; launch_job.py → outputs/submissions/source-02/runner.py infer --split public_test. Log outputs/logs/pub-l5-01-worker.log; ETA cũ 02:45:46, chưa tính lại.
Process CPU scripts/kaggle/verify_transport.py PID 25559 còn sống, start 03/11 23:23:41; chưa xác minh tiến độ, không tự khởi động bản thứ hai. Tiến trình chuẩn bị CUDA PID 58487/58488 đã kết thúc.
## BEST
C1+L3+E5+L5; gold 32,425856, audio 14,818296; timeout 1/152, P95 28,0554 giây. Qwen3.5-4B MLX4 + Qwen3-ASR MLX8, chưa giữ fine-tune.
## Đã xong
A đã merge nhánh CUDA; giữ nguyên worktree và lịch sử CUDA. Commit gần nhất 3ef7d8c chuẩn bị hai continuation; cfd0240 ghi hai smoke LLM và CUDA cache; d63aa4b giữ inference limits trong package.
ASR đã fine-tune 396 update/1 epoch, heldout loss 0,739245→0,516233; FP16 gộp kiểm 196 lớp ở models/p2-asr-ft-396-fp16-v5-02. Không train lại.
B CPU đủ 152 mẫu/534 audio: CER 14,0972%, WER 23,2403%, tên/chuỗi 15/26, số 14/17, tiền tệ 2/3; control CER 20,6708%, tên 11/26. P95 CPU 13,9020 giây không thay gate MLX; summary outputs/v6-asr-ft-cpu-152-01/summary.json.
C smoke nhanh: 1.044 train/48 heldout, 5 update hữu hạn; median ổn định 149,370 giây/update, peak 3,998/3,214 GiB. Smoke chính: 2.450 train/91 heldout, 5 update hữu hạn; median 178,685 giây/update, peak 4,452/3,737 GiB.
Hai smoke đã tải đủ, kiểm checkpoint và có một journal row mỗi job; summary ở outputs/kaggle/v6-ft-fast-s5-01/results/lora-smoke/summary.json và outputs/kaggle/v6-ft-main-s5-01/results/lora-smoke/summary.json. Chưa có adapter được heldout chọn; FT1 chưa được đánh giá.
C6 exporter CPU và converter MLX4 đã có test; chưa gộp LLM thật. Base HF local đã kiểm với smoke FLA.
D warmup: 1/2 timeout, P95 30,3389 giây. Cache: 1/2 timeout, P95 30,2661 giây; vẫn trượt latency, chưa qua cổng CUDA/public. Cả hai đã journal.
D convolution v6-cuda-conv-s2-01: CANCEL_ACKNOWLEDGED lúc kiểm 00:29:56; build causal-conv1d vượt budget 900 giây, chưa inference. Dòng journal đã ghi, cần commit cùng HANDOFF.
Hai notebook D mới đã preflight bốn bố cục, state PREPARED, chưa push: acc1 v6-cuda-conv-s2-02 tăng riêng budget setup lên 3.600 giây; acc3 v6-cuda-cache-s20-01 mở rộng cùng snapshot cache lên 20 mẫu, budget 7.200 giây.
Log outputs/logs/v6-merged-cuda-tests-01.log kết thúc 00:31:40: 457 unittest PASS. Ruff lint và format vừa kiểm lại PASS (308 file); đây không phải bằng chứng chất lượng model.
Code chưa commit: scripts/cuda_audio.py, scripts/prepare_submission_package.py và hai test tương ứng; thêm kiểm hash/tensor FP16 đã gộp và giữ run.json khi đóng gói.
Chưa tracked: hai thư mục kaggle/jobs/v6-cuda-conv-s2-02 và v6-cuda-cache-s20-01; scripts/kaggle_submission_entrypoint.py, scripts/kaggle_submission_job.py, scripts/prepare_kaggle_submission.py, tests/test_kaggle_submission.py. Không dùng public pipeline này trước khi rà lại cổng CUDA và smoke5.
## Kế tiếp
Đọc AGENTS, HANDOFF, state, BEST; kiểm PID/command/start time. Từ 00:42:56 kiểm hai continuation qua CLI đúng tài khoản; status cách ít nhất 10 phút. Tải output terminal vào outputs/kaggle/<job>/results, kiểm hash và ghi đúng một journal row khi có kết quả.
Hai notebook CUDA mới chưa được gửi: rà diff, full unittest với LIFEMATE_DATA_ROOT và Ruff trước code commit; kiểm quota và tài khoản không có GPU job khác, rồi mới push private. Cache20 chỉ đo chẩn đoán, chưa chứng minh gate; watchdog vẫn 30 giây.
Ước tính một epoch nhanh: 131×149,370/3600=5,435 giờ; chính: 307×178,685/3600=15,238 giờ; đã xong 5 update mỗi nhánh. Chưa gồm setup/eval/I/O; giờ GPU thiết bị gấp đôi, quota lấy từ API. Main cần resume acc5 sau phiên acc4, cùng GPU/dtype/version/hash.
Có adapter được heldout chọn: CPU merge kiểm từng lớp, MLX4, đếm tensor và ghi FT1 vào state; chưa đổi BEST. Mac rảnh: gate ASR MLX, ASR-only audio, LLM-only gold rồi audio, FT1 audio trên cùng 152 dev-A; tổ hợp qua gate thì gói FP16 cho D ngay.
B MLX còn chờ mọi reservation active released; B2 sau B; E5a rồi E13 sau ưu tiên fine-tune. Không chạy lại R1/T009. Giữ queue và metadata của phiên khác.
BEST đổi đủ gate thì tự tạo tối đa hai public/ngày; Kaggle chỉ khi đúng config/GPU qua 152 dev-A, timeout ≤3/152 và điểm không kém Mac quá 1 điểm; còn lại Mac snapshot/smoke5/full. Không sửa output/reservation của phiên submission đang chạy.
## Kaggle
Acc1 dùng 5,13h/còn 24,87h (00:08); acc2 dùng 1,30h/còn 28,70h (00:24); acc3 dùng 0,73h/còn 29,27h (00:15); acc4 dùng 0,41h/còn 29,59h (00:24); acc5 dùng 0,98h/còn 29,02h (03/11 23:13). Đây là số cũ, kiểm trước khi gửi job mới.
Acc2/acc4 đã SUBMITTED continuation; acc1/acc3 chỉ PREPARED job mới; acc5 để resume main. Mỗi tài khoản một GPU job; còn dưới 3 giờ không gửi job dài.
Mọi notebook/dataset private; link/danh tính chỉ ở metadata local ngoài Git. Token đọc từ access_token theo kaggle/accounts.local.json; CLI chỉ dùng ~/.kaggle-venv/bin/kaggle.
## Ngân sách
Dev-B 2/6, validation 0/2; không dùng thêm. Tensor logic hiện tại 5.321.691.648; gồm phụ lượng tử 5.471.715.840; FT1 phải đếm lại, LLM <5B và tổng <6B.
## Reservation của phiên submission
pub-l5-01 active; model-research-asr released; hai llm-backup waiting. Không khởi chạy model MPS mới khi có reservation active; giữ nguyên reservation và metadata của phiên khác.
## Đã bỏ qua vì bị cấm
Không MPS job mới khi reservation active; CPU ASR là ngoại lệ người dùng cho phép. Không browser, helper, public Kaggle, portal, Drive, trả phí hoặc merge main. Không tạo lịch mới trong lượt ghi HANDOFF này.
## Việc người dùng làm
Mở Share cho notebook/dataset private của acc2 v6-ft-fast-epoch-01 và acc4 v6-ft-main-epoch-01, thêm group Zalo AI Challenge 2026 quyền xem. Link nằm trong outputs/kaggle/<job>/kernel/kernel-metadata.json và metadata dataset; không đưa danh tính vào Git.
Hai notebook CUDA PREPARED chưa cần chia sẻ; sau push nhắn link trong chat, không chờ người dùng Share mới chạy. Chưa có bundle CUDA cuối đã kiểm; mốc freeze 16/11 chưa xác minh. Người dùng tự upload submission đã PASS khi có.
