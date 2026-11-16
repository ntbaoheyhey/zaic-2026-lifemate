# Kết quả latency v8 P — 04/11/2026

Chưa chọn thêm biến thể latency nào. BEST vẫn là C1+L3+E5+L5+ASR2 FP16 với LLM gốc. Các số dưới đây dùng cùng152 mẫu dev-A audio, T4×2, FP16, model và runtime đã kiểm provenance; không phải điểm chính thức của grader.

| Cấu hình | Điểm | Delta so control | CI95 so cặp | Timeout | P95 (giây) | Mẫu0call | Quyết định |
| --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| Control | 22,730263 | — | — | 10 | 30,267403 | 11 | Giữ BEST; chưa qua cổng timeout≤3 |
| FLA convolution | 22,072368 | −0,657895 | [−1,973684;0] | 12 | 30,282380 | 11 | Loại: không tăng tốc |
| Hạn mềm24 giây | 21,181078 | −1,549185 | [−4,786263;+1,579456] | 0 | 24,059263 | 13 | Loại: điểm giảm và CI95 không đạt |
| FLA + hạn mềm dự báo27,5 giây | 20,737782 | −1,992481 | [−4,781172;+0,532581] | 0 | 27,454426 | 13 | Loại: điểm giảm và CI95 không đạt |

Bản27,5 đã chạy đủ152,0lỗi; giảm10timeout và2,812977giây P95 nhưng mất1,992481điểm nên bị loại, không đổi BEST. Bản24 đã chạy hết như người dùng yêu cầu. Giảm10timeout và6,208140giây P95 không bù được mức giảm điểm. Các lần chạy trên đều0lỗi thực thi; mỗi run chỉ có một dòng journal. Không dùng số smoke để chọn BEST.

Bản27,5 giữ đủ256 token cho bước còn kịp, dự báo bước kế bằng thời gian thực đo trong mẫu và trừ phần prefill lạnh đã được cache. Bước đã sinh hoàn chỉnh có tối đa2giây để thực thi, giữ0,5giây ghi kết quả trước watchdog30. Dừng sớm vẫn trả các call đã thực thi hợp lệ. Cấu hình mặc định không bật hạn mềm.

Điều kiện giữ hạn mềm: mean delta≥0, CI95lower>−1, đồng thời timeout giảm≥3 hoặc P95 giảm≥2giây, cộng các guard empty/timeout và0lỗi. Cổng timeout≤3/152 được báo riêng. Theo người dùng, grader dùng A30 nhanh hơn T4; hạn mềm chủ yếu là lưới an toàn, không được ăn vào điểm. Chưa đo A30 và không suy tốc độ hay điểm A30 từ số T4.

vLLM0.25.0 đã cài wheel và kiểm đúng runtime/checkpoint/tensor, nhưng khởi động vượt90giây trên T4×2 FP16 nên bị loại. Chưa có generation hoặc số latency/chất lượng từ engine này. Các bản SGLang đã khảo sát không khớp runtime control; xem [báo cáo engine](v8-p-engine-compatibility.md).

Nguồn: [FLA152](v8-p-flaconv-a152-01-summary.json), [soft24 full152](v8-p-soft24-a152-01-summary.json), [FLA+soft27,5](v8-p-fla-soft275-a152-01-summary.json), [probe vLLM02](v8-p-vllm-probe-02-summary.json), [HANDOFF](HANDOFF.md). Các prediction/trace gốc chỉ ở outputs local, không đưa lên Git.
