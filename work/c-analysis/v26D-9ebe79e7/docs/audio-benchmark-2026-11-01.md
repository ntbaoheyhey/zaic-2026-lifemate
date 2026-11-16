# LifeMate: kết quả chạy đủ 50 dev — 01/11/2026

Đã hoàn tất pipeline audio → ASR → agent → runtime BTC → submission → replay evaluator trên Mac M3 Pro 36 GB. Chất lượng hiện còn thấp; chưa chốt bản Qwen3.5 làm model nộp thi.

## Thiết lập

- Cùng 50 ID đầu của dev manifest seed 2026, dataset v3.2.0; 232 mẫu validation không dùng.
- Baseline: code v0.1, Qwen3-4B-Instruct-2507 MLX 4-bit, transcript gold.
- Candidate: Qwen3.5-4B MLX 4-bit, history theo lượt, reference grounding, xử lý điểm kết thúc và cache context.
- ASR: Qwen3-ASR-0.6B MLX 8-bit, greedy, tiếng Việt; nhận dạng cả audio user trong history.
- Context ≤16.384, tối đa 256 output token/bước, 10 bước/mẫu, deadline phát triển 30 giây.
- Hai lượt candidate gold/audio dùng cùng source snapshot. Baseline so với candidate thay cả model lẫn controller, nên không phải ablation riêng model.
- Model inference offline, một ToolEnv/mẫu; không dùng gold transcript trong lượt audio. Lượt gold chỉ là chẩn đoán trên train.

## Kết quả

| Pipeline | Proxy /100 | State match | Timeout | Median | P95 | Max |
|---|---:|---:|---:|---:|---:|---:|
| Baseline Qwen3-4B, transcript gold | **13,33** | 12/50 | 0/50 | 10,58s | 20,62s | 24,19s |
| Candidate Qwen3.5-4B, transcript gold | **12,00** | 14/50 | 3/50 | 9,22s | 30,02s | 30,03s |
| Candidate Qwen3.5-4B + ASR live | **6,67** | 10/50 | 5/50 | 8,93s | 30,03s | 30,06s |

Điểm proxy ngữ nghĩa và điểm có tính timeout/execution error bằng nhau ở ba lượt này. Không bỏ các mẫu timeout khỏi mẫu số. P95 dùng nearest rank. Median audio thấp hơn gold không chứng minh thêm ASR làm hệ thống nhanh hơn: transcript khác làm model chọn chuỗi hành động khác, có thể dừng sớm hoặc hỏi thiếu thông tin.

ASR nhận dạng đủ **178 audio** gồm lượt cuối và history:

- WER bề mặt: **32,38%**.
- CER bề mặt: **17,96%**.
- Chuẩn hóa NFC/lowercase, bỏ dấu câu, giữ dấu tiếng Việt; chưa quy đổi số viết bằng chữ/chữ số. Đây không phải phép đo riêng độ chính xác tên/số tiền/ngày giờ.

MLX allocator ghi nhận peak **3,312 GiB** cho lượt LLM gold và **4,431 GiB** cho lượt audio. Đây không phải tổng RAM của process/macOS và không dùng để suy ra bộ nhớ fine-tune. Thực nghiệm xác nhận máy hiện tại chạy được pipeline inference này.

## Những gì đã được kiểm chứng

- 28 unit tests và GitHub Actions qua.
- Gold replay sanity trên 50 mẫu đạt 100/100 proxy; đây là kiểm tra evaluator/runtime, không phải điểm model.
- Snapshot cache của model hybrid được kiểm tra trên ví dụ tự tạo: kết quả cached/fresh khớp và có tái sử dụng prefix.
- WAV thật được đọc, transcript dự đoán đưa vào agent, mọi call được ghi lại và hash được replay kiểm tra.
- Không có execution error trong hai lượt candidate; các timeout được ghi riêng.
- Mọi phép so sánh trên cùng tập ID; nguồn chạy được ghi bằng code hashes trong run metadata local.

## Các lỗi còn lại

Trong lượt audio: 35 mẫu bị xếp nhóm wrong state, 8 mẫu call mismatch, 5 timeout và 2 mẫu đạt điểm đầy đủ. Nhóm lỗi loại trừ nhau theo ưu tiên timeout → execution error → wrong state → call mismatch → correct; call mismatch có thể vẫn nhận điểm một phần.

Các lỗi đã quan sát khi đọc dev gồm: bỏ một phần yêu cầu nhiều hành động/người nhận, chọn tham số khác đáp án, ID không có nguồn, chọn tên tool không tồn tại, nhận dạng sai từ/đơn vị và kết thúc chưa đúng lúc. Guard/schema checks giúp chặn hành động không có cơ sở nhưng không tự tạo ra kế hoạch đúng.

## Quyết định sau phép thử

1. Chưa có bằng chứng candidate cải thiện điểm so với baseline; giữ kết quả âm trong báo cáo.
2. Chưa kết luận riêng Qwen3.5 kém hơn: cần so hai LLM trên cùng controller nếu muốn quyết định model bằng ablation.
3. Ưu tiên cải thiện kế hoạch nhiều bước/đối tượng, lựa chọn arguments và hành vi sau tool result. Đánh giá cả state lẫn call F1.
4. Với ASR, phân tích lỗi slot quan trọng và cân nhắc đối chứng hợp lệ; WER hiện tại có cả chênh lệch cách viết số.
5. Chỉ fine-tune khi có tập train trajectory và tiêu chí đánh giá ổn định. Không dùng nhãn dev/public/private làm training target.

## Giới hạn

50 dev đã được dùng để tìm lỗi; số liệu không phải đánh giá tổng quát hóa độc lập. Scorer vẫn là proxy, chưa có code chấm BTC. Chưa chạy NVIDIA/A30, chưa có Docker nộp bài hoặc hard watchdog. Deadline hợp tác có thể vượt 30 giây trong kernel; model load báo riêng và cần đối chiếu cách BTC đo thời gian.

Các lượt thử bị dừng khi phát hiện lỗi cache/controller được giữ local nhưng không gộp vào bảng kết quả. Code/trace của những lượt đó không được trình bày như kết quả hoàn chỉnh.

Thống kê chia sẻ: [benchmark JSON](../research/lifemate/benchmark-dev50-2026-11-01.json). Raw audio, transcript, tool arguments và per-sample trace không được đưa lên GitHub.
