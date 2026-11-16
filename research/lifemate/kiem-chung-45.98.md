# Kiểm chứng bản public 45.98 (C2-c1178 α1 + ASR W-PM epoch 4)

13/11/2026. Chỉ đọc file có sẵn, không chạy model, không dùng GPU/Kaggle, không sửa file của Codex A/B.
File được kiểm: `zaic/outputs/public/v22-c2-c1178-alpha1-wpm-public.jsonl` (sha256 a1c785a9…), trace ở `zaic/outputs/kaggle/v22b-c1178-wpm-public-p{0,1}-01/collected/public.traces.jsonl`. Bản 35.50 (cùng LLM, ASR2) lấy từ `v22a-c2-c1178-public-p{0,1}-01`.

**Giới hạn:** mình không nghe được âm thanh và không có nhãn public. Mọi nhận xét đúng/sai bên dưới là **suy luận** từ lời chép W-PM, lời chép ASR2 và ngữ cảnh hội thoại. Chỗ nào ghi "cần nghe" là chỗ mình không chắc.

## Kết luận

**1. Rò rỉ: không tìm thấy.** Dữ liệu train của W-PM và toàn bộ chuỗi train của c1178 không chứa id, audio hay câu nói nào của public test (chi tiết ở mục cuối).

**2. 30 mẫu ngẫu nhiên (seed 2026):** 9 có vẻ đúng (30%), 8 đúng một phần (27%), 13 sai (43%). Tỷ lệ này khớp với điểm 45.98 khi có điểm từng phần.

**3. Lời chép W-PM:** khoảng 20/30 câu hiện tại đọc lên hợp lý. W-PM tốt hơn ASR2 rõ ở 0363, 0116, 0004, 0329, 0496; nhưng **tệ hơn ASR2** ở 0255, 0284, 0016 và ở 4 mẫu rỗng (0547, 0462, 0229, 0515).

**4. 15 mẫu rỗng:** 2 rỗng là đúng (0341, 0368), 1 không rõ (0512), 12 sai. Trong 12 mẫu sai, 3 mẫu lời chép đã tốt mà LLM vẫn không gọi gì (0098, 0538, 0451; thêm 0617 ở nhóm ngẫu nhiên). Số còn lại do ASR nghe hỏng.

**5. Số liệu toàn bộ 634 mẫu:** 65 rỗng (bản 35.50 có 100). 46 mẫu rỗng ở cả hai bản, 54 mẫu đã hết rỗng, 19 mẫu mới bị rỗng. 101/634 mẫu dừng bằng `sys.ask_missing_info`. 229/634 mẫu có call giống hệt bản 35.50.

## Lỗi điển hình
1. **LLM quá thận trọng:** lời chép đủ ý nhưng trả rỗng (0098, 0538, 0451, 0617, 0241, 0272), hoặc hỏi lại thay vì chọn kết quả vừa tìm được (0329, 0423, 0284, 0578).
2. **W-PM sai tên riêng, số và từ khoá ngắn:** "đi Vinh" thành "David", "tuyến 34" thành "Ba Tư", "mã OTP" thành "mão tay pay", "Mã nào" thành "Máu nào", "chống trộm" thành "chống chọn", mất chữ "tháng". ASR2 đôi khi nghe đúng ở những chỗ này, nên **ghép hai ASR** (chọn theo độ tin cậy hoặc ROVER) đáng thử.
3. **Bỏ bước:** bỏ qua điều kiện (0111 không xem giá vàng mà chuyển tiền luôn), thiếu bước cuối (0506 không lưu công thức, 0255 thiếu `pantry.consume`).

## Cách nghe lại
Dán dòng này vào Terminal trước, rồi chạy lệnh `afplay` của từng mẫu (Ctrl+C để dừng):

```bash
A="/Users/bao/Downloads/train+public_test/public_test/audio"
```

Mẫu có lịch sử hội thoại thì file `_u1.wav`, `_u2.wav`… là các lượt trước, còn file không có hậu tố là câu hiện tại. Lệnh "cả hội thoại" phát lần lượt mọi file theo thứ tự tên. Ký hiệu: ✓ có vẻ đúng · ⚠ đúng một phần hoặc không kiểm được · ✗ sai.

### A. 30 mẫu ngẫu nhiên (seed 2026)

**R01. public_0135** · ✓ · có 6 lượt lịch sử
- Nghe: `afplay "$A/public_0135/public_0135.wav"` · cả hội thoại: `for f in "$A/public_0135"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Mai gọi mình dậy nhé, đặt báo thức đi.
- Call (45.98): alarm.create(time="2026-11-21T06:30:00+07:00")
- Nhận xét: Lời chép đúng; đặt báo thức sáng mai hợp ý.

**R02. public_0363** · ✓
- Nghe: `afplay "$A/public_0363/public_0363.wav"`
- W-PM: Kiếm cho anh cách nấu canh chua cái, rồi thêm vào danh sách đi chợ hai quả cà chua với một gói me luôn nha.
- ASR2 cũ: Kiếm cho anh cách nấu canh chua, cái, rồi thêm vào danh sách đi chợ hai quả táo chua với một gói mè rốn nha.
- Call (45.98): recipes.search(query="canh chua"); shopping_list.add(name="cà chua", quantity=2); shopping_list.add(name="me chua", quantity=1)
- Call bản 35.50: recipes.search(query="canh chua"); shopping_list.add(name="táo chua", quantity=2); shopping_list.add(name="mè rốn", quantity=1)
- Nhận xét: W-PM sửa được “cà chua/me” (ASR2 nghe thành “táo chua/mè rốn”). Tên món “me chua” hơi thừa chữ.

**R03. public_0567** · ✗
- Nghe: `afplay "$A/public_0567/public_0567.wav"`
- W-PM: Tìm giúp em tiệm phụng tô mô gần trường em, rồi lưu lại tên là chỗ in bài nghe.
- ASR2 cũ: Tìm giúp em giùm phone to mô hình trường em, rồi lưu lại tên là Cho anh bài nghe.
- Call (45.98): maps.search_place(query="phụng tô"); maps.search_place(query="phụng tô in"); maps.search_place(query="in")
- Call bản 35.50: (rỗng)
- Nhận xét: Lời chép hỏng (“phụng tô mô”, có lẽ là “tiệm photo”). Model tìm 3 lần, không lưu địa điểm.

**R04. public_0578** · ✗ · có 3 lượt lịch sử
- Nghe: `afplay "$A/public_0578/public_0578.wav"` · cả hội thoại: `for f in "$A/public_0578"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Gi tuyến Ba Tư nhé. Nạp thẻ đủ tiền vé đi về còn ba buổi còn lại tuần này, rồi ghi vào note lịch là nạp rồi.
- ASR2 cũ: Ghi chuyến ba tui nhé, nạp thẻ đủ tiền vé đi về còn ba buổi, còn lại tuần này, rồi ghi vào note lịch là nạp rồi.
- Call (45.98): public_transit.next_departures(stop="Chùa Láng"); sys.ask_missing_info(tool_name="public_transit.topup_card", params=["amount"])
- Call bản 35.50: public_transit.topup_card(amount=30000); notes.append(note_id="note_2604", content="Nạp thẻ xe buýt: 30.000 đồng")
- Nhận xét: “Gi tuyến Ba Tư” có lẽ là “Đi tuyến 34”. Model hỏi lại số tiền thay vì nạp thẻ + ghi note. ASR2 cũ gọi đúng hướng hơn.

**R05. public_0116** · ✓ · có 4 lượt lịch sử
- Nghe: `afplay "$A/public_0116/public_0116.wav"` · cả hội thoại: `for f in "$A/public_0116"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Em muốn có báo thức chín giờ cất cánh, chuyển em đã đặt đúng một tiếng, đặt tên là làm thủ tục nhé.
- ASR2 cũ: Em muốn có báo thức trước giờ cắt cạn truyền á là đặt đúng một tiếng, đặt tên là Lòng thừ thục nhé.
- Call (45.98): flights.my_bookings(); alarm.create(time="2026-12-06T13:00:00+07:00", label="Làm thủ tục")
- Call bản 35.50: alarm.create(time="2026-11-21T05:30:00+07:00", label="Lòng thừ thục")
- Nhận xét: Hiểu ý “báo thức trước giờ cất cánh 1 tiếng”: xem chuyến bay rồi đặt báo thức, nhãn “Làm thủ tục”.

**R06. public_0255** · ✗
- Nghe: `afplay "$A/public_0255/public_0255.wav"`
- W-PM: Mua giúp tôi hai bó rau cải ngọt, à, với trong tủ bếp rồi đi một bố yếu mạch, cái này tôi nấu cháo cho cả nhà rồi.
- ASR2 cũ: Mua giúp tôi hai bó rau cải ngọt. À, với trong tủ bếp trừ đi một bó yến mạch, cái này tôi nấu cháo cho cả nhà luôn.
- Call (45.98): pantry.list_items(); grocery.search(query="rau cải ngọt"); grocery.add_to_cart(product_id="gro_02", quantity=2)
- Call bản 35.50: grocery.search(query="rau cải ngọt"); grocery.add_to_cart(product_id="gro_02", quantity=2); pantry.list_items(); pantry.consume(item_id="pan_04", quantity=1)
- Nhận xét: W-PM nghe sai “trừ đi một bó yến mạch”. Thiếu pantry.consume (ASR2 cũ có).

**R07. public_0675** · ✓ · có 10 lượt lịch sử
- Nghe: `afplay "$A/public_0675/public_0675.wav"` · cả hội thoại: `for f in "$A/public_0675"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Ờ em nạp thêm hai trăm nghìn vô thẻ xe buýt hồi sáng, với đóng luôn cái bill truyền hình bằng ví nha.
- ASR2 cũ: Ờ em nạp thêm hai trăm ngàn vô thẻ xe buýt hồi sáng, với đóng luôn cái bill truyền hình bằng ví nha.
- Call (45.98): public_transit.topup_card(amount=200000); bill_payment.pay(bill_id="bill_5699", source="ewallet")
- Nhận xét: Lời chép chuẩn; nạp thẻ 200k + trả bill truyền hình bằng ví.

**R08. public_0626** · ⚠ · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0626/public_0626.wav"` · cả hội thoại: `for f in "$A/public_0626"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Hai hoá đơn còn lại bằng tự động thanh toán luôn, rồi ghi thêm vô ghi chú Nathan Ward là từ tháng sau trả tự động.
- ASR2 cũ: Hai gói đơn còn lại, bạn tự động thanh toán luôn, rồi ghi thêm vô ghi chú: EthenWorks là từ tháng sau trả tiền đúng.
- Call (45.98): bill_payment.schedule_autopay(type="electricity", enabled=true); bill_payment.schedule_autopay(type="phone", enabled=true); notes.create(title="Nathan Ward", content="Từ tháng sau trả tự động")
- Call bản 35.50: bill_payment.schedule_autopay(type="electricity", enabled=true); bill_payment.schedule_autopay(type="phone", enabled=true); notes.create(title="EthenWorks", content="Từ tháng sau trả tiền đúng")
- Nhận xét: Đúng phần autopay; tên ghi chú “Nathan Ward” đáng ngờ (nghe lại tên này).

**R09. public_0474** · ✗
- Nghe: `afplay "$A/public_0474/public_0474.wav"`
- W-PM: Giữ cô hai chiếc xe đạp ở Cao Đàng, sáu giờ sáng mai nha, à thôi, khỏi chú Năm dạy.
- ASR2 cũ: Giữ cô hai chiếc xe đạp ở Tô Đài, sáu giờ sáng mai nhắc cô khỏi chỗ nằm.
- Call (45.98): (rỗng)
- Nhận xét: Lời chép lộn xộn (“Cao Đàng”, “chú Năm dạy”), output rỗng. Có lẽ là thuê/giữ xe đạp, cần nghe.

**R10. public_0644** · ✓ · có 3 lượt lịch sử
- Nghe: `afplay "$A/public_0644/public_0644.wav"` · cả hội thoại: `for f in "$A/public_0644"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Còn hai mã Noel Walshfale gửi trong tin nhắn, hôm ni mã mô tăng mạnh hơn em?
- ASR2 cũ: Còn hai mã Noah Wishful, giữ trong tiền gửi, hôm ni mã mô tăng mạnh hơn em.
- Call (45.98): stocks.get_quote(symbol="ZTS"); stocks.get_quote(symbol="ZTP")
- Nhận xét: Lấy giá 2 mã trong tin nhắn (ZTS, ZTP) để so; hợp ý.

**R11. public_0617** · ✗
- Nghe: `afplay "$A/public_0617/public_0617.wav"`
- W-PM: Kết thúc phiên đổ xe từ sáng nay ở bản dưới công ty giùm chị, chị chạy ra sân bay đi Singapore lẹ nghe.
- ASR2 cũ: Kết thúc chuyến độ xe tới Sảng Mới, ờ bảy giờ công ty hôm chi, chị chạy ra xin mấy, để xin cái báo đấy, lẹ nghe.
- Call (45.98): (rỗng)
- Nhận xét: Lời chép khá đúng (“kết thúc phiên đỗ xe… hầm dưới công ty”) nhưng output rỗng. Lỗi phía LLM.

**R12. public_0553** · ✗ · có 4 lượt lịch sử
- Nghe: `afplay "$A/public_0553/public_0553.wav"` · cả hội thoại: `for f in "$A/public_0553"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Anh còn nhắn Zalo hẹn giờ dài đón chị lúc mấy giờ, vào cộp sửa xe thứ tư chị đặt tivi không em?
- ASR2 cũ: Anh còn nhắn Zalo hẹn gặp bên đón chị lúc mấy giờ, có cấp giờ xe thứ tư chị đặt ti vi không em?
- Call (45.98): chat_ott.list_chats(); chat_ott.read_chat(chat_id="chat_7713"); train_bus_tickets.my_bookings(); train_bus_tickets.search(origin="Hà Nội", destination="Vinh", date="2026-11-29")
- Nhận xét: Câu hỏi phức tạp, lời chép sai vài chỗ; model gọi tìm vé tàu Hà Nội–Vinh không có trong lời nói.

**R13. public_0660** · ⚠ · có 9 lượt lịch sử
- Nghe: `afplay "$A/public_0660/public_0660.wav"` · cả hội thoại: `for f in "$A/public_0660"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Thầy tiếng Nhật mới gửi mail hẹn buổi review, nếu tối đó mình rảnh thì đặt buổi học luôn, còn bận thì thôi nghe.
- ASR2 cũ: Thầy tiếng Nhật mới gửi mail hẹn buổi review, nếu tối đó mình đắn thì đặt buổi học luôn, còn bận thì thôi nghe.
- Call (45.98): email.list(); calendar.list_events(date_from="2026-11-30", date_to="2026-11-30"); calendar.create_event(title="Buổi review tiếng Nhật N5", start="2026-11-30T19:00:00+07:00")
- Nhận xét: Lời chép tốt; model list email và lịch rồi tạo sự kiện, nhưng không đọc nội dung mail nên giờ/tiêu đề là đoán.

**R14. public_0496** · ✓ · có 1 lượt lịch sử
- Nghe: `afplay "$A/public_0496/public_0496.wav"` · cả hội thoại: `for f in "$A/public_0496"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Hai tiệm đó tiệm nào gần vụ tôi hơn thì lưu tiệm đó nha, đặt tên chỗ sửa máy nghe.
- ASR2 cũ: Hai tiệm đó, tiệm nào gần vụ tôi hơn thì lưu tiệm đó nha, đặt tin cho sếp Máng nghe.
- Call (45.98): maps.get_route(origin="Chợ nổi Cái Răng, Cần Thơ", destination="Cơ khí sửa máy ghe Út Hiền, 88 Lê Bình, Cái Răng, Cần Thơ"); maps.get_route(origin="Chợ nổi Cái Răng, Cần Thơ", destination="Tiệm sửa máy ghe Hai Lúa, Bến tàu Ba Láng, Cái Răng, Cần Thơ"); maps.save_place(place_id="place_5126", label="Tiệm sửa máy ghe Út Hiền")
- Call bản 35.50: maps.get_route(origin="Vựa trái cây Bảy Hồng, Cái Răng, Cần Thơ", destination="Cơ khí sửa máy ghe Út Hiền, 88 Lê Bình, Cái Răng, Cần Thơ"); maps.get_route(origin="Vựa trái cây Bảy Hồng, Cái Răng, Cần Thơ", destination="Tiệm sửa máy ghe Hai Lúa, Bến tàu Ba Láng, Cái Răng, Cần Thơ"); maps.save_place(p…
- Nhận xét: W-PM sửa được “chỗ sửa máy ghe”; so đường 2 tiệm rồi lưu. Nhãn lưu khác lời nói (“chỗ sửa máy”).

**R15. public_0272** · ✗ · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0272/public_0272.wav"` · cả hội thoại: `for f in "$A/public_0272"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: À có, đừng có lạc vào nhé, vợ anh bị nghiễng lạc.
- ASR2 cũ: À có, đừng có loài vào nhé, và anh bị dính là.
- Call (45.98): (rỗng)
- Call bản 35.50: recipes.search(query="mì", servings=2); shopping_list.add(name="nấm đùi gà", quantity=150); shopping_list.add(name="đậu phụ", quantity=2)
- Nhận xét: Trả lời dị ứng lạc nhưng output rỗng; lẽ ra phải tìm món mì chay 2 người. ASR2 cũ có gọi.

**R16. public_0004** · ✓
- Nghe: `afplay "$A/public_0004/public_0004.wav"`
- W-PM: Đặt báo thức trước giờ bay ba tiếng giúp mình nhé.
- ASR2 cũ: Đặt báo thức trước giờ bảy ba giờ trưa giúp mình nhé.
- Call (45.98): flights.my_bookings(); alarm.create(time="2026-11-15T16:00:00+07:00")
- Call bản 35.50: alarm.create(time="2026-11-03T07:03:00+07:00")
- Nhận xét: W-PM sửa đúng “trước giờ bay ba tiếng”; xem booking rồi đặt báo thức.

**R17. public_0689** · ✓ · có 10 lượt lịch sử
- Nghe: `afplay "$A/public_0689/public_0689.wav"` · cả hội thoại: `for f in "$A/public_0689"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Thói quen luyện luyện nói tiếng Anh với Lumina Studio giữ được mấy ngày rồi em, đánh dấu hôm nay anh định xong luôn nghe.
- ASR2 cũ: Thôi quanh luyện, luyện nói tiếng Anh với Lumina Studio, giữ được mấy ngày rồi em, đánh dấu hôm nay anh định xong luôn nghe.
- Call (45.98): habit_tracker.list_habits(); habit_tracker.log(habit_id="habit_7201", date="2026-12-04")
- Nhận xét: Lời chép tốt; xem thói quen rồi đánh dấu hôm nay.

**R18. public_0093** · ✓ · có 5 lượt lịch sử
- Nghe: `afplay "$A/public_0093/public_0093.wav"` · cả hội thoại: `for f in "$A/public_0093"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Đặt cho tôi một vé đi Sài Gòn ngày mòng bốn tháng mười hai, phải đến nơi trước sáu giờ chiều, còn trong đó thì chọn chuyến bay muộn nhất.
- ASR2 cũ: Đặt cho tôi một vé đi Sài Gòn ngày mồng bốn tháng mười hai, phải đến nơi trước sáu giờ chiều, còn trong đó thì chọn chuyến bay muộn nhất.
- Call (45.98): flights.search(origin="Đà Nẵng", destination="Sài Gòn", date="2026-12-04"); flights.book(flight_id="fl_04", passengers=1)
- Nhận xét: Tìm chuyến bay Đà Nẵng–Sài Gòn 4/12 rồi đặt (chọn chuyến nào không kiểm được).

**R19. public_0125** · ⚠
- Nghe: `afplay "$A/public_0125/public_0125.wav"`
- W-PM: Giá nhẫn vàng bán hôm nay trên 115 triệu thì nhắc tôi bảy giờ sáng mai mang nhẫn đi bán, không thì chuyển 1.5 triệu từ tài khoản thanh toán cho chủ nhà Phạm Hùng tiền điện nước.
- ASR2 cũ: Giá nhẫn vàng bán hôm nay trên 115 triệu thì nhắc tôi bảy giờ sáng mai mang nhẫn đi bán, không thì chuyển một triệu rưỡi thư tài khoản thanh toán cho chủ nhà Phạm Hùng trên điện nước.
- Call (45.98): gold_price.get_price(type="ring"); banking.get_balance(); banking.list_beneficiaries(); banking.transfer(from_account_id="acc_01", beneficiary_id="ben_02", amount=1500000)
- Nhận xét: Lời chép tốt; có xem giá vàng rồi chuyển 1.5tr. Đúng nếu giá ≤115tr, không kiểm được.

**R20. public_0329** · ⚠
- Nghe: `afplay "$A/public_0329/public_0329.wav"`
- W-PM: Tối nay tám giờ mình đi xem hòa nhạc ở Nhà hát Lớn, xem giúp mình đường từ nhà đó đi qua thôi lâu, rồi giữ một chỗ đổi xe gần Nhà hát, còn trống từ bảy rưỡi tối, hỏi hai tiếng nha.
- ASR2 cũ: Phó này tháng vừa mới đi xem hoa nha, ở nhà hát lứa đó, xem giúp mình đường từ nhà đó đi qua phố Lô, rồi giữ một chỗ đậu xe gần nhà hát, còn trống từ bảy rưỡi tới, ở pha tiếng nha.
- Call (45.98): maps.get_route(origin="25 Láng Hạ, Đống Đa, Hà Nội", destination="Nhà hát Lớn Hà Nội"); parking.find(near="Nhà hát Lớn"); sys.ask_missing_info(tool_name="parking.reserve", params=["lot_id"])
- Call bản 35.50: maps.search_place(query="nhà hát lứa"); maps.search_place(query="nhà hát lứa phố Lô")
- Nhận xét: Lời chép tốt hơn hẳn ASR2; xem đường + tìm bãi đỗ nhưng hỏi lại lot_id thay vì giữ chỗ.

**R21. public_0111** · ✗ · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0111/public_0111.wav"` · cả hội thoại: `for f in "$A/public_0111"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Nếu vàng SJC bán ra lên quá 131 triệu thì tám giờ tối nay nhắc em chọn lời, còn chưa tới thì lấy tài khoản thanh toán chuyển anh Trần Văn đúng ba triệu rưỡi, để anh ấy mua chung vàng giùm em ạ.
- ASR2 cũ: Nếu vàng SJC bán ra bên qua 131 triệu thì tạm giờ tối nay nhắc em chọn lơi, còn chưa tới thì lấy tài khoản thanh toán chuyển anh từ ví
- Call (45.98): banking.get_balance(); banking.list_beneficiaries(); banking.transfer(from_account_id="acc_01", beneficiary_id="ben_01", amount=3500000)
- Call bản 35.50: banking.get_balance(); banking.list_beneficiaries(); banking.transfer(from_account_id="acc_01", beneficiary_id="ben_01", amount=2000000)
- Nhận xét: Bỏ qua điều kiện giá vàng (không gọi gold_price), chuyển thẳng 3.5tr.

**R22. public_0506** · ⚠
- Nghe: `afplay "$A/public_0506/public_0506.wav"`
- W-PM: Mai giỗ ba cô, nhà đông lắm.Con lưu giùm cô món thịt kho nào nấu được nhiều phần nhất bên ứng dụng nấu ăn nghe.
- ASR2 cũ: Mai rổ ba cô, nhà đông lắm. Con lưu giùm cô một cái kho nào nấu được nhiều phần nhất bên ứng dụng nấu ăn nghe.
- Call (45.98): recipes.search(query="thịt kho")
- Call bản 35.50: recipes.search(query="kho")
- Nhận xét: Tìm “thịt kho” nhưng không lưu công thức.

**R23. public_0016** · ✗
- Nghe: `afplay "$A/public_0016/public_0016.wav"`
- W-PM: Chuyển cho Trần Văn Tuấn bằng tiền mạng này, nếu theo thì lấy từ tiền tiết kiệm nhé.
- ASR2 cũ: Chuyển cho Trần Văn Tuấn bằng tiền mạng tháng này, nếu thiếu thì lấy từ tiền tiết kiệm nhé.
- Call (45.98): banking.get_balance(); banking.list_beneficiaries(); banking.transfer(from_account_id="acc_02", beneficiary_id="ben_03", amount=5000000)
- Call bản 35.50: bill_payment.list_bills(); banking.get_balance(); banking.list_beneficiaries(); banking.transfer(from_account_id="acc_02", beneficiary_id="ben_03", amount=220000)
- Nhận xét: W-PM mất chữ “tháng” trong “tiền mạng tháng này”; model chuyển 5tr từ tiết kiệm (ASR2 cũ xem hoá đơn 220k).

**R24. public_0356** · ✗
- Nghe: `afplay "$A/public_0356/public_0356.wav"`
- W-PM: Mua cho anh bốn vé xe Staying Oak Co. tối thứ bảy tuần sau nha, đặt luôn xe bảy chỗ đón ở công ty lúc năm giờ chiều luôn. Hôm đó chờ cả nhóm vé gửi điểm rồi, đánh Zalo cho Minh là năm người từ trên xe máy điện.
- ASR2 cũ: Mua cho anh bốn ghế xe Standard Comedy tối thứ bảy tuần sau nha, đặt luôn xe bảy chỗ, bán ở công ty lúc năm giờ chiều luôn, hôm đó cho cả nhóm với chủ điểm, rồi nhắn Zalo cho Minh mười lăm rồi tập trung lên xem công việc.
- Call (45.98): event_tickets.search(query="Staying Oak Co."); sys.ask_missing_info(tool_name="event_tickets.book", params=["event_id"])
- Call bản 35.50: event_tickets.search(query="Standard Comedy"); sys.ask_missing_info(tool_name="event_tickets.book", params=["event_id"])
- Nhận xét: Tên sự kiện nghe sai (“Staying Oak Co.”), câu dài nhiều việc; chỉ tìm vé rồi hỏi lại.

**R25. public_0241** · ✗ · có 1 lượt lịch sử
- Nghe: `afplay "$A/public_0241/public_0241.wav"` · cả hội thoại: `for f in "$A/public_0241"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Lấy mắt ca nha, cho mình ba hộ.
- ASR2 cũ: Lấy Marta nha, cho mình ba hộp.
- Call (45.98): (rỗng)
- Nhận xét: “mắt ca… ba hộ” (mắc ca, ba hộp) nhưng output rỗng; lẽ ra thêm 3 hũ macca vào giỏ.

**R26. public_0446** · ⚠ · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0446/public_0446.wav"` · cả hội thoại: `for f in "$A/public_0446"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Tiếng Nhật nha em, mà nhớ thêm giờ đón vô câu đó luôn.
- ASR2 cũ: Tính nhợt nha em, mà nhớ thêm giờ đón cô cô đó rồi.
- Call (45.98): translator.translate(text="Tôi là tài xế, tôi đang chờ ở cọc số năm", to_lang="ja")
- Call bản 35.50: (rỗng)
- Nhận xét: Dịch sang tiếng Nhật đúng ý nhưng thiếu “thêm giờ đón vô câu”.

**R27. public_0284** · ✗
- Nghe: `afplay "$A/public_0284/public_0284.wav"`
- W-PM: Đặt cho em một vé tàu SC5 David ngày chín tháng mười nha, với tạo thêm một việc là chuẩn bị vé xác nhận cho một hành khách, hạn năm giờ chiều ngày tám.
- ASR2 cũ: Đặt cho em một vé tàu SC5 đi Vinh ngày chín tháng mười nha, với tạo thêm một việc là chuẩn bị giấy xác nhận cho một hành khách, hạn năm giờ chiều ngày tám.
- Call (45.98): train_bus_tickets.search(origin="Hà Nội", destination="Hải Phòng", date="2026-10-09", type="train"); sys.ask_missing_info(tool_name="train_bus_tickets.book", params=["trip_id"])
- Call bản 35.50: train_bus_tickets.search(origin="Hà Nội", destination="Vinh", date="2026-10-09"); train_bus_tickets.book(trip_id="trip_10", seats=1); tasks.add(title="Chuẩn bị giấy xác nhận cho hành khách", due="2026-10-08T17:00:00+07:00")
- Nhận xét: W-PM nghe “SC5 David” (ASR2 đúng: “đi Vinh”); tìm Hà Nội–Hải Phòng rồi hỏi lại. ASR2 cũ làm đủ 3 call.

**R28. public_0394** · ⚠ · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0394/public_0394.wav"` · cả hội thoại: `for f in "$A/public_0394"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Họp ở công ty thì dùng nhà giúp chị chị đi luôn, ở nhà thì vặn nhỏ xuống hai mươi nhé.
- ASR2 cũ: Họp ở công ty thì dùng nhà giúp chị, chị đi luôn, ở nhà thì bận nhỏ số hai mươi nhé.
- Call (45.98): smart_home.get_status(); smart_home.light_set(device_id="light_living", brightness=20)
- Call bản 35.50: (rỗng)
- Nhận xét: Ý câu nói không rõ (“dùng nhà”/“vặn nhỏ xuống 20”); model chỉnh đèn 20%. Cần nghe.

**R29. public_0403** · ✗
- Nghe: `afplay "$A/public_0403/public_0403.wav"`
- W-PM: Ờ, bạch đi xe ở quận một, còn chỗ thì đổ hết vô bản đồ giùm em nha.
- ASR2 cũ: Ờ, bảy ghế sau của Quân một còn chỗ thì đua hết vô bản đồ giùm em nha.
- Call (45.98): (rỗng)
- Call bản 35.50: train_bus_tickets.my_bookings()
- Nhận xét: “bãi đỗ xe ở quận 1 còn chỗ thì lưu hết vô bản đồ” → output rỗng. Lời chép sai (“bạch đi xe”, “đổ hết”).

**R30. public_0423** · ⚠ · có 1 lượt lịch sử
- Nghe: `afplay "$A/public_0423/public_0423.wav"` · cả hội thoại: `for f in "$A/public_0423"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Rứa sau chín rưỡi tối ni ở đó còn xe về thì đặt em hai vé, à không, ba vé đêm nhạc nghe.
- ASR2 cũ: Rứa sau chín rưỡi tối ni ở đó còn xe về thì đặt em hai vé, à không, ba vé đêm nay nghen nghen.
- Call (45.98): public_transit.next_departures(stop="Nhà hát Sông Hương"); event_tickets.search(query="Nghe nhạc trịch"); sys.ask_missing_info(tool_name="event_tickets.book", params=["event_id"])
- Call bản 35.50: public_transit.next_departures(stop="Nhà hát Sông Hương"); event_tickets.search(query="Nhà hát Sông Hương"); event_tickets.book(event_id="event_218", quantity=3)
- Nhận xét: Xem xe về đúng; tìm vé bằng chữ “nghe nhạc trịch” rồi hỏi lại thay vì đặt 3 vé.


### B. 15 mẫu output rỗng (seed 2026, ngoài nhóm A)

**E01. public_0547** · ✗ rỗng sai · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0547/public_0547.wav"` · cả hội thoại: `for f in "$A/public_0547"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Nạp cho tôi đổi tiền đi tiền không chính cải đi lẫn về, cho mấy buổi học của cô Hannah Smyth vô sau nhé.
- ASR2 cũ: Nạp thẻ cho tôi đủ tiền để chuyến 9 cả đi lẫn về, cho mấy buổi học của cô Anna Smith tuần sau nhé.
- Call (45.98): (rỗng)
- Call bản 35.50: public_transit.topup_card(amount=18000)
- Nhận xét: W-PM nghe hỏng (“đổi tiền đi tiền không chính cải”); ASR2 đúng “tuyến 9 cả đi lẫn về”, bản cũ có nạp thẻ.

**E02. public_0451** · ✗ rỗng sai · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0451/public_0451.wav"` · cả hội thoại: `for f in "$A/public_0451"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Chị về đây. Hồ gươm còn giờ gửi xe thì kết thúc luôn. Rồi Zalo báo anh ấy chị đang về.
- ASR2 cũ: Chị về đây, ổ gốm còn giờ, ít xe thì kết thúc luôn, rồi dán logo báo anh ấy chị đang về.
- Call (45.98): (rỗng)
- Nhận xét: Lời chép khá đúng (Hồ Gươm, kết thúc gửi xe, Zalo báo anh). LLM không gọi gì.

**E03. public_0512** · ? 
- Nghe: `afplay "$A/public_0512/public_0512.wav"`
- W-PM: Tối qua kệ lịch ba tập Hà Nội qua ô cửa cũ, hay giữ thằng luôn á.
- ASR2 cũ: Tối qua cài lịch ba tập Hà Nội qua O2 cửa thủ, hay giữ thằng luôn nhé.
- Call (45.98): (rỗng)
- Nhận xét: Lời chép không rõ nghĩa (“kệ lịch ba tập Hà Nội qua ô cửa cũ”); không đoán được nên gọi gì. Cần nghe.

**E04. public_0098** · ✗ rỗng sai · có 5 lượt lịch sử
- Nghe: `afplay "$A/public_0098/public_0098.wav"` · cả hội thoại: `for f in "$A/public_0098"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Mai mà nóng quá ba lăm độ thì huỷ buổi chạy sáng mai, gọi cho Tuấn báo giúp mình, còn không thì thôi nhé.
- ASR2 cũ: Mai mai nộp của anh ba trăm đô, thì việc buổi chạy sáu mai, gọi cho Tuấn bảo giúp mình, còn không thì thôi nhé.
- Call (45.98): (rỗng)
- Call bản 35.50: banking.list_beneficiaries(); banking.transfer(from_account_id="acc_01", beneficiary_id="ben_03", amount=300000); calendar.list_events(date_from="2026-11-12", date_to="2026-11-12"); contacts.search(query="Tuấn"); phone.call(contact_id="c_05")
- Nhận xét: Lời chép TỐT (“nóng quá 35 độ thì huỷ buổi chạy, gọi Tuấn”). Ít nhất phải xem thời tiết. Lỗi LLM.

**E05. public_0541** · ✗ rỗng sai · có 5 lượt lịch sử
- Nghe: `afplay "$A/public_0541/public_0541.wav"` · cả hội thoại: `for f in "$A/public_0541"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Còn học phí của Bống không phải lớp bơi đâu, lớp của Mr. Bạch kèo đấy, đã có khoá đen chưa bao nhiêu hả em?
- ASR2 cũ: Còn học phí của bóng, không khỏi lớp bay đâu, lớp của Mr. Bastille đấy, tại có khoá răng chưa, bao nhiêu hạ em?
- Call (45.98): (rỗng)
- Nhận xét: Hỏi học phí lớp của Bống; tên lớp nghe sai nhưng lẽ ra vẫn xem hoá đơn/email.

**E06. public_0368** · ✓ rỗng đúng
- Nghe: `afplay "$A/public_0368/public_0368.wav"`
- W-PM: Em đọc to cho chị Nguyên văn ca cuốn sách chị đang đọc dở đi, từ chàng đầu tới chàng cuối luôn nha.
- ASR2 cũ: Em đọc to cho chị Nguyen Van cái cuốn sách chị đang đọc với đi, từ trang đầu tới trang cuối luôn nha.
- Call (45.98): (rỗng)
- Nhận xét: Đọc to cả cuốn sách: không có tool tương ứng, rỗng có lẽ đúng (hoặc nên báo không hỗ trợ).

**E07. public_0174** · ✗ rỗng sai
- Nghe: `afplay "$A/public_0174/public_0174.wav"`
- W-PM: Lịch sang tiếng Anh giúp tôi câu này, với Long Na và Yến đã cập nhật ở cửa họp chiều nay, với xong thì lưu vào ghi chú, đặt tên là chuẩn bị họp nhé.
- ASR2 cũ: Đặt xong thì nhắn giúp tôi câu này với Long Năng bảy trăm ngàn từ Cloud Channel này, để xong ghi chú đặt tên là chuẩn bị gọi nhé.
- Call (45.98): (rỗng)
- Nhận xét: Dịch câu sang tiếng Anh rồi lưu ghi chú; cả 2 ASR đều nghe hỏng phần đầu.

**E08. public_0462** · ✗ rỗng sai · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0462/public_0462.wav"` · cả hội thoại: `for f in "$A/public_0462"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Thôi nóng muốn kho hồi nãy, coi nó xài chừng gì là bỏ một vẻ vô dở cho tôi.
- ASR2 cũ: Thôi nấu món kho hồi nãy, coi nó xài trứng gì, rồi bỏ một vỉ vô dở cho tôi.
- Call (45.98): (rỗng)
- Call bản 35.50: recipes.get(recipe_id="rcp_663"); grocery.search(query="trứng"); grocery.add_to_cart(product_id="gro_4410", quantity=1)
- Nhận xét: W-PM nghe hỏng (“nóng muốn kho”, “chừng gì”); ASR2 nghe đúng hơn và bản cũ gọi 3 call hợp lý.

**E09. public_0455** · ✗ rỗng sai
- Nghe: `afplay "$A/public_0455/public_0455.wav"`
- W-PM: Con ơi, trưa ni cô hỏi số một ba năm lê dựng, muốn lên ngủ Hằng Sơn biến chùa thì đón xe buýt luôn con.
- ASR2 cũ: Con ơi, trên Nico ở số một Panama dẫn quán lên ngũ hành sơn Viên chùa thì đón xe buýt mô quanh.
- Call (45.98): (rỗng)
- Nhận xét: Hỏi xe buýt từ 135 Lê Duẩn(?) lên Ngũ Hành Sơn; lời chép hỏng tên địa điểm.

**E10. public_0341** · ✓ rỗng đúng · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0341/public_0341.wav"` · cả hội thoại: `for f in "$A/public_0341"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Dược rồi, quy định nguyên như thế, không hài làm gì thêm luôn em.
- ASR2 cũ: Được rồi, cứ định nguyên như thế, khỏi làm gì thêm rồi em.
- Call (45.98): (rỗng)
- Nhận xét: Người dùng bảo không làm gì thêm, rỗng là đúng.

**E11. public_0559** · ✗ rỗng sai · có 1 lượt lịch sử
- Nghe: `afplay "$A/public_0559/public_0559.wav"` · cả hội thoại: `for f in "$A/public_0559"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Giờ rồi, bảo hiểm hai con cái cho hổng phải chở cái răng, khu chỗ ở chợ rồi giữ bên kẹo giờ hồi nãy nghen.
- ASR2 cũ: Dọn rồi, bảy giờ hai con tách chứ không phải chừ cái răng, huỷ chỗ ở chợ rồi giữ bên kia, giờ hồi nãy nghen.
- Call (45.98): (rỗng)
- Call bản 35.50: parking.end_session(session_id="park_02"); parking.find(near="phố Bảy Hồng"); parking.reserve(lot_id="lot_405", from_time="2026-12-06T09:00:00+07:00", hours=3)
- Nhận xét: Huỷ bãi gần chợ và giữ bãi khác cùng giờ; W-PM nghe hỏng, bản cũ có 3 call đúng hướng.

**E12. public_0424** · ✗ rỗng sai
- Nghe: `afplay "$A/public_0424/public_0424.wav"`
- W-PM: Em ơi, tôi sắp đi ngủ rồi, em bật cái chống chọn dùm nhà lên cho tôi nhé, dạo này anh phối mất trống luôn.
- ASR2 cũ: Em ơi, tối sắp tiếng ngủ rồi, em bật cái trong trộm trong nhà lên cho tôi nhé, dạo này phô mai mất trộm luôn.
- Call (45.98): (rỗng)
- Nhận xét: “bật chống trộm” bị nghe thành “chống chọn”; lẽ ra bật an ninh nhà.

**E13. public_0229** · ✗ rỗng sai
- Nghe: `afplay "$A/public_0229/public_0229.wav"`
- W-PM: Xoá hộ tớ cái tin nhắn giá làm nhân viên Đồng Đài Gân hàng, rồi giùm người ta đọc mão tay pay giùm anh nhé.
- ASR2 cũ: Xoá hộ tôi cái tin nhắn xã làm nhân viên tổng đài ngân hàng, kiểu dùm người ta đọc mã OTP giùm mình nhé.
- Call (45.98): (rỗng)
- Nhận xét: Xoá tin nhắn lừa đảo đòi mã OTP; W-PM nghe “mão tay pay” (ASR2 nghe đúng “mã OTP”).

**E14. public_0515** · ✗ rỗng sai · có 2 lượt lịch sử
- Nghe: `afplay "$A/public_0515/public_0515.wav"` · cả hội thoại: `for f in "$A/public_0515"/*.wav; do echo "$f"; afplay "$f"; done`
- W-PM: Máu nào đang lỗ thì bán quách đi. À khoan, đừng bán, chừng nào nói lên lại bằng giá tôi mua thì bảo tôi.
- ASR2 cũ: Máy nào đang lỗ thì bán mất đi, khoan đừng bán, trừ nào nó lên lại bằng giá tôi mua thì báo tôi.
- Call (45.98): (rỗng)
- Call bản 35.50: stocks.get_portfolio(); stocks.set_price_alert(symbol="Vitech", price=134450, direction="above")
- Nhận xét: “Mã nào đang lỗ… báo khi lên lại giá mua”: W-PM nghe “Máu nào”; bản cũ đặt cảnh báo giá.

**E15. public_0538** · ✗ rỗng sai
- Nghe: `afplay "$A/public_0538/public_0538.wav"`
- W-PM: Thứ bảy này anh ra Nha Trang gặp client, em đặt giùm hai vé tàu buổi sáng nha, chuyến mấy giờ thì hỏi anh chứ.
- ASR2 cũ: Tối bảy này anh đang nhờ Trang gặp Claire, em đặt dùm hai vé tàu buổi sáng nha, chuyến bây giờ thì hỏi anh trước.
- Call (45.98): (rỗng)
- Call bản 35.50: train_bus_tickets.my_bookings(); sys.ask_missing_info(tool_name="train_bus_tickets.book", params=["trip_id"])
- Nhận xét: Lời chép TỐT (đặt 2 vé tàu sáng thứ bảy đi Nha Trang, hỏi giờ). Lẽ ra tìm vé + hỏi. Lỗi LLM.

## Kiểm tra rò rỉ: đã kiểm file nào, kiểm thế nào

### ASR W-PM (PhoWhisper-medium, full fine-tune, epoch 4)
- Đầu vào thật của job train: `outputs/kaggle/v22b-asr-whisper-small-01/launch/source-read/asr-source-receipt.json` (danh sách 5083 file kèm sha256). Ngoài code (`scripts/`, `src/`, `pins.json`), dữ liệu chỉ gồm `data/asr_train.jsonl`, `data/asr_dev.jsonl` và `data/audio/train_*/train_*.wav`. **Không có đường dẫn nào là public.**
- sha256 của `outputs/handoff/v22/asr-data/asr_train.jsonl` và `asr_dev.jsonl` trên máy **trùng** với receipt, tức là đúng file đã upload.
- 1545 `source_id` đều là `train_*`. Cả 5036 câu text đều có nguyên văn trong `train/train.jsonl` gốc (0 câu lạ).
- **Audio:** tính sha256 của cả 1933 wav public và so với 5036 hash trong receipt thì **0 trùng**. Wav train gốc so với wav public cũng 0 trùng.
- Có 40 câu ngắn trùng chữ giữa text train ASR và lời chép public, nhưng cả 40 câu đều có sẵn trong train.jsonl gốc. Đó là câu chung do BTC lặp lại, kiểu "Ừ, cảm ơn em nhé", không phải rò rỉ.
- Metadata `outputs/handoff/v22/asr-final-wpm-epoch4.json` ghi `training_scope: ASR_TRAIN4502; ASR_DEV534 held out`. Log epoch 4 có CER dev 6.63%, khớp nhau.

### LLM C2-c1178
- Lần chạy public đọc adapter từ `v21-c2-seg05` (`outputs/kaggle/v22b-c1178-wpm-public-p0-01/launch/source-read/0/`).
- Đã giải mã `bundle/messages.jsonl` và `bundle/config.json` trong `kaggle/jobs/<job>/plan.local.json` của **cả chuỗi**: v21-c2-seg01, seg01-r02, seg02, seg02-r02, seg03, seg04, seg05, cộng warm-start `v20-i13-lr-b-01` và baseline cha `v20-g1-b-02`.
- **Id:** chỉ có `train_N`, các biến thể `b1v193-train_N` và `b6v193-train_N` (noisy/replay sinh từ train), và dữ liệu tổng hợp `u2scale-*`, `u2pilot-*`, `fc44-*`. **Không có id `public_*`.**
- Chuỗi `public_0001/0008/0123` chỉ xuất hiện trong docstring của thư viện `zaic_tools` do BTC phát. Đó là ví dụ dùng API, không phải dữ liệu train.
- **Text:** so mọi tin user/assistant trong messages với (a) lời chép public của cả W-PM lẫn ASR2 và (b) câu trả lời assistant trong history public. Có 38 câu trùng nguyên văn ở seg05, nhưng **cả 38 đều có trong train.jsonl gốc**. Kiểm thêm theo cụm 8 từ: mọi cụm 8 từ chung với public đều có trong train.jsonl, tức là **0 cụm chỉ có ở public** (seg05, seg01, i13).
- Dữ liệu tổng hợp U2 (noisy) sinh bằng `scripts/v19_program_tasks.py`, có `input_policy: "catalog/code and program-invented fixtures only; no public examples"`. Script chỉ đọc tool catalog và code runtime. Catalog là đầu vào chính thức BTC phát (tên tool/tham số), không phải nhãn. Mình chưa kiểm chính xác job đó dùng catalog train hay public.
- **Chưa kiểm:** các arm wave-2, crossfit W-PM và W-PL đang chạy (không dùng trong bản 45.98).
