# LifeMate — checklist trước khi nộp

Trạng thái 04/11/2026, v7 ba phiên A/B/C: chưa có bundle solution đã xác minh.
Best nguồn đã đổi sang C1+L3+E5+L5+ASR2, min-generation-seconds=3; ASR2 chưa
qua cổng CUDA152. Trên BEST cũ C1+L3+E5+L5, C2 exact-cache đã đo đủ
152 dev-A audio trên T4/FP16 có 12 timeout và 0 lỗi thực thi; chưa qua cổng.
Số so với Mac chỉ là lịch sử. Smoke ASR2 có 3 timeout/20, 0 lỗi thực thi,
chưa đạt smoke và chưa chứng minh chất lượng152. A đang xử lý đúng một trial
private634 đã được người dùng cho phép bỏ gate, giữ watchdog30. Báo cáo hiện hành ở
[autopilot-report](../research/lifemate/autopilot-report.md). Deploy theo
[follow-up Kaggle-only](../research/lifemate/codex-v7-C-kaggle-only.md); A giữ BEST theo
[prompt v7 A](../research/lifemate/codex-v7-A.md). C chưa khuyến nghị Docker nào.

1. **Đối chiếu quy cách BTC.** Kiểm [portal LifeMate](https://challenge.zalo.ai/portal/lifemate)
   và Docker guideline chính thức: base image, entrypoint, thư mục input/output,
   giới hạn tài nguyên, cách tính 30 giây, định dạng prediction và scorer. Đã đọc tab Rule/Submission Guidance ngày 03/11: chấm trên một NVIDIA A30,
   Xeon Gold 6442Y 16 core, RAM 64 GB; output `result/submission.jsonl`. Đầu vào
   trỏ `LIFEMATE_DATA_ROOT` đúng mount BTC. JSONL có `id`, `tool_calls`, `state_hash`.
   Image runtime linux/amd64 đã kiểm offline và CPU structural-smoke2 đã qua;
   phép kiểm này không load model. Chưa có Docker solution qua đủ CUDA152 bằng
   entrypoint cuối. Nếu tài liệu cần tài khoản, người dùng tải bản BTC để đối chiếu.
2. **Chạy CUDA thật.** C dùng acc3 smoke, public và kiểm Docker; A dùng acc1 đánh giá
   đủ152 dev-A. C tái dùng bằng chứng của A, không chạy trùng. B dùng acc2/acc4/acc5
   cho training và gộp model; chỉ mượn khi có dòng nhường hợp lệ trong accounts.json.
   Mọi notebook qua CPU preflight bốn bố cục, rồi smoke GPU riêng tối đa 15 phút.
   Chỉ free quota được cấp; dataset/notebook/output private. Ghi GPU, dtype, P50/P95,
   timeout, peak memory, watchdog và actual calls; giữ model load/reload riêng.
3. **Chốt training/adapter.** Hai pipeline cùng LR 1e-4, runtime theo số đo,
   cùng GPU/dtype/version khi resume. Chấm gold rồi audio với cấu hình không adapter,
   giữ guard `ask_plus_action`, rare, empty, timeout và tham số thật. Dev-B audio
   do phiên A quản lý (2/6); điều kiện đo cặp và chốt ứng viên theo prompt v7 A.
4. **Đủ cổng và giới hạn.** LLM <5B, tổng ASR+LLM+adapter <6B bằng tensor thật.
   Cổng CUDA mới: đủ152 dev-A audio, timeout≤3/152, không lỗi thực thi; so với
   tham chiếu Kaggle của A cùng cấu hình, T4, dtype, runtime và pip freeze,
   điểm tính cả timeout không thấp hơn quá1 điểm. Không dùng số Mac để cấp gate.
   Reporter nhận --reference-results và --reference-deployment-run; để tiếp nhận
   chính run152 đã đo của A, trỏ cả hai cặp tham số vào cùng run đó, không chạy model.
   Reporter kiểm source/model/input/runtime trước khi quyết định; thiếu tham chiếu
   hoặc chỉ có smoke thì gate vẫn đóng. Ghi P50/P95, peak memory, GPU và dtype;
   watchdog cứng 30 giây. Offline sau setup, không API
   inference ngoài; một ToolEnv/mẫu và giữ mọi call đã thực thi. Không dùng số M3,
   smoke, unit test hoặc metadata audit để tuyên bố qua CUDA/quality.
5. **Validation đúng ngân sách.** A quản lý dev-B và validation; C không chạy.
   A chỉ chốt tối đa hai ứng viên sau khi B hết training và A đã đo adapter.
   Sau validation không chỉnh cấu hình. C đọc `final_candidate: true` trong
   `outputs/BEST.json`; mọi historical charge giữ nguyên.
6. **Đóng gói bản đã chốt.** Tạo bundle mới khi best thay đổi, không ghi đè output cũ.
   Khóa source, model revision, adapter, dependency và hash; kiểm release/licence.
   Không đóng gói gold transcript, label/final_state hoặc hidden environment vào
   agent input. Gold dev-A được phép ở dataset private chỉ cho phép đo gold riêng.
   Initial state chỉ runtime ToolEnv đọc. Không commit data/audio/weights/
   raw trace hoặc secret; credential ngoài repo. Kaggle chỉ chứa dữ liệu được phép theo v7 C.
   Public input/audio/environment không nhãn chạy sau gate Kaggle152 đúng cấu hình.
   Ngoại lệ người dùng cho phép chỉ áp dụng v7-a-pub-asr2-trial-01; không mở gate
   cho bản khác hoặc Docker và không chuyển inference về Mac.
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
   Agent không nộp portal, không merge main, force-push hoặc chi tiền.
   A merge nhánh Deploy vào draft PR #7. Không coi một job Kaggle chạy xong là đã nộp bài.

Các bước CUDA, adapter/G4, validation, Docker/entrypoint BTC và portal validation
ở trên chưa được đánh dấu hoàn tất. Lịch phát triển v4 không có hạn ngày tự đặt;
mốc thi nếu cần phải đối chiếu thông báo BTC hiện hành.

K10 chỉ được mở sau K7 và khi người dùng nhắn đúng `train full`. Mặc định chọn
`final-dev` đã đo. Nếu K10 được kích hoạt, giữ thêm `final-full` riêng và ghi rõ
bản đó dùng thêm dữ liệu nhưng không còn phép đo chất lượng độc lập.
