# LifeMate — checklist trước khi nộp

Trạng thái 04/11/2026, v6 một phiên: chưa có bundle solution đã xác minh.
Best nguồn là C1+L3+E5+L5, min-generation-seconds=3. Các smoke CUDA đã chạy nhưng chưa có phép đo chất lượng
đầy đủ hoặc backend được chọn. Báo cáo hiện hành ở
[autopilot-report](../research/lifemate/autopilot-report.md). Chỉ thị hiện hành là
[prompt v6](../research/lifemate/codex-mega-prompt-v6.md), gồm bổ sung mục 6–7.

1. **Đối chiếu quy cách BTC.** Kiểm [portal LifeMate](https://challenge.zalo.ai/portal/lifemate)
   và Docker guideline chính thức: base image, entrypoint, thư mục input/output,
   giới hạn tài nguyên, cách tính 30 giây, định dạng prediction và scorer. Đã đọc tab Rule/Submission Guidance ngày 03/11: chấm trên một NVIDIA A30,
   Xeon Gold 6442Y 16 core, RAM 64 GB; output `result/submission.jsonl`. Đầu vào
   trỏ `LIFEMATE_DATA_ROOT` đúng mount BTC. JSONL có `id`, `tool_calls`, `state_hash`.
   Docker/entrypoint vẫn chưa được chạy xác minh. Nếu tài liệu cần tài khoản, người dùng tải bản BTC để đối chiếu.
2. **Chạy CUDA thật.** Acc1 chọn backend K1, rồi K2 chạy đủ 152 dev-A audio;
   acc2 dành pipeline LLM cap6144, acc4 cap8072 rồi resume acc5; CUDA dùng tài khoản rảnh.
   Mọi notebook qua CPU preflight bốn bố cục, rồi smoke GPU riêng tối đa 15 phút.
   Chỉ free quota được cấp; dataset/notebook/output private. Ghi GPU, dtype, P50/P95,
   timeout, peak memory, watchdog và actual calls; giữ model load/reload riêng.
3. **Chốt training/adapter.** Hai pipeline cùng LR 1e-4, runtime theo số đo,
   cùng GPU/dtype/version khi resume. Chấm gold rồi audio với cấu hình không adapter,
   giữ guard `ask_plus_action`, rare, empty, timeout và tham số thật. Dev-B audio
   do phiên v6 quản lý (2/6); tối đa hai lần chỉnh sau adapter đầu theo prompt v6.
4. **Đủ cổng và giới hạn.** LLM <5B, tổng ASR+LLM+adapter <6B bằng tensor thật.
   CUDA P95 ≤25 giây, timeout ≤2%, watchdog cứng 30 giây. Offline sau setup, không API
   inference ngoài; một ToolEnv/mẫu và giữ mọi call đã thực thi. Không dùng số M3,
   smoke, unit test hoặc metadata audit để tuyên bố qua CUDA/quality.
5. **Validation đúng ngân sách.** Validation 0/2 và vẫn khóa.
   Chỉ mở K7 sau số CUDA của ứng viên: tối đa hai ứng viên, mỗi ứng viên một lần
   audio. Ghi state/journal trước chạy, không tạo reservation riêng; không chỉnh cấu hình hoặc chạy lại
   sau khi xem kết quả. Historical charges giữ nguyên.
6. **Đóng gói bản đã chốt.** Tạo bundle mới khi best thay đổi, không ghi đè output cũ.
   Khóa source, model revision, adapter, dependency và hash; kiểm release/licence.
   Không đóng gói gold transcript, label/final_state hoặc hidden environment vào
   agent input. Gold dev-A được phép ở dataset private chỉ cho phép đo gold riêng.
   Initial state chỉ runtime ToolEnv đọc. Không commit data/audio/weights/
   raw trace hoặc secret; credential ngoài repo. Kaggle chỉ chứa dữ liệu được phép theo v6.
   Public input/audio/environment không nhãn chỉ chạy khi đúng cấu hình/GPU qua đủ
   152 dev-A audio: timeout ≤3/152 và delta so Mac ≥−1 điểm. Chưa qua thì dùng Mac.
7. **Kiểm artifact nộp theo BTC.** Chạy container/entrypoint thật trên dữ liệu được
   phép, validate đủ ID, schema và actual calls. Kiểm timeout không làm mất call;
   trường hợp state chưa xác định phải giải quyết theo quy cách BTC, không tự bịa
   state hash. Chạy scorer BTC nếu được cung cấp. Cập nhật báo cáo, checklist và
   draft PR #7; test và Ruff phải xanh trên HEAD đã push.
8. **Người dùng nộp portal.** Xác nhận đúng ứng viên đã khóa và artifact đã kiểm,
   rồi người dùng tự upload/nộp theo luật hiện hành. Hướng dẫn công khai nêu tối đa 5 result submissions/ngày, tối đa 2 solution submissions
   và chỉ chấm bản solution cuối; Docker cần checksum cùng link Drive do người dùng
   chia sẻ cho BTC. Chưa upload bundle lên Drive hoặc nộp portal. Sharing Kaggle
   phải thêm group Zalo AI Challenge 2026 quyền xem sau mỗi push; mọi resource giữ private.
   Codex gửi link, người dùng mở Share; không browser, không chờ chia sẻ để chạy.
   Agent không nộp portal, không
   merge, force-push hoặc chi tiền. Không coi một job Kaggle chạy xong là đã nộp bài.

Các bước CUDA, adapter/G4, validation, Docker/entrypoint BTC và portal validation
ở trên chưa được đánh dấu hoàn tất. Lịch phát triển v4 không có hạn ngày tự đặt;
mốc thi nếu cần phải đối chiếu thông báo BTC hiện hành.

K10 chỉ được mở sau K7 và khi người dùng nhắn đúng `train full`. Mặc định chọn
`final-dev` đã đo. Nếu K10 được kích hoạt, giữ thêm `final-full` riêng và ghi rõ
bản đó dùng thêm dữ liệu nhưng không còn phép đo chất lượng độc lập.
