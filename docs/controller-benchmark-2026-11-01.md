# LifeMate: đối chứng controller — 01/11/2026

Giữ controller cũ làm mặc định: hai bản thử nghiệm đạt **6,00 và 2,00/100 proxy audio**, so với **6,67** của control. V3 tăng điểm transcript gold nhưng chưa cải thiện pipeline audio. Thử nghiệm giữ nguyên Qwen3.5-4B MLX 4-bit, checkpoint, backend và proxy scorer; chưa fine-tune hoặc đổi model. Báo cáo trước đó ở [audio-benchmark-2026-11-01.md](audio-benchmark-2026-11-01.md) được giữ nguyên làm mốc đối chiếu.

## Thay đổi được kiểm tra

History được đặt trong khối JSON tham khảo để model bớt sao chép câu trả lời lịch sử hoặc tự sinh `tool_results`. Parser nhận nhiều đề xuất JSON hoàn chỉnh; controller chạy lần lượt các write đã qua kiểm tra. Sau read, thao tác thất bại/no-op hoặc tham số không hợp lệ, controller dừng batch để model dùng kết quả thật cho bước tiếp theo.

Chỉ call đã chạy mới được đưa vào history như hành động đã hoàn thành. Giới hạn số call và deadline được kiểm tra trong từng batch; giữ lại các hành động đã chạy nếu phần còn lại lỗi. Văn bản kết thúc không bị cắt dở được phép tạo kết quả không có call. Các thay đổi này được thử cùng nhau, chưa tách riêng đóng góp của từng thay đổi.

## Thiết lập và phạm vi

- Mac M3 Pro 36 GB; cùng môi trường MLX và checkpoint đã khóa revision.
- Tập chính: 50 ID dev đầu tiên từ split seed 2026; đã dùng để đọc lỗi và chỉnh controller.
- Tập bổ sung: 25 ID dev tiếp theo, chọn trước khi đọc kết quả. Chỉ xem thống kê tổng hợp; chưa dùng trace riêng của tập này để chỉnh controller.
- Cả hai tập lấy từ train, không trùng nhau; 232 mẫu validation vẫn được giữ riêng.
- Transcript gold chỉ dùng để chẩn đoán agent trên train. Lượt audio nhận dạng cả history và yêu cầu cuối, không fallback sang gold.
- Context 16.384, tối đa 256 output token/lượt và 10 lượt/mẫu; bản mới còn giới hạn tổng số call ở 10. Deadline hợp tác 30 giây/mẫu; model load báo riêng.
- Hash nguồn xác nhận chỉ `agent.py` khác giữa control và candidate. Tham số chạy, model và dataset được kiểm tra từ metadata local.

## Transcript gold

| Tập | Controller | Proxy /100 | State match | Timeout | Median | P95 |
|---|---|---:|---:|---:|---:|---:|
| 50 dev | Cũ | 12,00 | 14/50 | 3 | 9,22s | 30,02s |
| 50 dev | v3 | **16,67** | 14/50 | 1 | 9,20s | 23,78s |
| 25 dev bổ sung | Cũ | 8,00 | 6/25 | 4 | 9,79s | 30,04s |
| 25 dev bổ sung | v3 | **14,67** | 7/25 | 0 | 10,49s | 22,40s |

So theo từng mẫu, tập 50 có 3 mẫu tăng điểm, 1 mẫu giảm và 46 mẫu giữ nguyên; tập 25 có 2 mẫu tăng, 0 mẫu giảm và 23 mẫu giữ nguyên. Do số mẫu tạo ra chênh lệch còn ít, đây là tín hiệu phát triển ban đầu, chưa chứng minh hiệu quả trên private test.

Trên tập 50, lỗi kiểm định đầu ra/tham số giảm từ 75 xuống 22 sự kiện, xuất hiện ở 18 → 11 mẫu. Trong đó lỗi JSON/hình dạng đầu ra giảm 58 → 16. Trên tập 25, tổng sự kiện lỗi giảm 31 → 9. Đây là số sự kiện trong trace; một mẫu có thể gặp nhiều lỗi.

State match của tập 50 không tăng: 2 mẫu được sửa trạng thái và 2 mẫu bị giảm. Điểm cao hơn chủ yếu nhờ call F1 tốt hơn ở các mẫu đạt trạng thái đúng. Vì vậy không thể xem việc parser chạy được là đã giải quyết chất lượng lập kế hoạch.

## Audio đầy đủ trên cùng 50 dev

| Controller | Proxy /100 | State match | Timeout | Median | P95 | Max |
|---|---:|---:|---:|---:|---:|---:|
| Cũ | **6,67** | 10/50 | 5 | 8,93s | 30,03s | 30,06s |
| v3, history tham khảo | 6,00 | 8/50 | 1 | 8,27s | 17,93s | 30,02s |
| v4, history theo lượt | 2,00 | 10/50 | 0 | 9,54s | 18,92s | 21,71s |

Cả 178 transcript ASR, gồm history, khớp hoàn toàn giữa hai lượt. Điểm có tính timeout/execution error bằng điểm proxy trong bảng; không có execution error hoặc prediction bị thiếu. Lượt mới dùng cùng source snapshot với v3 gold.

Có 2 mẫu tăng điểm, 3 mẫu giảm và 45 mẫu giữ nguyên. Ba mẫu bị giảm đều kết thúc bằng `done` trước khi thực hiện yêu cầu. Mức giảm ròng 0,67 điểm đến từ việc tăng 2,00 và mất 2,33 tổng điểm mẫu trên 50 mẫu. Giảm timeout không bù được các lỗi bỏ qua hành động. Tốc độ thấp hơn cũng có thể do model dừng sớm, không chứng minh lập kế hoạch tốt hơn.

MLX allocator peak của lượt audio mới là 4,426 GiB, không phải tổng RAM của process/macOS. Lượt v3 bị người dùng dừng sau 2 mẫu được giữ nguyên local và loại khỏi bảng; kết quả trên là một lượt chạy mới đủ 50 mẫu, không ghép phần còn lại vào lần cũ.

Thống kê: [50 dev, gold và audio](../research/lifemate/controller-dev50-2026-11-01.json), [25 dev bổ sung, gold](../research/lifemate/controller-next25-2026-11-01.json). Hai tập được báo riêng, không gộp để tạo một điểm tổng.

## Phép thử history v4 và quyết định mặc định

Sau khi thấy v3 bỏ qua ba yêu cầu trước đó làm đúng, thử v4: chỉ khôi phục cách dựng history theo từng role như control, giữ nguyên các thay đổi còn lại của v3. So sánh AST xác nhận chỉ hàm `build_messages` khác giữa hai snapshot. Đây là thử nghiệm thích nghi trên cùng dev đã dùng để tìm lỗi, không phải một lần kiểm định độc lập.

V4 vẫn dùng đúng 178 transcript như control/v3. So với control, 0 mẫu tăng điểm, 3 mẫu giảm và 47 mẫu giữ nguyên; có 9 mẫu đúng state nhưng call không đạt điểm đầy đủ. Không có timeout, execution error hoặc prediction bị thiếu; mọi state hash khớp khi replay. Vì vậy khôi phục riêng định dạng history chưa giải quyết được lỗi.

CLI hiện giữ `--controller baseline` làm mặc định. `baseline_agent.py` được sao nguyên byte từ controller đã chấm ở control. Các bản mới vẫn có thể chạy chủ động:

- `--controller batch-reference`: v3, parser nhiều call và history tham khảo; điểm gold trong bảng thuộc bản này.
- `--controller batch-turns`: v4, cùng parser nhưng history theo từng lượt; mới đo audio, chưa đo gold hoặc tập 25 bổ sung.

Ví dụ chạy lại v3 trên dev bằng lệnh trong [audio-pipeline.md](audio-pipeline.md), thêm `--controller batch-reference` và một tên output mới. `--controller` được ghi trong run metadata và mỗi trace. Unit tests kiểm tra mặc định giữ hành vi control, batch chỉ chạy khi chọn rõ, và tên controller sai bị từ chối trước inference. Prompt dựng từ hai chế độ batch được so với snapshot đã đo bằng ví dụ tự tạo; sau khi thêm lựa chọn controller chưa chạy lại benchmark đủ 50 mẫu trên bản đóng gói cuối.

Nguồn v3 được giữ trong commit `25bb18c`; control là `4e01e26`. Lượt v4 được ghi bằng source hashes trong metadata local. Kết quả âm của cả hai thử nghiệm được giữ trong báo cáo.

## Việc cần làm tiếp

1. Phân tích lỗi ngữ nghĩa trên tập dev đã dùng: phần yêu cầu bị bỏ sót, tham số, thời gian, người nhận và điểm kết thúc. Dùng một tập lỗi cố định để so trước/sau.
2. Chuẩn bị trajectory huấn luyện từ 1.081 mẫu train: input/history/schema → call → kết quả tool → call tiếp theo. Không lấy nhãn dev/validation/test làm training target. So bản SFT/LoRA với bản chưa fine-tune trên cùng controller.
3. Đối chứng ASR theo tên riêng, số lượng/số tiền, ngày giờ và phủ định; WER bề mặt chưa phản ánh đầy đủ các slot này.
4. Kiểm thử checkpoint native trên NVIDIA và Docker/A30 trước khi quyết định giải pháp nộp bài. Tốc độ Mac không chứng minh tốc độ máy chấm.

## Giới hạn và kiểm tra kỹ thuật

39 unit tests, Ruff lint/format và kiểm tra whitespace đều qua. Tests gồm parse toàn bộ proposal trước khi chạy, ranh giới quan sát sau read, giữ call đã chạy khi phần sau lỗi, giới hạn call, deadline trong batch và không thực thi JSON được chép trong đoạn văn lịch sử.

Scorer vẫn là proxy phát triển. State sai bị chấm 0; điểm có tính timeout/execution error báo riêng trong JSON tổng hợp. Deadline chưa có hard watchdog; kernel có thể vượt 30 giây. Chưa có benchmark NVIDIA/A30 hoặc Docker nộp BTC. Raw dữ liệu, transcript, tool arguments, trace và weights giữ local.
