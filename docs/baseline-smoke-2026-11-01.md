# Lượt chạy baseline đầu tiên — 01/11/2026

Đây là kiểm tra vận hành trên **10 mẫu đầu của dev manifest seed 2026**, dùng transcript gold của train v3.2.0. Không phải public test, validation đầy đủ hoặc kết quả cuộc thi.

## Cấu hình

- Mac M3 Pro 36 GB; Python 3.11; dependency snapshot `requirements/mac-tested.txt`.
- Model `mlx-community/Qwen3-4B-Instruct-2507-4bit`, revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`.
- Greedy decoding, tối đa 256 output token/bước, 10 bước/mẫu, context ≤16.384.
- Deadline phát triển 30 giây/mẫu; checkpoint local, Hub/Transformers offline.
- Model load ghi riêng; chưa có ASR. Raw trace/prediction giữ local trong `outputs/`.

## Kết quả quan sát

| Chỉ số | Bản đầu | Bản sửa parser/prompt và thêm KV cache |
|---|---:|---:|
| Số mẫu | 10 | 10 |
| Proxy score | 6,67/100 | 6,67/100 |
| State match | 2/10 | 3/10 |
| Timeout | 5/10 | 0/10 |
| Latency trung vị | 27,91 giây | 9,74 giây |
| Latency lớn nhất | 36,25 giây | 20,25 giây |
| Call bị runtime từ chối schema | 0 | 0 |

Bản sau có 9 mẫu kết thúc bằng `done`, 1 mẫu chạm giới hạn bước. `done` chỉ là model quyết định dừng, không chứng minh hoàn thành đúng yêu cầu.

Vì parser, cách trình bày yêu cầu và cache cùng thay đổi, đây không phải ablation xác định riêng đóng góp của từng thành phần. Nhóm dev này cũng đã được xem lỗi để sửa parser nên không dùng nó làm đánh giá tổng quát hóa.

## Điều đã biết

- Vòng model → runtime → log/hash → replay evaluator hoạt động thực tế.
- Bản đầu từ chối wrapper một phần tử `tool_calls`; parser nay chấp nhận đúng một call, vẫn từ chối nhiều call để tránh execute batch chưa đọc feedback.
- Cache token prefix trong cùng mẫu giúp giảm công việc prefill; ToolEnv không bị reset và cache được xóa giữa các mẫu.
- Chất lượng hành động còn thấp: đã quan sát nhầm con số/đơn vị, dùng ID không đúng và bỏ bước cần thiết. Có trường hợp hash khớp nhưng tool arguments không khớp, nên state match đơn lẻ dễ gây lạc quan.

## Việc tiếp theo

1. Phân loại lỗi trên dev rộng hơn, gồm nhóm câu đơn giản/đa bước/history, trước khi chọn kỹ thuật cải thiện.
2. Thử cách biểu diễn history và tool results rõ hơn; kiểm tra nguồn ID và việc hoàn thành mọi phần yêu cầu.
3. Đối chiếu proxy scorer với code BTC, nhất là optional arguments và fuzzy matching.
4. Khi agent ổn hơn, ghép ASR trên cùng tập và đo phần chất lượng bị giảm.
5. Đo trên A30, gồm ASR và overhead; bổ sung hard watchdog trước khi xem là Docker nộp bài.

Kết quả này chưa hỗ trợ kết luận model đủ tốt để thi hoặc mọi mẫu đều đạt 30 giây. Mục đích là một điểm xuất phát có log và phép đo để nhóm biết cần sửa gì.
