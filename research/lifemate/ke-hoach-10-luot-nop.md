# Kế hoạch 10 lượt nộp public còn lại (15/11 và 16/11)

Lập lúc thứ 7 14/11/2026, 21:10 giờ VN; bạn duyệt "Áp dụng toàn bộ" lúc 21:14 và đã sửa vào prompt chính 4 lane (đánh dấu [v25.1]). Số liệu đọc trực tiếp từ máy Mac (`outputs/handoff/v22/PUBLIC.md`, `A-NOW.md`, `B-NOW.md`, `D-NOW.md`, `A2D.json`, `C2A.json`) lúc 20:57–21:05.

## 0. Tóm tắt

- Còn 10 lượt: 5 lượt Chủ nhật, 5 lượt thứ 2. Lượt không dùng trong ngày là mất.
- **Chủ nhật:** 4 lượt đầu nộp đủ 4 model cuối (F4, F4syn, F5, F5syn) để biết cùng lúc ba điều: dòng F4 hay F5, dữ liệu sinh thêm có giúp không, train thêm có giúp không. Lượt thứ 5 dành cho model train nối của ô thắng.
- **Thứ 2:** nộp 4 file ngay khi bạn dậy (trước 07:30): model cuối của đợt train Chủ nhật, file KB của lane D, soup tốt nhất, và một file khác hướng. Lượt thứ 5 giữ lại cho file đến muộn hoặc để kiểm tra Docker.
- **Mọi lượt có ảnh hưởng đến Docker phải nộp trước 09:00 thứ 2** (muộn nhất 12:30). Sau giờ đó điểm số không còn đổi được bản Docker.
- Chênh lệch dưới khoảng 2 điểm giữa hai file khác nhau nhiều là chưa đủ tin (xem mục 2). Vì vậy chọn bản cuối theo **cả dòng** chứ không theo một file may mắn, và khi các file sát nhau thì ưu tiên soup.
- ASR đã chốt: W-PL học cả 5.036 clip, epoch 4. Lane B đã đóng mọi thử nghiệm ASR (hai file mới có 59 và 55 câu rỗng, đều tệ hơn mốc 53), nên **cả 10 lượt đều dành cho LLM**.

## Cập nhật Chủ nhật 00:20 (sau 2 lượt đầu)

| Lượt | File | Điểm | So với 52,35 |
|---|---|---:|---:|
| CN-1 | F4-final | **54,46** (BEST mới) | +2,11 |
| CN-2 | F4syn-final | 53,99 | +1,64 |

- Cả hai file dòng F4 đều trên BEST cũ, nên theo luật ở mục 3 **dòng F4 được tin**. Train thêm có lợi. Dữ liệu sinh thêm trên cặp F4 cho −0,47, nằm trong sai số, chưa kết luận.
- Còn 3 lượt Chủ nhật. **CN-3 = F5-final**, nộp trước và xem điểm. **CN-4 đổi thành có điều kiện:** F5-final từ 53,46 trở lên thì nộp F5syn-final như cũ; dưới 53,46 thì nộp soup tốt nhất của dòng F4 (ưu tiên soup(F4-final, F4syn-final), nếu chưa có thì soup(F4, F4s)). **CN-5 = F4-c** (nhánh train nối của F4-final) nếu qua pilot.
- Lane A làm thêm soup(F4-final, F4syn-final): hai file này cùng dòng, cùng trên BEST, chỉ giống nhau 56 %, nên soup của chúng có dư địa hơn soup(F4, F4s), và không phải đổi gì trong Docker.
- Lane B dựng sẵn bản Docker S2 với F4-final trong đêm Chủ nhật (54,46 đã vượt ngưỡng 52,85).
- **Ý ghép hai model theo kiểu dự phòng: bỏ.** Với F4-final làm gốc, trong 34 mẫu rỗng chỉ có 3 mẫu model khác trả lời được, tối đa +0,5 điểm. Bỏ phiếu giữa ba model thì đổi 45 câu trả lời, nhưng phải chạy LLM ba lần mỗi mẫu trong giới hạn 30 giây và giới hạn tham số, trong khi thứ 2 chỉ có một lượt test Docker. Soup là cách ghép không rủi ro nên dùng soup.

## 1. Hiện trạng lúc 21:05 thứ 7

BEST public 52,35 = F5-c1646 + W-PL all e4 (53 câu rỗng, 60 câu kết thúc bằng hỏi lại). Mọi file dưới đây dùng cùng ASR đó, nên điểm chỉ khác nhau do LLM.

| File | Trạng thái | Rỗng (mốc 53) | Hỏi lại (mốc 60) | Giống BEST |
|---|---|---:|---:|---:|
| **F4-final** (c6188) | sẵn sàng 20:24 | 34 | 95 | 45,9 % |
| **soup(F4, F4s)** | sẵn sàng 20:57 | 32 | 93 | 46,2 % (giống F4-final 71,6 %) |
| **F4syn-final** | đang chạy file public, dự kiến 22:30–23:30 | | | |
| **F5-final** (c4554) | file public **xếp hàng trên Kaggle từ 18:37, chưa chạy** | | | |
| **F5syn-final** | model còn đang train (acc8), file sớm nhất khoảng 01:00–03:00 | | | |
| F4-lr-half-final | đang chạy file public | | | |
| Nhánh nối W2a | F4-c, F4syn-c đang train; F5-c, F5-S50 **xếp hàng**; F5syn-c chờ F5syn-final | | | |
| KB (lane D, train từ model gốc + tool cards) | đoạn 1 đang chạy, file khoảng 21:00 Chủ nhật | | | |
| R (lane D, tự train theo phần thưởng) | đang sửa lỗi lấy mẫu, chưa chắc có file | | | |

Đã đóng, không còn xin lượt: K0 và K1 của lane D (thử tool cards trên model gốc cho 23,16 so với 24,01 khi không có cards), hai file ASR của lane B.

Hai điều cần biết trước khi nộp:

1. **F4-final ít câu rỗng hơn hẳn (34 so với 53) nhưng hỏi lại nhiều hơn hẳn (95 so với 60).** So với BEST, có 35 mẫu đổi từ "gọi tool" sang "hỏi lại" và 22 mẫu rỗng nay có nội dung. File cũ C2-c1178 cũng hỏi lại nhiều (88) và được 49,06 với cùng ASR. Vì vậy chưa thể đoán F4-final hơn hay kém 52,35; phải nộp mới biết. Mình không suy ra điểm từ các con số này.
2. **Các job của dòng F5 đang kẹt hàng đợi Kaggle hơn 2 tiếng** (file public F5-final, nhánh nối F5-c và F5-S50). Nếu không xử lý, sáng Chủ nhật có thể chưa có file F5 nào, trong khi F5 là dòng của BEST hiện tại. Mục 6 có cách xử lý.

## 2. Ba điều quyết định cách dùng lượt

**a) Sai số của điểm public.** Bộ public có 634 mẫu, mỗi mẫu đáng khoảng 0,16 điểm. Hai file khác nhau ở một nửa số mẫu (như F4-final so với BEST) thì chênh lệch điểm giữa chúng có sai số chuẩn khoảng 2 điểm; hai file giống nhau khoảng 70 % thì khoảng 1,5 điểm. Đây là ước lượng từ tỉ lệ mẫu khác nhau, chưa đo bằng nhãn. Hệ quả:

- Hơn nhau dưới 2 điểm: chưa kết luận được file nào tốt hơn trên private.
- Hơn nhau từ 3 điểm: tin được.
- Ở giữa: tin khi **nhiều file cùng dòng cùng nói một điều** (ví dụ F4 và F4syn đều trên 52,35).
- Nộp 10 file rồi lấy file cao nhất thì file đó thường có một phần may mắn. Điểm private của nó nhiều khả năng thấp hơn mức chênh public cho thấy.

**b) Không tốn lượt cho hai file gần giống nhau.** Hai file giống nhau trên 70 % thì điểm chỉ khác nhau trong vùng sai số, nộp cả hai không biết thêm gì. Mỗi nhóm gần giống chỉ nộp một đại diện; khi phải chọn thì giữ soup (ổn định hơn và là bản sẽ ship).

**c) Điểm chỉ có giá trị nếu đến trước một quyết định.**

| Quyết định | Hạn | Cần điểm của |
|---|---|---|
| Đợt train cuối W2b xuất phát từ đâu, có dùng dữ liệu sinh thêm không | Chủ nhật 10:00, muộn nhất 12:00 | 4 model cuối, và nhánh nối của ô thắng nếu kịp |
| Lane B dựng sẵn Docker với LLM nào trong đêm Chủ nhật | Chủ nhật tối | BEST mới trong ngày |
| `final_llm`: LLM vào Docker bản cuối | **thứ 2 09:00**, muộn nhất 10:00 | mọi file thứ 2 |
| Đổi LLM phút chót | thứ 2 12:30 | file đến muộn, phải hơn `final_llm` ít nhất 1,0 |
| Bản Docker nào dùng lượt test duy nhất của thứ 2 | thứ 2 14:00–16:00 (bản đổi phút chót: 18:00) | so sánh file do Docker sinh ra với file đã có điểm |

## 3. Chủ nhật 15/11: 5 lượt

### Bốn lượt đầu: đủ 4 ô của bảng 2×2

| | Không có dữ liệu sinh thêm | Có dữ liệu sinh thêm (SYNTH) |
|---|---|---|
| **Dòng F4** (LR 2,5e-5) | **CN-1: F4-final** (đã có) | **CN-2: F4syn-final** |
| **Dòng F5** (LR 5e-5, dòng của BEST) | **CN-3: F5-final** | **CN-4: F5syn-final** |

Vì sao nộp cả 4 thay vì 3 file rồi mới quyết như lịch cũ: mỗi cặp so sánh đơn lẻ có sai số khoảng 2 điểm, quá lớn để dựa vào một cặp. Bảng 2×2 cho mỗi câu hỏi **hai cặp so sánh**, sai số giảm còn khoảng 1,4 điểm:

- Dòng nào tốt hơn = trung bình (F4, F4syn) trừ trung bình (F5, F5syn).
- SYNTH có giúp không = trung bình (F4syn, F5syn) trừ trung bình (F4, F5).
- Train thêm có giúp không = F5-final so với 52,35 (cùng dòng, cùng ASR, chỉ khác số bước train), cộng thêm việc cả 4 file nằm trên hay dưới 52,35.

**Thứ tự nộp theo file nào có trước:**

- **00:05 (nếu bạn còn thức):** F4-final và F4syn-final, thêm F5-final nếu đã xong. Không cần thức chỉ để nộp.
- **Khi bạn dậy, muộn nhất 08:00:** các file còn lại trong 4 file. Báo điểm cho lane A ngay.
- File nào đến **10:30** vẫn chưa có thì bỏ ô đó, lượt chuyển xuống danh sách dự phòng ở cuối mục này.

### Lượt thứ 5 (CN-5), nộp trong khoảng 10:30–11:30 nếu kịp

Gọi ô cao nhất trong 4 file là ô thắng.

| Tình huống sau 4 lượt đầu | CN-5 nộp gì | Vì sao |
|---|---|---|
| Ô thắng cao hơn 52,35 | **Nhánh nối W2a của ô thắng** (F4-c, F4syn-c, F5-c hoặc F5syn-c) | Train thêm đang có lợi; nhánh nối là ứng viên BEST mới và là điểm xuất phát tốt nhất cho W2b |
| Không file nào hơn 52,35, nhưng SYNTH có lợi (trung bình hai cặp > 0) | **F5-S50** (F5-final + 50 % dữ liệu sinh thêm) | Hướng duy nhất còn dấu hiệu tăng |
| Không file nào hơn 52,35 và SYNTH không có lợi | **soup(F4, F4s)** (đã có sẵn), hoặc soup(F5-c1646, F5-final) nếu lane A kịp làm | Train thêm không giúp; soup là phép thử rẻ còn lại |

Nếu file CN-5 đến sau 12:00, W2b vẫn khởi động đúng 12:00 từ file có điểm cao nhất lúc đó; CN-5 vẫn nộp trong ngày để làm ứng viên cho thứ 2.

**Danh sách dự phòng Chủ nhật** (dùng khi một ô thiếu file, hoặc đến 21:00 vẫn còn lượt): nhánh nối của ô đứng nhì → soup(F4, F4s) → F5-S50 → nhánh nối bất kỳ đã qua pilot → F4-lr-half. Không để mất lượt nào.

### Mỗi kết quả Chủ nhật dẫn đến việc gì

| Kết quả | Kết luận | Việc tiếp theo |
|---|---|---|
| Một ô hơn 52,35 từ 3 điểm trở lên | Tin được ngay | W2b xuất phát từ ô đó (hoặc nhánh nối của nó nếu CN-5 cao hơn). Lane A ghi `best_llm_now` để lane B dựng sẵn Docker trong đêm |
| Ô cao nhất hơn 52,35 dưới 3 điểm, và file cùng dòng của nó cũng trên 52,35 | Tin được dòng đó | Như trên |
| Ô cao nhất hơn 52,35 dưới 3 điểm, file cùng dòng lại dưới 52,35 | Chưa phân biệt được | W2b chạy cả hai dòng (GPU còn dư); S1 (52,35) vẫn là bản an toàn |
| Cả 4 file dưới 52,35 | Train thêm không giúp hoặc gây hại | Không train nối nữa. W2b chỉ còn nhánh "F5-c1646 + SYNTH 50 %" nếu SYNTH có lợi; nếu không thì chỉ làm soup. Nhiều khả năng S1 là bản cuối |
| Hiệu ứng SYNTH từ +1,5 trở lên | SYNTH giúp | Mọi nhánh W2b dùng SYNTH |
| Hiệu ứng SYNTH từ −1,5 trở xuống | SYNTH hại | Bỏ SYNTH khỏi W2b |
| Hiệu ứng SYNTH ở giữa | Chưa rõ | W2b chạy một nhánh có và một nhánh không |

## 4. Thứ 2 16/11: 5 lượt

File của đợt W2b và các soup xong khoảng 01:30 thứ 2; file KB của lane D khoảng 21:00 Chủ nhật.

**Bốn lượt nộp khi bạn dậy, muộn nhất 07:30** (lane A gửi danh sách lúc 00:15 và 07:00):

| Lượt | File | Trả lời điều gì |
|---|---|---|
| T2-1 | Model cuối tốt nhất của W2b (file có điểm cao nhất của Chủ nhật, train thêm một đợt) | Ứng viên chính cho `final_llm` |
| T2-2 | **KB của lane D** nếu đã đăng ký trước 00:00 thứ 2 và qua các cổng kiểm tra. Nếu không có: file xếp kế tiếp | Phép đo bạn yêu cầu: train lại từ model gốc kèm tool cards so với train nối |
| T2-3 | **Soup tốt nhất** của dòng thắng (ưu tiên soup của hai seed W2b, sau đó soup của hai file có điểm cao nhất cùng dòng) | Bản ổn định nhất, nhiều khả năng là bản ship |
| T2-4 | File **khác hướng nhất** trong số còn lại: nhánh W2b có SYNTH, file R của lane D, hoặc dòng đứng nhì train nối. Chọn file ít giống ba file trên nhất | Thêm một hướng độc lập thay vì thêm một file gần giống |

Khi thiếu lượt vì có nhiều ứng viên: giữ soup, bỏ file đơn cùng dòng.

**Lượt thứ 5 (T2-5) giữ lại**, dùng theo thứ tự:

1. Trước 12:30: một file đến muộn có khả năng hơn `final_llm` ít nhất 1,0 (nhánh W2b xong trễ, file R của lane D).
2. Buổi chiều: file do mã nguồn Docker bản cuối sinh ra, **chỉ khi nó khác file đã có điểm quá 3 mẫu** (3 mẫu tương đương tối đa 0,5 điểm; lane B đã đo nửa đầu của S1 trùng 317/317 mẫu, nên nhiều khả năng không cần lượt này).
3. Nếu đến 20:00 vẫn chưa dùng: nộp file chưa có điểm mà bạn muốn biết nhất. Lượt này không đổi Docker, chỉ để có số liệu cho báo cáo.

**So với lịch v25:** soup không còn nằm ở lượt "trước 20:00". Điểm đến sau 09:00 không vào được `final_llm`, nên soup phải nộp cùng đợt sáng.

## 5. Từ điểm số đến bản Docker

ASR cố định là W-PL all e4 trong mọi trường hợp. Chỉ LLM thay đổi.

| Tình hình lúc 09:00 thứ 2 | `final_llm` | Docker |
|---|---|---|
| Không file nào đạt 52,85 | F5-c1646 | **S1 là bản cuối.** Lane B dùng cả thứ 2 để kiểm tra, không dựng bản mới |
| File của lane A (đơn hoặc soup) đạt từ 52,85 | file đó | **S2** = S1 chỉ thay trọng số LLM, cùng mã nguồn, cùng ASR. Dựng 09:00–18:00, đối chiếu từng dòng với file đã có điểm |
| File có tool cards (KB) cao nhất | KB **chỉ khi hơn file không-cards tốt nhất ít nhất 1,0** | S2 phải thêm đường xử lý tool cards và file cards. Rủi ro đóng gói cao hơn nên đòi mức chênh cao hơn |
| File đến muộn hơn `final_llm` ít nhất 1,0 trước 12:30 | file đó (`final_llm_late`) | Chỉ đổi nếu lane B niêm phong và kiểm tra xong trước 18:00 |

Luật chọn khi các file sát nhau (**đề xuất nới vùng hoà từ 0,5 lên 1,0** vì sai số ở mục 2): các file trong vòng 1,0 điểm so với file cao nhất được coi là ngang nhau; chọn theo thứ tự (1) dòng có ít nhất hai file trên BEST cũ, (2) soup, (3) model có train dữ liệu app mới (SYNTH), vì 410/634 mẫu public dính app mới và private nhiều khả năng cũng vậy, (4) ít mẫu chạy quá 30 giây hơn.

Ba luật cứng:

- **Không ship model chưa có điểm public.**
- **Docker phải tái tạo đúng file đã có điểm** (khác tối đa 3 mẫu). Khác nhiều hơn thì tìm nguyên nhân trước; chỉ khi không kịp sửa mới dùng T2-5 để đo, và nếu điểm thấp hơn thì quay về S1.
- **S1 (52,35) luôn tồn tại và đã kiểm tra xong** trước khi bất kỳ bản nào khác được cân nhắc.

**Upload Docker (bạn xác nhận 14/11 21:14: portal cho 1 lần test solution mỗi ngày).**

- **Chủ nhật: dùng lượt test của ngày cho S1** ngay khi lane B báo đã niêm phong và lane C kiểm tra xong (dự kiến sáng Chủ nhật). Việc này cho hai thứ: một bản an toàn 52,35 đã nằm trên portal, và biết chắc Docker của mình chạy được trên máy BTC. Kết quả test (chạy được hay lỗi, có điểm hay log gì) báo lại cho lane B.
- **Thứ 2: chỉ có đúng một lượt, dành cho bản cuối.** Không có chuyện thử S2 rồi nộp lại. Vì vậy chỉ upload S2 khi nó đã qua đối chiếu đủ 634 mẫu và lane C đồng ý; nếu chưa đạt thì không upload gì, S1 của Chủ nhật đứng làm bản cuối.
- Đây cũng là lý do model có tool cards cần hơn 1,0 điểm mới được ship: nó đổi đường xử lý trong Docker mà không còn lượt nào để thử trên máy BTC.
- Mình vẫn giả định bản nộp sau cùng là bản được tính. Nếu portal chọn theo cách khác, báo mình.

## 6. Rủi ro và dự phòng

| Rủi ro | Xử lý |
|---|---|
| Job dòng F5 kẹt hàng đợi Kaggle (đang xảy ra) | Lane A chạy thêm một bản y hệt của file public F5-final trên một cặp tài khoản đang rảnh, không huỷ bản đang xếp hàng; bản nào xong trước thì dùng. GPU còn dư, lượt nộp mới hiếm. Tương tự cho F5-c và F5-S50 nếu đến 22:00 vẫn chưa chạy |
| Sáng Chủ nhật chưa có file F5 nào | Nộp cặp F4 trước; ô F5 chờ đến 10:30; quá giờ thì lượt chuyển sang danh sách dự phòng. W2b lúc 12:00 xuất phát từ file có điểm cao nhất |
| Bạn không nộp được lúc 00:05 | Không sao. Mọi mốc chỉ cần điểm trước 08:30 Chủ nhật và trước 09:00 thứ 2 |
| Cả 4 model cuối đều kém 52,35 | S1 là bản cuối; lượt thứ 2 dùng cho KB, soup và nhánh SYNTH 50 % |
| KB không kịp đăng ký trước 00:00 thứ 2 | T2-2 chuyển cho file xếp kế tiếp; KB vẫn có thể dùng T2-5 trước 12:30 |
| File Docker khác file nghiên cứu | Luật 3 mẫu ở mục 5 |
| S1 lỗi khi test trên máy BTC vào Chủ nhật | Lane B sửa ngay, ưu tiên số một. Lượt test thứ 2 dành cho bản đã sửa; LLM mới chỉ đi kèm nếu dùng đúng mã nguồn đã sửa đó |

## 7. Việc của bạn

| Khi | Việc |
|---|---|
| Đêm nay, 00:05 Chủ nhật (tuỳ chọn) | Nộp F4-final, F4syn-final, và F5-final nếu đã có |
| Chủ nhật, lúc dậy, trước 08:00 | Nộp nốt các file trong 4 file cuối. Báo điểm cho lane A |
| Chủ nhật, khi lane B báo S1 xong | **Upload Docker S1** (lượt test solution của Chủ nhật). Báo kết quả test cho lane B |
| Chủ nhật 10:30–11:30 | Nộp CN-5 theo danh sách lane A gửi. Báo điểm |
| Chủ nhật 21:00 | Kiểm tra đã dùng đủ 5 lượt; còn thì nộp file dự phòng |
| Thứ 2, lúc dậy, trước 07:30 | Nộp 4 file T2-1 đến T2-4. Báo điểm |
| Thứ 2 09:00 | Lane A chốt `final_llm` |
| Thứ 2 trước 12:30 | T2-5 nếu có file đến muộn |
| Thứ 2 14:00–16:00 | Upload Docker bản cuối (lượt test duy nhất của thứ 2), chỉ khi lane B và C báo đạt. Nếu có bản đổi phút chót thì chờ đến 18:00. Nếu S2 không đạt: không upload, S1 đứng |

File đã sẵn sàng trên Mac, thư mục `/Users/bao/Documents/ChatGPT/zaic/outputs/public/`:

- `v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl` (F4-final)
- `v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl` (soup, dự phòng)

## 8. Khác gì so với lịch v24/v25

1. F4syn-final có lượt chắc chắn (trước đây chỉ nộp nếu F5syn hơn F5). Đủ bảng 2×2.
2. Thứ tự theo file có trước: cặp F4 đi trước vì file F5 đang trễ.
3. soup(F4, F4s) rời lượt CN-4, xuống danh sách dự phòng: nó giống F4-final 71,6 % nên điểm sẽ nằm trong vùng sai số của F4-final.
4. Thứ 2: bốn lượt nộp trước 07:30; soup không còn ở lượt "trước 20:00".
5. Vùng hoà nới từ 0,5 lên 1,0; thêm tiêu chí "dòng có hai file cùng trên BEST"; file có tool cards cần hơn 1,0 mới được ship.
6. Lượt kiểm tra Docker chỉ dùng khi khác quá 3 mẫu.

Không đổi: ngưỡng dựng S2 (52,85), hạn `final_llm` 09:00 thứ 2, luật file đến muộn (+1,0 trước 12:30), mốc niêm phong 18:00 thứ 2, lượt T2-2 cho KB.

## 9. Còn mở

- Đã trả lời: portal cho 1 lần test Docker mỗi ngày (xem mục 5). Còn chưa rõ: bản được tính là bản nộp sau cùng hay bản bạn tự chọn, và lần test có trả về điểm hay không.
- Giới hạn 5 lượt mỗi ngày là mình hiểu từ các ngày trước. Nếu thực tế là 10 lượt dùng tuỳ ý trong hai ngày thì nên dồn thêm lượt sang thứ 2 sáng; báo mình để chỉnh.
