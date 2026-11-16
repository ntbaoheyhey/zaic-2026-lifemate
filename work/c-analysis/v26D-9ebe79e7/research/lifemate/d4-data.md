# D4 — Dữ liệu, độ khó và baseline không LLM

Phạm vi train partition 1.081, dev-A 152, train-heldout150 đã khóa; không đọc hay chấm dev-B/validation/public. Nguồn D-008: `outputs/v10-d/d4-retrieval.json`, script `scripts/diagnostic_retrieval_v10.py`. Tập heldout150 nằm trong train partition nhưng được loại khỏi train FT và bank E5 theo manifest riêng.

| Thống kê | Train | Dev-A | Train-heldout |
|---|---:|---:|---:|
| Số mẫu | 1.081 | 152 | 150 |
| Gold rỗng | 77 (7,12%) | 11 (7,24%) | 4 (2,67%) |
| Có history | 712 (65,87%) | 110 (72,37%) | 132 (88%) |
| Số call 0 / 1 / 2 | 77 / 259 / 300 | 11 / 34 / 50 | 4 / 19 / 34 |
| Số call 3 / 4 / 5 / 6 | 251 / 111 / 77 / 6 | 32 / 16 / 9 / 0 | 45 / 19 / 29 / 0 |
| Độ dài yêu cầu, từ trung bình / tối đa | 22,21 / 57 | 23,22 / 50 | 23,21 / 36 |
| Argument tham chiếu thực thể / fuzzy text | 909 / 501 | 125 / 75 | 167 / 76 |

Tool phổ biến: train có `contacts.search` 172, `sys.ask_missing_info` 151, `smart_home.light_set` 98; dev-A lần lượt 17, 21, 17. Bảng đầy đủ mọi tool và kiểu argument nằm trong JSON nguồn. Heldout nhiều history và ít no-call hơn train; không nên gộp tỷ lệ false-empty của heldout với dev-A hoặc quy hết chênh lệch cho checkpoint.

**Trùng template:** 92/152 = 60,53% dev-A có cùng *chuỗi tên tool + tập key argument* ở train; 0/152 trùng transcript sau chuẩn hoá. Đây là định nghĩa cấu trúc có thể tái tạo, chưa phải ước lượng tỷ lệ “cùng ý định” do người gán nhãn. Ví dụ cùng read→write vẫn có thể khác điều kiện, tham chiếu hoặc thời gian. Không dùng tỷ lệ cấu trúc để tuyên bố dev bị rò nhãn.

**Baseline không LLM đạt 23,179825/100 gold**, 56/152 state khớp. Cố định trước chạy: BM25 k1=1,5, b=0,75 tìm một transcript train gần nhất; lấy call của mẫu train, thay đoạn từ khác ngắn và chuỗi context/profile, chuyển ngày tương đối gần current_time trong 14 ngày, chỉ giữ tool được cài. Không dùng gold target để chọn/chỉnh argument, không tuning kết quả. Gọi từng call qua đúng một ToolEnv, giữ call bị từ chối và chấm bằng cùng scorer. Kết quả không phải trần retrieval: nhiều ID phải đọc state mới biết, baseline này chỉ chuyển slot đơn giản.

Tái tạo: `.venv-full/bin/python scripts/diagnostic_retrieval_v10.py --root "$LIFEMATE_DATA_ROOT" --output outputs/v10-d/d4-recheck.json`. Prediction/cặp transcript giữ local. So cùng gold Mac BEST 32,250418 chỉ mô tả chất lượng; CPU baseline không có inference LLM và chưa đo audio.

**Quy ước tool cần giữ.** Bằng chứng trực tiếp: kit `train/train_tools_catalog.json` và `train/zaic_tools/utils.py`.

- Ngày/giờ cần ISO-8601 đủ giây và offset; hiểu “mai/thứ sáu” theo `current_time/timezone`, không ngày máy chạy. `calendar.create_event.end` bỏ trống mặc định +1 giờ; không tự thêm optional vào call nếu không cần.
- Tiền chuyển là integer, không dấu phân cách/đơn vị; nguồn bill là enum `bank`/`ewallet`. Trả bill dùng `bill_payment.pay`, không thay bằng chuyển khoản tới ID bill.
- Đơn vị đổi chỉ thuộc enum `mm,cm,m,km,g,kg,ml,l,c,f`; value là number dấu chấm. Chuẩn hoá state “700 cm”→“700cm” không đồng nghĩa argument call được tuỳ ý đổi.
- `x-ref` chỉ ra nguồn ID cần lấy qua read/context/history. “Nhà/công ty” trong ride-hailing lấy địa chỉ profile; địa điểm của cuộc hẹn cần đọc lịch nếu chưa quan sát.
- Tên/nội dung fuzzy nằm ngoài phần hash state nhưng vẫn bị chấm token F1 ở call. State đúng không đảm bảo điểm tối đa. Lịch sử đã áp dụng; lặp hành động cũ tạo call/state thừa.
- `sys.ask_missing_info` dùng tên tool đích và đúng tên argument còn thiếu; không tự đoán ID/ngày/loại tiền khi không đủ thông tin.

Các quy ước trên giải thích những hướng cần thử; hiệu quả của validator, retrieval và prompt phải có thí nghiệm riêng, không suy từ đặc tả.
