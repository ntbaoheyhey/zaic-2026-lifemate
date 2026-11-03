# HANDOFF v6 — 2026-11-04 01:55 VN, commit nền e738a1d
## Đang làm
Hai continuation LLM RUNNING qua CLI: acc4 lúc 01:53:25, acc2 lúc 01:54:21 ngày 04/11; chưa có update mới hoặc adapter được heldout chọn. Sau khi submission trả Mac, ưu tiên gate ASR MLX và ASR-only audio, không chờ LLM.
Acc2: v6-ft-fast-epoch-01 cap6144, gửi 00:32:48, kiểm tiếp từ 02:04:21. Acc4: v6-ft-main-epoch-01 cap8072, gửi 00:32:56, kiểm tiếp từ 02:03:25 VN. Không push lại.
Cả hai resume checkpoint-000005 đã kiểm hash; LR 1e-4, FLA 0.6.0, hai T4/FP16, giới hạn phiên 39.600 giây; preflight bốn bố cục PASS. Checkpoint mỗi 5 update, heldout mỗi 50, dừng sau 3 lần không cải thiện.
Mac vẫn chạy pub-l5-01: PID 20543/20544, start 03/11 23:06:27, đã đối chiếu command/start time lúc 01:49; launch_job.py → outputs/submissions/source-02/runner.py infer --split public_test. Log outputs/logs/pub-l5-01-worker.log; ETA cũ 02:45:46, chưa tính lại.
PID 25559 đã xác minh cwd thuộc repo khác, không phải job LifeMate; bỏ qua. Hai notebook CUDA đã hoàn tất, kết quả đã tải và chấm; không còn tiến trình preflight đang chạy.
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
D convolution v6-cuda-conv-s2-01: CANCEL_ACKNOWLEDGED; build causal-conv1d vượt budget 900 giây, chưa inference. Dòng journal đã commit trong 7f5969b.
D đã chấm và journal: acc1 v6-cuda-conv-s2-02 ERROR sau đo 2/2 timeout, P95 30,278 giây; acc3 v6-cuda-cache-s20-01 COMPLETE, 9/20 timeout, P95 30,285 giây, 20/20 mẫu không call, proxy 0 so Mac cùng ID 15. Không đạt cổng CUDA/public.
Log outputs/logs/v6-merged-cuda-tests-02.log: 457 unittest PASS với LIFEMATE_DATA_ROOT; Ruff lint/format PASS (308 file). ASR FP16 kiểm lại hash/pin và 782.426.112 tensor elements; hồ sơ export trước đó xác minh 196 lớp. Gate MLX vẫn chưa đo.
Commit 66bc9d8 đã push: scripts/cuda_audio.py, scripts/prepare_submission_package.py và hai test; xác minh FP16 đã gộp, giữ run.json khi đóng gói; kèm hai notebook CUDA và metadata ẩn danh tính.
Còn untracked và chưa dùng: scripts/kaggle_submission_entrypoint.py, scripts/kaggle_submission_job.py, scripts/prepare_kaggle_submission.py, tests/test_kaggle_submission.py; cần rà cổng CUDA và smoke5 trước public.
D mới: acc3 v6-cuda-eos-s2-01 đã push private lúc 01:54:53, budget 900 giây, preflight bốn bố cục PASS, dataset ready. SUBMITTED, chưa xác nhận RUNNING; kiểm từ 02:04:53. Chỉ sau smoke ổn mới chạy 20 rồi xét đủ 152; BEST chưa đổi.
## Kế tiếp
Đọc AGENTS, HANDOFF, state, BEST; kiểm PID/command/start time. Kiểm acc4 từ 02:03:25, acc2 từ 02:04:21; status cách ít nhất 10 phút. Tải terminal, kiểm hash và journal đúng một dòng mỗi model run.
CUDA có lỗi EOS model/tokenizer khác nhau, 26/33 lượt sinh bị suffix thừa. Sửa generate/decode dùng hợp EOS; 457 unittest, 2 torch request test và Ruff PASS. Commit e738a1d đã push; PR #7 và báo cáo đã cập nhật. Không nới parser/prompt/watchdog.
Ước tính một epoch nhanh: 131×149,370/3600=5,435 giờ; chính: 307×178,685/3600=15,238 giờ; đã xong 5 update mỗi nhánh. Chưa gồm setup/eval/I/O; giờ GPU thiết bị gấp đôi, quota lấy từ API. Main cần resume acc5 sau phiên acc4, cùng GPU/dtype/version/hash.
Có adapter được heldout chọn: CPU merge kiểm từng lớp, MLX4, đếm tensor và ghi FT1 vào state; chưa đổi BEST. Mac rảnh: gate ASR MLX, ASR-only audio, LLM-only gold rồi audio, FT1 audio trên cùng 152 dev-A; tổ hợp qua gate thì gói FP16 cho D ngay.
B MLX còn chờ mọi reservation active released; B2 sau B; E5a rồi E13 sau ưu tiên fine-tune. Không chạy lại R1/T009. Giữ queue và metadata của phiên khác.
BEST đổi đủ gate thì tự tạo tối đa hai public/ngày; Kaggle chỉ khi đúng config/GPU qua 152 dev-A, timeout ≤3/152 và điểm không kém Mac quá 1 điểm; còn lại Mac snapshot/smoke5/full. Không sửa output/reservation của phiên submission đang chạy.
## Kaggle
Kiểm quota khóa bổ sung do người dùng cung cấp lúc 01:52:41 VN ngày 04/11: GPU đã dùng 0,00/30h, còn 30,00h; TPU còn 20,00h; reset 07/11 lúc 07:00 VN. Không lưu key, không thêm tài khoản hay gửi job.
Quota CLI 01:49 VN: acc1 dùng 5,96h/còn 24,04h; acc2 2,58h/27,42h; acc3 1,30h/28,70h; acc4 1,69h/28,31h; acc5 0,98h/29,02h. Reset 07/11 07:00 VN; số acc2/acc4 tiếp tục giảm khi train.
Acc2/acc4 RUNNING continuation; acc3 SUBMITTED smoke EOS mới; acc1 terminal, acc5 để resume main. Mỗi tài khoản một GPU job; còn dưới 3 giờ không gửi job dài.
Mọi notebook/dataset private; link/danh tính chỉ ở metadata local ngoài Git. Token đọc từ access_token theo kaggle/accounts.local.json; CLI chỉ dùng ~/.kaggle-venv/bin/kaggle.
## Ngân sách
Dev-B 2/6, validation 0/2; không dùng thêm. Tensor logic hiện tại 5.321.691.648; gồm phụ lượng tử 5.471.715.840; FT1 phải đếm lại, LLM <5B và tổng <6B.
## Reservation của phiên submission
pub-l5-01 released (04/11 02:03 VN); model-research-asr released; hai llm-backup waiting. Không khởi chạy model MPS mới khi có reservation active; giữ nguyên reservation và metadata của phiên khác.
pub-l5-01 đã xong: validator PASS 634/634, 5 timeout, 149 mẫu 0 call, 0 điền bổ sung; suất Mac của phiên submission đã giải phóng. File và summary ở outputs/submissions/pub-l5-01/.
Điểm public pub-l5-01 người dùng báo: 18.87000, SLM, nộp 04/11 lúc 02:08:29 VN; +0,01000 so pub-c1-01. Chỉ ghi nhận, không tuning public.

## Đã bỏ qua vì bị cấm
Không MPS job mới khi reservation active; CPU ASR là ngoại lệ đã cho phép và đã xong. Không browser, helper, public Kaggle, portal, Drive, trả phí hoặc merge main. Không tạo lịch mới.
## Việc người dùng làm
Mở Share cho acc3 v6-cuda-eos-s2-01 và dataset lifemate-v6-cuda-eos-s2-01, thêm group Zalo AI Challenge 2026 quyền xem, giữ private; link đã gửi chat. Không chờ chia sẻ để chạy.
Mở Share cho notebook/dataset private của acc2 v6-ft-fast-epoch-01 và acc4 v6-ft-main-epoch-01, thêm group Zalo AI Challenge 2026 quyền xem. Link nằm trong outputs/kaggle/<job>/kernel/kernel-metadata.json và metadata dataset; không đưa danh tính vào Git.
Mở Share thêm cho acc1 v6-cuda-conv-s2-02 và acc3 v6-cuda-cache-s20-01, quyền xem group Zalo AI Challenge 2026; giữ private. Link notebook/dataset chỉ gửi chat hoặc đọc metadata local, không commit danh tính.
Chưa có bundle CUDA cuối đã kiểm; mốc freeze 16/11 chưa xác minh. Người dùng tự upload submission đã PASS khi có.
