## Reservation của phiên submission
Yêu cầu MỚI đang có hiệu lực: tạo một submission public từ BEST chốt lúc bắt đầu, chạy MLX trên Mac; đây thay thế hướng Kaggle cũ ở phần trên.
Reservation pub-l5-01 active; không khởi chạy model khác. Reservation model-research-asr waiting thuộc phiên khác, giữ nguyên.
Full đang chạy từ 23:06:27 ngày 03/11: supervisor PID 20543, worker PID 20544; identity/command thật trong state.
Output outputs/submissions/pub-l5-01/predictions.jsonl; log outputs/logs/pub-l5-01-worker.log; supervisor log cùng tiền tố.
Snapshot bất biến outputs/submissions/source-02, code commit 9bd7c5f; BEST C1+L3+E5+L5, không adapter; metadata/hash tại source-02/run.json.
Code điều phối đã commit/push f936014; full 375 unittest và Ruff đạt. Không sửa source snapshot hoặc khởi động lại model đang chạy.
Smoke 5/5 hoàn tất, 0 lỗi/timeout; mean 20,75464 s. Full ETA khoảng 02:46 ngày 04/11, chỉ là ước tính từ 5 mẫu.
Chỉ kiểm tiến độ full mỗi ít nhất 10 phút bằng job_status và tail 5; không đọc nội dung prediction để tuning. Không tự tăng timeout hoặc thay cấu hình.
Khi full xong, chạy outputs/submissions/finalize_l5.py pub-l5-01 với LIFEMATE_DATA_ROOT đã biết; script dùng make_submission/validator, kiểm hash nguồn/model/bank.
description.txt (664 ký tự) và description.vi.txt (572 ký tự) đã có trong thư mục run. Chưa có submission.jsonl/summary full.
Sau validator PASS: thêm bảng public-submissions.md, đúng một journal row full, release reservation bằng atomic update; chỉ cập nhật mục HANDOFF này.
Journal đang có dòng chưa commit của phiên fine-tune; chỉ stage dòng pub-l5-01-smoke của mình, giữ nguyên phần khác. Không commit data/output/trace.
Giao file và mô tả; nhắc Public test data / Based on small models (<6B), so timeout với 37 và 0-call với 149, xin điểm để ghi bảng.
Phiên 1 fine-tune vẫn paused theo yêu cầu riêng; broad user_paused đã được gỡ riêng cho yêu cầu submission hiện tại, không launch CUDA/training.
Chưa compact thật: không có native compaction tool; cần người dùng nhập /compact. Sau nén đọc mục này, compact-handoff.md và kiểm PID trước khi làm.

Chi tiết tiếp tục:
- Nguồn yêu cầu mới được đọc từ file đính kèm; tạo một file duy nhất, không upload portal, không tạo biến thể. Không còn ưu tiên Kaggle cho tác vụ này.
- Dữ liệu qua LIFEMATE_DATA_ROOT. Nơi dữ liệu đã xác định là thư mục Downloads/train+public_test của tài khoản hiện tại; không lưu đường dẫn tuyệt đối vào file.
- Tensor conservative LLM 4.670.665.216; tổng kể cả phụ trợ 5.471.715.840; tổng khai báo 5.597.873.664. Model/bank đầy đủ SHA256 ở snapshot/run.json.
- Full chạy detached với scripts/launch_job.py + detach_job.py. Không đổi .worktrees, cuda-state, journal CUDA, hay file training người khác đang sửa.
- CLI/RunStore hiện cấm public --resume để bảo vệ actual calls. Nếu interrupted: không lén bypass hay chạy lại; giữ outcome và đánh giá provenance theo yêu cầu mới trước khi phục hồi.
- Finalizer là bản thích nghi từ outputs/submissions/finalize.py; chưa thực thi. Chỉ chạy khi meta complete và supervisor kết thúc; không đọc raw public.
- Bốn file Kaggle do lượt trước soạn còn untracked (scripts/kaggle_submission*.py, scripts/prepare_kaggle_submission.py, tests/test_kaggle_submission.py), đã format để Ruff đạt nhưng không cần cho task Mac.
- Có chỉnh CUDA chưa commit từ phiên cũ, cùng training changes của phiên khác; không stage lẫn. tests/test_p2_training_observer.py và p2-llm-fla-smoke-v5-summary.json thuộc phiên khác.
- Scope commit journal: nếu worktree còn dòng của phiên khác, dựng staged blob từ HEAD cộng đúng dòng id pub-l5-01-smoke hoặc full của mình, không stage cả file.
- Chưa cập nhật PR #7 ở task này; sau hoàn tất cập nhật draft nếu cần. Không merge/force-push.
- Native compaction đã xác minh tại 23:09:14 ngày 03/11. Finalizer đã thêm guard frozen config/catalog/selection và actual-call count; 13 test converter/validator/wrapper PASS. Chạy finalizer với PYTHONPATH=outputs/submissions/source-02 để dùng source đóng băng.
