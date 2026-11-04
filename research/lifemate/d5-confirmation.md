# D5 — Thí nghiệm nhỏ có control

Đăng ký trước khi có kết quả main gold/empty-ablation. Không đổi BEST, không train full. Chỉ train/dev-A; input audio bao gồm history. Gold đủ152, audio chỉ chạy nếu gold delta≥+1 theo v8.2. Cổng gửi Kaggle: delta>0, cận dưới CI95>−0,5 và empty không xấu quá2; Kaggle private cần CPU2, preflight4, claim và quota thật. Không dùng latency Mac làm số A30/T4.

## H1 — Retrieval giúp chọn tool và argument theo yêu cầu

Phiên L đã đóng băng BM25 thay thứ tự chọn example trong bank train; model/controller/budget E5 giữ nguyên. Control `outputs/v9-p-best-mac-gold152-02.jsonl`, candidate `outputs/l10-dynamic-gold152-01.jsonl`. Nhắm wrong-tool33/152 và argument33/152, nhưng oracle nhóm không bảo đảm retrieval cứu được chúng. L sở hữu inference và bảng paired; D đọc kết quả bàn giao. Gold đạt40,753636 so32,250418, delta+8,503218 CI95[1,931227;14,855014],36win/13loss/103tie;0timeout. False-empty tăng15→22, true-empty đúng6/11→7/11. Gold qua cổng delta≥+1 để chạy audio, nhưng không tự động đủ cổng Kaggle vì empty xấu hơn. L đang nhận audio152; quyết định chờ kết quả cùng nền. Bằng chứng D-016, L-0019.

## H2 — Kiểm tra lại lần dừng rỗng đầu tiên có cứu hành động bị bỏ sót

Control main gold152 đã đủ:31,469298,13zero-call gồm7false-empty và6true-empty đúng; không timeout. Nguồn D-017/018. Thay đúng cờ native `recheck_empty_done`, thêm một reminder khi bước0 trả final text và chưa có call; không sửa EOS/template, không ép mọi request phải gọi tool. Bao gồm cả empty hợp lệ để đo regression.

`scripts/diagnostic_empty_recheck_v10.py` chọn cơ hội can thiệp **chỉ từ trace**, không nhìn gold. Rerun control từng mẫu đủ điều kiện; buộc first-generation và actual output khớp control đóng băng. Chỉ sau khi parity đạt mới chạy treatment. Mẫu không đến nhánh này giữ nguyên vì cờ không thể tác động; đầu ra vẫn đủ152, ghi rõ mẫu tái sử dụng và latency không đo lại. Nếu parity thất bại thì kết quả không đủ bằng chứng, không suy tăng điểm từ subset.

Tái tạo sau control: `.venv-full/bin/python scripts/diagnostic_empty_recheck_v10.py --root "$LIFEMATE_DATA_ROOT" --control outputs/v10-d/main-gold152-01.jsonl --output outputs/v10-d/main-empty-recheck-01.jsonl`. Cần khóa Mac D. Chấm cùng scorer và paired bootstrap seed2026; báo score/CI, false-empty, empty đúng bị phá, timeout và số lượt tăng.

Chỉ hai giả thuyết mới được chọn, không mở thêm vòng tuning. Kết quả cũ về lời nhắc read và normalization dùng làm bằng chứng phủ định, không chạy lại chỉ vì đổi tên thí nghiệm. D2 oracle tên/thứ tự/argument/dừng là chẩn đoán có nhãn, không phải ứng viên triển khai và không gửi Kaggle.
