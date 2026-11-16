# D5 — Thí nghiệm nhỏ có control

Đăng ký trước khi có kết quả main gold/empty-ablation. Không đổi BEST, không train full. Chỉ train/dev-A; input audio bao gồm history. Gold đủ152, audio chỉ chạy nếu gold delta≥+1 theo v8.2. Cổng gửi Kaggle: delta>0, cận dưới CI95>−0,5 và empty không xấu quá2; Kaggle private cần CPU2, preflight4, claim và quota thật. Không dùng latency Mac làm số A30/T4.

## H1 — Retrieval giúp chọn tool và argument theo yêu cầu

Phiên L đã đóng băng BM25 thay thứ tự chọn example trong bank train; model/controller/budget E5 giữ nguyên. Control `outputs/v9-p-best-mac-gold152-02.jsonl`, candidate `outputs/l10-dynamic-gold152-01.jsonl`. Nhắm wrong-tool33/152 và argument33/152, nhưng oracle nhóm không bảo đảm retrieval cứu được chúng. L sở hữu inference và bảng paired; D đọc kết quả bàn giao. Gold đạt40,753636 so32,250418, delta+8,503218 CI95[1,931227;14,855014],36win/13loss/103tie;0timeout. False-empty tăng15→22, true-empty đúng6/11→7/11. Gold qua cổng delta≥+1 để chạy audio, nhưng không tự động đủ cổng Kaggle vì empty xấu hơn. Audio đủ152:25,534670 vs17,881161, delta+7,653509 CI95[2,188244;13,491659],24win/9loss/119tie. 18coreSHA và534transcriptASR khớpcontrol. False-empty tăng17→32; true-empty đúng4/11→7/11; timeout1→0. **Giữ tín hiệu retrieval để nghiên cứu, chưa đủ điều kiện triển khai/gửi Kaggle:** vi phạm cổng empty không xấu quá2 của v8.2. Không tự bỏ cổng dù CI điểm dương; D-021. Bằng chứng D-016/021, L-0019/0028.

## H2 — Kiểm tra lại lần dừng rỗng đầu tiên có cứu hành động bị bỏ sót

Control main gold152 đã đủ:31,469298,13zero-call gồm7false-empty và6true-empty đúng; không timeout. Nguồn D-017/018. Thay đúng cờ native `recheck_empty_done`, thêm một reminder khi bước0 trả final text và chưa có call; không sửa EOS/template, không ép mọi request phải gọi tool. Bao gồm cả empty hợp lệ để đo regression.

`scripts/diagnostic_empty_recheck_v10.py` chọn cơ hội can thiệp **chỉ từ trace**, không nhìn gold. Rerun control từng mẫu đủ điều kiện; buộc first-generation và actual output khớp control đóng băng. Chỉ sau khi parity đạt mới chạy treatment. Mẫu không đến nhánh này giữ nguyên vì cờ không thể tác động; đầu ra vẫn đủ152, ghi rõ mẫu tái sử dụng và latency không đo lại. Nếu parity thất bại thì kết quả không đủ bằng chứng, không suy tăng điểm từ subset.

Tái tạo sau control: `.venv-full/bin/python scripts/diagnostic_empty_recheck_v10.py --root "$LIFEMATE_DATA_ROOT" --control outputs/v10-d/main-gold152-01.jsonl --output outputs/v10-d/main-empty-recheck-01.jsonl`. Cần khóa Mac D. Chấm cùng scorer và paired bootstrap seed2026; báo score/CI, false-empty, empty đúng bị phá, timeout và số lượt tăng.

Chỉ hai giả thuyết mới được chọn, không mở thêm vòng tuning. Kết quả cũ về lời nhắc read và normalization dùng làm bằng chứng phủ định, không chạy lại chỉ vì đổi tên thí nghiệm. D2 oracle tên/thứ tự/argument/dừng là chẩn đoán có nhãn, không phải ứng viên triển khai và không gửi Kaggle.

## Hai pilot kỹ thuật L bàn giao

D-020/L-0024: train12×(greedy+4sample) có oracle41,666667→45,833333, chỉ1mẫu từ0 lên0,5; fullsuccess5/12 không đổi, nhóm cần hỏi0/3. **Chưa đủ bằng chứng** để mở rộng sinh quỹ đạo từ model chưa sửa; không phải bằng chứng rằng SFT từ trajectory nói chung không hiệu quả. L-0026: grammar3cặp, cảbaseline vàconstraint đều3/3đúng schema/semantic và output giống nhau. **Chưa đủ bằng chứng** về gainLifeMate; chỉ giữ bằng chứng tích hợp được, không đưa vào BEST. Không suy latencyT4/A30 từ overheadMac.

Attempt H2-02 lỗi unpack trước khi có treatment, không được chấm như kết quả âm. Đã sửa và kiểm687tests+Ruff (D-022); attempt03 ghi output mới.

## H2 kết quả hoàn tất — loại biến thể

Main gold31,469298→31,469298, delta0, pairedCI95[0;0],0win/0loss/152tie. 13/13control được rerun và khớp trước can thiệp,139mẫu không đến nhánh tái sử dụng;19coreSHA khớp. Chỉ `train_1128` đổi prediction: từrỗng thành2call nhưng saiargument, điểm vẫn0. False-empty7→6, true-empty đúng6/11 giữ nguyên, không timeout. Nhắc lại có thể thay quyết định dừng ở một mẫu, nhưng không thu được điểm. **Loại** biến thể này; không chạy audio vì goldgain0<1 theo v8.2. Không suy rằng mọi cách sửa prompt vô ích, cũng không coi đây là bằng chứng causal của dữ liệuFT/EOS. D-023, `outputs/v10-d/main-empty-paired-03.json`.
