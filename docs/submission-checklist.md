# LifeMate — checklist trước khi nộp

Trạng thái 03/11/2026: chưa có ứng viên nộp đã xác minh. C1+L3 là best làm việc;
bundle audio private đã chuẩn bị, nhưng chưa chạy CUDA hoặc validation. Báo cáo
hiện hành ở [autopilot-report](../research/lifemate/autopilot-report.md).

1. **Đối chiếu quy cách BTC.** Kiểm [portal LifeMate](https://challenge.zalo.ai/portal/lifemate)
   và Docker guideline chính thức: base image, entrypoint, thư mục input/output,
   giới hạn tài nguyên, cách tính 30 giây, định dạng prediction và scorer. Đã đọc tab Rule/Submission Guidance ngày 03/11: chấm trên một NVIDIA A30,
   Xeon Gold 6442Y 16 core, RAM 64 GB; output `result/submission.jsonl`. Đầu vào
   trỏ `LIFEMATE_DATA_ROOT` đúng mount BTC. JSONL có `id`, `tool_calls`, `state_hash`.
   Docker/entrypoint vẫn chưa được chạy xác minh. Nếu tài liệu cần tài khoản, người dùng tải bản BTC để đối chiếu.
2. **Chạy CUDA thật.** Acc1 đo gold latency/parity; acc5 chạy audio từ đầu đến cuối
   theo [README acc5](../kaggle/jobs/audio-c1l3-v4-01/README.md), dùng dataset-04.
   Chỉ free quota được cấp; dataset/notebook/output private. Ghi GPU, dtype, P50/P95,
   timeout, peak memory, watchdog và actual calls; giữ model load/reload riêng.
3. **Chốt training/adapter.** Acc2/acc3 train HF gốc nếu có tài nguyên; hai bản chỉ
   khác LR và phải cùng GPU/dtype. T7 chấm gold rồi audio với cấu hình không adapter,
   giữ guard `ask_plus_action`, rare, empty, timeout và tham số thật. Dev-B audio
   chỉ dùng khi đủ điều kiện, reserve state/journal trước chạy; tối đa ba lần chỉnh.
4. **Đủ cổng và giới hạn.** LLM <5B, tổng ASR+LLM+adapter <6B bằng tensor thật.
   CUDA P95 ≤25 giây, timeout ≤2%, watchdog cứng 30 giây. Offline sau setup, không API
   inference ngoài; một ToolEnv/mẫu và giữ mọi call đã thực thi. Không dùng số M3,
   smoke, unit test hoặc metadata audit để tuyên bố qua CUDA/quality.
5. **Validation đúng ngân sách.** Hiện dev-B 2/6, validation 0/2 và vẫn khóa.
   Chỉ mở T10 sau số CUDA của ứng viên: tối đa hai ứng viên, mỗi ứng viên một lần
   audio. Ghi reservation/journal trước chạy; không chỉnh cấu hình hoặc chạy lại
   sau khi xem kết quả. Historical charges giữ nguyên.
6. **Đóng gói bản đã chốt.** Tạo bundle mới khi best thay đổi, không ghi đè output cũ.
   Khóa source, model revision, adapter, dependency và hash; kiểm release/licence.
   Không đóng gói gold transcript, label/final_state hoặc hidden environment vào
   agent input. Initial state chỉ runtime ToolEnv đọc. Không commit data/audio/weights/
   raw trace hoặc secret; credential ngoài repo. Kaggle chỉ chứa train đã lọc/dev-A.
7. **Kiểm artifact nộp theo BTC.** Chạy container/entrypoint thật trên dữ liệu được
   phép, validate đủ ID, schema và actual calls. Kiểm timeout không làm mất call;
   trường hợp state chưa xác định phải giải quyết theo quy cách BTC, không tự bịa
   state hash. Chạy scorer BTC nếu được cung cấp. Cập nhật báo cáo, checklist và
   draft PR #7; test và Ruff phải xanh trên HEAD đã push.
8. **Người dùng nộp portal.** Xác nhận đúng ứng viên đã khóa và artifact đã kiểm,
   rồi người dùng tự upload/nộp theo luật hiện hành. Hướng dẫn công khai nêu tối đa 5 result submissions/ngày, tối đa 2 solution submissions
   và chỉ chấm bản solution cuối; Docker cần checksum cùng link Drive do người dùng
   chia sẻ cho BTC. Chưa upload hoặc thay quyền chia sẻ bất kỳ artifact nào.
   Agent không nộp portal, không
   merge, force-push hoặc chi tiền. Không coi một job Kaggle chạy xong là đã nộp bài.

Các bước CUDA, adapter/G4, validation, Docker/entrypoint BTC và portal validation
ở trên chưa được đánh dấu hoàn tất. Lịch phát triển v4 không có hạn ngày tự đặt;
mốc thi nếu cần phải đối chiếu thông báo BTC hiện hành.
