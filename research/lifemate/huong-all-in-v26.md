# v26: một hướng all-in đến lúc nộp (bản 2, đã duyệt 15/11 00:44)

Prompt 4 lane: `lifemate/v26/codex-v26-{A,B,C,D}.md`. Bạn duyệt cả hai tầng và yêu cầu không để GPU trống: G1 chạy 6 arm (a–f).

Lập CN 15/11/2026 khoảng 01:40 giờ VN. Hạn: **cổng đóng thứ 2 16/11 23:59**; tar cuối giao bạn lúc 21:00, upload trước 23:00. Còn 7 lượt public (2 hôm nay, 5 thứ 2) và 1 lượt test Docker mỗi ngày.

Nguồn đọc trực tiếp trên Mac: trace public của F4-final 54,46 (`outputs/kaggle/v25a-f4-0163eab2c0-both-01/collected/p{0,1}/public.traces.jsonl`, 634 mẫu), input public shard 0 (317 mẫu), code tool BTC `public_test/zaic_tools/apps/*.py`, code agent `src/lifemate/native_agent.py`, hợp đồng suy luận v24A. Mình đọc tay khoảng 80 trace có dùng app mới và tự chấm từng mẫu theo phán đoán (không có nhãn public, nên đây là ước lượng, không phải điểm).

## 0. Kết luận

1. **Không có đường nào lên 90 trong 42 giờ.** Mình đã tìm kỹ; lý do ở mục 2. Bước nhảy có căn cứ lớn nhất mình thấy là **khoảng +6 đến +10** (lên 60–64), lạc quan +12. Nói rõ để bạn quyết với kỳ vọng đúng.
2. **Chỗ sai lớn nhất:** ASR nghe sai tên riêng / tên sự kiện / mã tàu, rồi agent đem nguyên văn đi tìm. Tool tìm kiếm của BTC so khớp theo chuỗi con, nên chỉ sai một chữ là ra **rỗng**, và agent bỏ cuộc (hỏi lại hoặc dừng). Lỗi này dồn vào app mới.
3. **Hướng all-in: "Grounding chịu nhiễu ASR".** Gồm hai tầng đánh cùng một gốc lỗi:
   - **Tầng 1, controller (không train):** khi tìm ra rỗng thì tự tìm lại bằng truy vấn ngắn hơn, rồi truy vấn rỗng (BTC trả cả danh sách), cho model chọn trong danh sách. Thêm bảng ngày. Xong trong sáng CN.
   - **Tầng 2, train (rủi ro cao, lợi cao):** fine-tune tiếp F4-final trên dữ liệu "tên bị nghe sai → tìm rỗng → tìm lại → chọn đúng", lấy lỗi ASR **thật** từ cặp (gold, transcript W-PM crossfit) trên 5.036 clip train, cộng mẫu chống "ghi thừa". Chạy CN 07:00 → CN 22:00, chấm public thứ 2 sáng.
4. **Nhánh SFT của bạn Bảo: dừng.** Pipeline nhóm đã là vòng lặp tool thật với `<tool_call>` native, train trên toàn bộ dữ liệu. Nhánh đó là bản nhỏ hơn của cùng thiết kế. Arm KB (base + toàn bộ dữ liệu) cũng dừng để lấy GPU cho tầng 2.
5. Rủi ro mất điểm: thấp. F4-final 54,46 luôn là phương án lùi; mọi thay đổi đều có cờ bật/tắt.

## 1. Phân tích lỗi bản 54,46

### 1.1 Đếm toàn bộ 634 mẫu (theo hành vi, không nhãn)

| Nhóm | Số mẫu | Có call tìm kiếm ra rỗng | Hỏi lại | Hỏi lại ngay sau tìm rỗng | Không gọi gì |
|---|---:|---:|---:|---:|---:|
| Có gọi tool app mới | 280 | **49 (17,5 %)** | 32 | **24** | 0 |
| Chỉ gọi app cũ | 354 | 21 (5,9 %) | 63 | 8 | 34 |

So với nhãn train: chỉ 0,3 % mẫu có tìm kiếm rỗng. Translator trả nguyên văn (không dịch được) ở 10 mẫu. Không mẫu nào bị timeout ở 50 s trên T4; 38 mẫu quá 27,5 s trên T4 (grader A30 nhanh hơn khoảng 2–3 lần).

### 1.2 Đọc tay ~80 mẫu app mới: các kiểu sai

| Kiểu sai | Ví dụ thật trong trace | Ước tỷ lệ trong các mẫu sai |
|---|---|---:|
| **ASR sai tên → tìm rỗng → bỏ cuộc** | 0189 "gói kịch ngày mưa" → `event_tickets.search` rỗng → hỏi lại; 0257 "Ngày hội sách Thủ Đô" rỗng; 0259 "Gốm sứ Đà Nẵng" rỗng; 0289, 0311, 0253; 0199 "MinhCompact" tìm 4 lần đều rỗng; 0238 "Đại Sơn"; 0240 "Slim K75" | ~35 % |
| **ASR sai từ thường làm đổi ý** | 0219 "ghi lý do là giao nhầm hàng" thành "giao giùm Hằng" → gửi chat thừa; 0197 "đổi sang thứ hai" thành "đặt hai độ sáng" → sửa lịch thừa; 0196 "một quả bí đỏ" thành "một bài" → số lượng 400 | ~25 % |
| **Chọn sai trong danh sách / suy luận** | 0241 user muốn mắc ca, model lấy hạt điều; 0284 SE5 nhưng chọn trip_10; 0283 hội thảo 13:30 nhưng lịch ghi 15:30 + gửi chat thừa; 0260/0320 chọn sai bãi | ~25 % |
| **Ghi thừa** (thêm send/update không được yêu cầu) | 0219, 0283, 0197 | gộp ở trên; làm state sai → 0 điểm |
| **Translator không dịch được vì ASR sai câu** | 0197, 0302 | ~10 % |

Điểm mấu chốt: ở các mẫu app mới mà tìm kiếm **có** kết quả, model 4B làm khá tốt, kể cả khi ASR sai chữ (0198 "yến mật" vẫn chọn đúng yến mạch; 0261 sạc dự phòng đúng; 0255 "bú yếu mặt" vẫn trừ đúng yến mạch). Tức là **model biết sửa lỗi ASR khi được nhìn thấy danh sách**; nó chỉ thua khi tool trả rỗng.

### 1.3 Vì sao tool trả rỗng (đọc code BTC)

- `event_tickets.search`: so khớp **chuỗi con** trên name/category/venue. Truy vấn dài hoặc sai một chữ là rỗng; truy vấn rỗng trả **mọi** sự kiện.
- `grocery/ecommerce/recipes/pantry` (`_shop_match.py`): chuỗi con, nếu không thì cần trùng ít nhất nửa số từ; truy vấn rỗng hoặc `*` trả tất cả.
- `train_bus_tickets.search`, `flights.search`: lọc theo ngày/loại; bỏ ngày/loại thì trả mọi chuyến giữa hai thành phố.
- `translator.translate`: tra từ điển trong state sau khi bỏ dấu và dấu câu; câu ASR sai thì trả nguyên văn.

Tức là BTC thiết kế sẵn một lối "lấy cả danh sách". Agent của mình không bao giờ dùng lối đó vì trong nhãn train gần như không có tìm kiếm rỗng.

## 2. Các hướng đã cân nhắc

| Hướng | Kết luận | Lý do |
|---|---|---|
| SFT từ base (nhánh bạn Bảo) | Bỏ | Đã có vòng lặp tool thật; ít dữ liệu hơn; chưa train bước nào |
| ASR tốt hơn (model lớn hơn) | Bỏ | Ngân sách < 6B đã dùng 5,95B; không có ASR tiếng Việt < 2B nào tốt hơn PhoWhisper-large đã fine-tune |
| Fine-tune ASR bằng TTS tiếng nói tổng hợp | Bỏ trong 42 giờ | Giấy phép giọng TTS tiếng Việt chủ yếu NC; bài báo cho thấy lợi lớn chủ yếu ở miền mới nhưng cần nhiều giờ sinh audio + train ASR + kiểm parity; lỗi chính lại là tên riêng, không phải từ vựng chung ([2501.12501](https://arxiv.org/abs/2501.12501)) |
| LLM sửa lỗi từ N-best của ASR ([HyPoradise 2309.15701](https://arxiv.org/abs/2309.15701)) | Bỏ | Cần train lại với input N-best, beam search tốn thời gian ASR, không kiểm được trên A30 trước thứ 2 |
| Biasing Whisper bằng danh sách thực thể (prompt Whisper với tên lấy từ tool) | Bỏ | Danh sách thực thể chỉ hợp lệ khi lấy qua tool, mà model đã tự sửa tốt khi thấy danh sách; tốn thêm một lần ASR |
| Nhiều lần chạy rồi bỏ phiếu theo state | Bỏ | Gấp 3 thời gian LLM, không đo được trên A30; mẫu quá giờ thành 0 |
| **Grounding chịu nhiễu ASR (controller + train)** | **Chọn** | Đánh đúng lỗi lớn nhất đo được; không phụ thuộc app cụ thể nên sang private được; có phương án lùi |

Lý do không có đường tới 90: khoảng 25 % mẫu sai là do ASR làm đổi nghĩa từ thường (không phải tên), chỉ sửa được bằng ASR tốt hơn, mà đường đó không đủ thời gian. Các đội > 90 nhiều khả năng có ASR tốt hơn hẳn trên giọng nói tự nhiên; khoảng cách đó không lấp được trong 42 giờ.

## 3. Thiết kế

### Tầng 1, controller (cờ, mặc định tắt)

| Cờ | Hành vi |
|---|---|
| `recover_empty_search` | Sau call đọc ra danh sách rỗng hoặc `done=false` "không tìm thấy": (1) gọi lại với truy vấn rút gọn (bỏ từ đệm, giữ 1–2 từ khóa dài nhất); (2) nếu vẫn rỗng, gọi với truy vấn rỗng. Tàu/xe/máy bay: bỏ `date`, `type`. `stocks.get_quote` không thấy → `stocks.get_portfolio`. Tối đa 2 lần nới cho mỗi call gốc, không bao giờ tự sinh call ghi. |
| `date_table` | Bảng ngày luôn có trong prompt: hôm nay thứ mấy, mai, mốt, thứ 2–CN tuần này/tuần sau, 14 ngày tới. |
| `untranslated_fallback` | Khi `translator.translate` trả nguyên văn, nhắc model dùng bản dịch của chính nó cho bước sau (chuỗi lưu có so khớp gần đúng). |

Call đọc thừa chỉ làm giảm F1 của mẫu đó, không làm state sai, nên mặt trái nhỏ.

### Tầng 2, train "G1 grounding" từ F4-final

- Dữ liệu (CPU, sinh từ train, **không chạm public**):
  1. Lấy cặp (gold, transcript W-PM crossfit) trên 5.036 clip train, căn chỉnh để rút ra lỗi ASR thật trên tên riêng / số / mã (bảng thay thế).
  2. Với các mẫu train có call search: thay tên trong transcript bằng bản nghe sai, chạy ToolEnv thật để search gốc ra rỗng, ghép trajectory: search sai → rỗng → controller nới → danh sách → model chọn đúng ID gold → tiếp như gold. Mục tiêu ≥ 1.500 trajectory.
  3. Mẫu chống ghi thừa: transcript có cụm vô nghĩa do ASR (lấy từ chính lỗi crossfit) mà gold không có call ghi tương ứng.
  4. Trộn với dữ liệu F4 gốc 70/30 để không quên.
- Train: tiếp từ F4-final, LR bằng nửa lần cuối của F4, 2 arm (G1a có mẫu chống ghi thừa, G1b không), mỗi arm 2 seed nếu đủ account.
- Cổng: A152 không giảm quá 1,0 so với F4-final cùng cờ; số mẫu tìm rỗng-bỏ-cuộc trên public giảm.

## 4. Timeline (giờ VN)

| Giờ | Việc | Lane |
|---|---|---|
| CN 01:40–02:30 | Bạn dừng 4 lane, dán 4 prompt v26 | bạn |
| 02:30–06:30 | Code 3 cờ controller, unit test, chạy lại offline trên trace F4-final để đếm số mẫu kích hoạt | D |
| 02:30–07:00 | Sinh dữ liệu G1 (bảng lỗi thật từ crossfit, trajectory qua ToolEnv), kiểm không có chuỗi public | A (C kiểm) |
| 06:30–10:00 | A152 + file public **F4-final + 3 cờ** (2 shard song song) | D |
| 07:00–22:00 | Train 6 arm G1a–G1f | A |
| ~10:30 | **CN-4: F4-final + 3 cờ** | bạn nộp |
| 10:30–14:00 | Sửa luật nới theo trace CN-4 (luật chung theo loại tool, không theo từng mẫu); file public bản sửa | D |
| ~15:00 | **CN-5:** CN-4 ≥ 55,5 → bản sửa; CN-4 < 54,0 → chỉ `recover_empty_search` để biết phần nào hại | bạn |
| CN 18:00 | Docker test hôm nay = S1 an toàn (như đã có) | B |
| CN 21:00 | **Đóng băng code controller.** B đưa 3 cờ vào ảnh cuối, cờ đọc từ file config | B |
| CN 22:00–T2 08:00 | Collect G1, A152, file public các arm G1 + cờ; B dựng S2-pre (F4-final + cờ) xong 06:00 | A, B |
| T2 ~09:00 | **T2-1, T2-2 = 2 arm G1 tốt nhất + cờ** | bạn |
| T2 sáng | **T2-3: F5-final + cờ** (kiểm cờ không chỉ hợp F4); T2-4 = output ảnh Docker nếu cần kiểm parity; T2-5 = arm G1 thứ ba hoặc soup 2 arm tốt nhất | bạn |
| T2 14:00 | **Chọn trọng số cuối** (G1 nếu hơn F4+cờ ≥ 0,5, không thì F4-final + cờ) | A |
| T2 14:00–20:30 | Đổi trọng số trong ảnh (đã tập dượt ≤ 3 giờ), parity 634, C kiểm; 20:30 không build lại nữa; S2-pre giao bạn từ 12:00 làm dự phòng | B, C |
| T2 21:00 | Giao tar cuối; bạn upload trước 23:00, cổng đóng 23:59 (lượt test Docker duy nhất của thứ 2) | B, bạn |

## 5. GPU

- A: 4–6 account cho G1 (lấy cả acc5/acc7 của KB khi dừng KB), phần còn lại cho file public.
- D: 2–3 account cho A152 và public của controller.
- B: acc18–20 cho parity Docker.
- Không mở arm train nào khác.

## 6. Bốn lane

| Lane | Việc mới | Dừng |
|---|---|---|
| A | Sinh dữ liệu G1, train G1a/G1b, file public G1 | W2a, W2b, F4-c, F5syn, soup |
| B | S1 test CN; ảnh cuối = trọng số chọn T2 09:00 + 3 cờ | S2/S3 cũ |
| C | Kiểm độc lập: dữ liệu G1 không có chuỗi public, diff mỗi file public, thời gian, rehearsal private | synth cũ |
| D | Code + chỉnh 3 cờ controller, A152, public controller | KB, R, cards |

## 7. Rủi ro

- Tầng 1 có thể giúp ít hơn ước tính nếu model chọn sai trong danh sách dài. Đo bằng số mẫu tìm rỗng-bỏ-cuộc (mốc 32) và điểm CN-4.
- Tầng 2 có thể làm hỏng hành vi đã tốt (train muộn, ít thời gian kiểm). Cổng A152 và lượt public trước khi đưa vào Docker.
- Thời gian: grader là RTX 5090 32 GB, nhanh hơn T4 nhiều; mỗi lần nới thêm một bước sinh khoảng 1–3 s trên T4; phải đếm số mẫu quá 27,5 s, nếu tăng > 10 thì giới hạn còn 1 lần nới.
- Ước tính tỷ lệ lỗi ở mục 1.2 dựa trên ~80 mẫu mình chấm tay, sai số lớn.
