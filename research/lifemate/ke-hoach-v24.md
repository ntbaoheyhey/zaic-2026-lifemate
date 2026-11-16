# LifeMate v24: rà soát 3 lane và kế hoạch đến hạn 16/11 (bản chờ duyệt)

Viết lúc thứ 7 14/11/2026 12:30 (giờ VN), sau khi đọc trực tiếp trên Mac: `outputs/handoff/v22/` (A-NOW, B-NOW, C/C-NOW, PUBLIC.md, RESULTS.jsonl 271 dòng, B2A/A2B/C2A/A2C, runbook A/B, các verdict pilot, C-FINAL, c11 và phần mở rộng, synth-intake, sổ claim Kaggle), 3 prompt chính `research/lifemate/codex-v23-{A,B,C}.md` (trùng từng byte với bản trong project), tài liệu Docker chính thức của BTC, `lifemate-tong-hop`, và 2 thread trước. Chỉ đọc, không đụng job hay file của lane nào.

Mọi giờ trong file là giờ VN. Chưa viết prompt mới: phần 10 nói rõ sẽ sửa gì vào 3 prompt chính sau khi bạn duyệt.

---

## 0. Tóm tắt một trang

**Đang ở đâu.** BEST public **52.35** (F5-c1646 α1 + W-PL all5036 e4, ghi 11:21 hôm nay). Trong 36 giờ tăng từ 35.50 lên 52.35: ASR đóng góp khoảng +13.6 (ASR2 → W-PM → W-PL → W-PL học cả 5.036 clip), LLM đóng góp khoảng +3.5 (C2 → F5). Còn **10 lượt nộp public** (mình hiểu là 5 Chủ nhật + 5 thứ 2), hôm nay hết lượt.

**Đánh giá thẳng.**
1. Đòn bẩy ASR gần cạn. Mọi cách sửa lúc suy luận của C đều trượt (C1–C6), augmentation trượt, TTS bị đóng vì giấy phép. Còn 3 việc nhỏ: W-PL thêm 2 epoch LR thấp (đang chạy), W-PM all (đang chạy file public), và beam search khi giải mã (chưa thử).
2. Phần còn lại nằm ở LLM. Với chữ đúng, LLM chỉ đạt khoảng 71–77 trên app cũ, public 52. Số câu rỗng (53/634 = 8,4%) đã về gần mức tự nhiên của train (7,2%), nên "giảm câu rỗng" không còn là mỏ điểm chính. Lỗi còn lại là sai tham số, thiếu bước, chọn sai tool, nhất là trên 11 app mới (410/634 mẫu).
3. Có 3 câu hỏi LLM chưa ai trả lời bằng điểm public, và cả 3 sẽ có file tối nay: train tiếp F5 có tăng không, dữ liệu tổng hợp của C (115 nghìn dòng) có tăng không, công thức F4 hay F5.
4. **Rủi ro lớn nhất không phải điểm public mà là Docker.** Thứ hạng cuối tính trên private test chạy bằng Docker. Stack đang BEST (W-PL + F5) **chưa từng được đóng gói**; gói duy nhất đang có là stack cũ 35.50. Tổng tham số 5,955 tỷ, chỉ cách trần 6 tỷ 45 triệu. Hạn đóng băng là thứ 2 23:59.
5. Lane C đã sinh thừa dữ liệu (mỗi lần train chỉ lấy khoảng 3.900 dòng trong 115 nghìn). Bạn của bạn chưa gửi batch nào.

**Hướng đề xuất (3 lane chạy song song).**
- **A (LLM):** tối nay làm file public cho 4 model cuối của đợt 1, đồng thời chạy tiếp ngay 5 nhánh nối (không chờ điểm, vì GPU dư còn thời gian thì thiếu). Chủ nhật dùng 5 lượt để chốt hướng, chạy đợt cuối trước 12:00, thứ 2 09:00 chốt `final_llm`.
- **B (ASR rồi chuyển sang đóng gói):** chốt 3 việc ASR còn lại trước Chủ nhật 12:00. **Từ 18:00 hôm nay đóng gói bản an toàn S1 = đúng stack 52.35** (cần lệnh riêng của bạn, xem phần 9). Thứ 2 đóng gói bản cuối S2.
- **C (đổi vai):** dừng sinh dữ liệu đại trà, chuyển sang kiểm thử độc lập cho Docker (tìm lỗi làm sập hoặc mất điểm trên private), hồ sơ tái lập huấn luyện mà BTC yêu cầu, và so sánh nhanh từng file public mới để A xếp lượt nộp.

**Kỳ vọng thật.** Không có số đo nào cho thấy đạt 90 trước 16/11. Vùng mình kỳ vọng sau kế hoạch này là 55–60 public. Mục tiêu 90 vẫn giữ như bạn yêu cầu, nên mọi bước đều chọn theo mức tăng public lớn nhất mà vẫn nộp được Docker đúng hạn.

---

## 1. Trạng thái thật lúc 12:15 thứ 7 14/11

### 1.1 Điểm public (bạn báo, ghi trong PUBLIC.md)

| File (LLM + ASR) | Rỗng/634 | Public | Ghi chú |
|---|---:|---:|---|
| C2-c1178 + ASR2 | 100 | 35.50 | mốc trước khi đổi ASR |
| C2-c1178 + W-PM e4 | 65 | 45.98 | ASR +10.48 |
| C2-c1178 + W-PM e6 | 60 | 47.06 | |
| C2-c1178 + W-PL e4 | 59 | 47.54 | |
| C2-c1178 + W-PL all5036 e4 | 55 | 49.06 | `asr_final` hiện tại |
| F5-c1646 + W-PM e4 | 64 | 49.68 | LLM +3.70 so với C2 cùng ASR |
| **F5-c1646 + W-PL all5036 e4** | **53** | **52.35** | **BEST**, 60 mẫu kết thúc bằng hỏi lại, 0 timeout@50s, 0 lỗi chạy |

Hai mức tăng cộng dồn gần đủ: ASR tốt hơn cho +3.08 trên C2 và +2.67 trên F5. Hai file F4-seg1 và F3-seg1 (ASR W-PM e4, 39 và 31 câu rỗng) đã có nhưng chưa từng nộp, nên chưa biết F4 hay F5 tốt hơn.

Lưu ý về tự chấm: A152/H150/H20 không dự đoán được public (W-PM: A152 báo +1,5, public +10,5). Các nhánh F và W-PL all đã học cả bộ dev nên A152 của chúng bị thổi phồng. Tín hiệu miễn phí duy nhất đáng tin: **giữ nguyên LLM, đổi ASR thì số câu rỗng giảm là public tăng** (đúng ở mọi lần đo: 5 file trên C2, 2 file trên F5). Không dùng số câu rỗng để so hai LLM khác nhau.

### 1.2 Lane A (LLM, Qwen3-4B-Instruct-2507, LoRA r64, α1)

- **14 job train đang chạy**, tất cả xong trong hôm nay:

| Nhánh | Là gì | Acc | Xong |
|---|---|---|---|
| F4syn | F4-seg1 + dữ liệu tổng hợp (≤30%), noisy W-PM | acc10 | 16:34 |
| D1, D5, D2 | nhánh đối chứng bỏ bộ dev (không ship) | acc1, 5, 2 | 17:11–17:21 |
| F4-lr-half | F4 với LR 1,25e-5 | acc7 | 17:23 |
| F4, F3, F5, F4s | đoạn 2 của 4 nhánh ship (học toàn bộ dữ liệu) | acc15, 12, 11, 21 | 18:23–18:42 |
| D4, D3 | cặp đối chứng của F4, F3 | acc16, 14 | 18:24–18:26 |
| D1-seed2, D5-seed2 | seed thứ hai của nhánh đối chứng | acc9, 18 | 21:24–21:37 |
| **F5syn** | F5-c1646 + dữ liệu tổng hợp, số bước gần bằng F5 đoạn 2 | acc8 | 21:31 |

- Công thức: F3 = gold + bản chép lỗi ASR; F4 = F3 + 700 mẫu chương trình cho app mới và che tên tool, LR 2,5e-5; F5 = F4 với LR 5e-5 (bước mạnh hơn); F4s = F4 seed khác (để trộn trọng số với F4).
- Pilot: 8 đạt (D1, D2, D5, F4-lr-half, F4syn lần 2, F5syn, D1-seed2, D5-seed2), 2 trượt và đã đóng (F4w = F4 với noisy W-PM, D4i), D2-seed2 đang chạy.
- **F5syn pilot** so với đối chứng cùng số bước: SYNTH_HOLD 95,5 so với 92,0; A152 76,2 so với 71,3; rỗng 11 so với 13. Tín hiệu tốt nhưng đo trên dữ liệu đã học, chưa có điểm public.
- Mã trộn trọng số (soup) đã sẵn, đủ test. Cặp đo public: acc3+acc4 và acc6+acc17, mỗi file khoảng 1,6 giờ.
- Prompt v23-A còn ghi BEST 49,68 và "11 lượt"; lane đã tự cập nhật trong A-NOW nhưng prompt chính chưa sửa.

### 1.3 Lane B (ASR)

- `asr_final` = **W-PL all5036 e4** (PhoWhisper-large fine-tune toàn bộ 5.036 clip train, 1,543 tỷ tham số, BSD-3). CER trên 534 clip giữ lại: ASR2 12,9% → W-PM e4 6,63% → W-PM e6 6,02% → W-PL e4 5,52%.
- **Tổng tham số với LLM: 5.954.729.216, dưới 6 tỷ đúng 45 triệu.** Không ghép thêm được ASR thứ hai.
- Lỗi hết bộ nhớ trên T4 đã sửa (commit 4166941f): 195 mẫu thử, 5 lỗi cũ còn 0, 192/192 bản chép không đổi.
- Thời gian trên T4 (file BEST): p50 11,5 s, p95 26,9 s, max 40,7 s; **14 mẫu vượt 30 s**, 0 mẫu vượt 50 s. Máy chấm chính thức là **RTX 5090 32 GB** (không phải A30), giới hạn 30 s/mẫu; chưa đo được trên máy đó.
- Đang chạy: file public F5-c1646 + W-PM all e6 (acc20, xong trước 15:25); pilot W-PL thêm epoch 5–6 ở LR 5e-6 (acc19).
- Đã đóng: augmentation (epoch 2 CER 7,03% > ngưỡng 7,0), TTS từ vựng (giấy phép không rõ), mọi candidate của C.
- Đóng gói: **chỉ có Solution #1 cũ** (C2-c1178 + ASR2 = stack 35,50; tar 13,27 GiB đã niêm phong, trên Mac chưa thấy ghi nhận upload). Stack mới dùng Whisper thay Qwen3-ASR nên phần ASR trong Docker phải viết lại.

### 1.4 Lane C (CPU)

- C1–C6 (phân cụm lỗi ASR, tiền xử lý audio, snap, fusion, context bias): **không cái nào qua cổng dev**, không giữ flag nào. Phát hiện đáng nhớ: trên 5.036 clip giữ lại, W-PM làm hỏng 134/779 tham số chữ (17%), riêng tên riêng 83/411 (20%). ASR vẫn là nguồn mất điểm đáng kể ở tên và số.
- Phân tích câu rỗng (c11 và phần mở rộng): 100% câu rỗng có bản chép bình thường và không timeout, tức LLM tự dừng. Trong 64 câu rỗng của F5: 16 là người dùng rút lại, 4 đã làm rồi, 4 thiếu chức năng, 19 là yêu cầu app mới bị bỏ, 13 là yêu cầu app cũ bị bỏ. Nhiều câu rỗng là đúng.
- Dữ liệu tổng hợp: **50 batch, 114.794 dòng** (34 tool của 11 app mới, sinh bằng chương trình, chạy lại trên ToolEnv, khoảng 30% có bản nhiễu ASR), kiểm tay 20/20 mỗi batch, không rò dữ liệu test. A đã ghim 49 batch (111.588 dòng). Batch c52 đang sinh. **Bạn của bạn: 0 batch.**
- Điểm cần lưu ý: model chưa học dữ liệu này đã đạt 91,8–92 trên SYNTH_HOLD, tức dữ liệu khá dễ; sinh thêm cùng kiểu gần như không thêm thông tin.

### 1.5 Tài khoản Kaggle

20 acc dùng được (acc1–acc21, **cấm acc13**), mỗi acc 30 giờ từ 07:00 sáng nay. Đến 19:00 tối nay mỗi acc train đã dùng khoảng 11–12 giờ, còn khoảng 18 giờ; tổng còn khoảng 300 giờ GPU cho Chủ nhật và thứ 2. **GPU không phải giới hạn; thời gian tường và số lượt nộp mới là giới hạn.**

### 1.6 Luật và mốc (không đổi)

- Chỉ α1; không gán nhãn hay dùng public/private để train; kiểm rò trước mọi bàn giao; mọi thử nghiệm mới phải pilot 1–2 giờ có tiêu chí rõ rồi mới chạy dài; không acc nào rảnh quá 1 giờ khi có việc; mỗi lane một vòng kiểm tra 15 phút; không đóng gói khi chưa có lệnh riêng; giữ đĩa Mac (đang trống 255 GiB, sàn 80).
- LLM < 5 tỷ, tổng < 6 tỷ tham số; offline; 30 s/mẫu; context 16.384 token; model phát hành trước 26/10/2026.
- Docker đóng băng **thứ 2 16/11 23:59**. Private test 20–23/11. Theo tài liệu đã ghi nhận: nộp Docker tối đa 2 lần, lần cuối được tính. BTC yêu cầu trong Docker có `predict.sh`, notebook đo thời gian (kết quả notebook phải giống hệt `submission.jsonl`), và thư mục `training_code/` kèm đường dẫn tải dữ liệu và model để tái lập.

---

## 2. Câu hỏi còn mở (mỗi lượt nộp trả lời đúng một câu)

| Mã | Câu hỏi | File trả lời | Có lúc |
|---|---|---|---|
| Q1 | Train tiếp công thức đang BEST có tăng không? | F5-final + W-PL all, so với 52,35 | tối nay ~20:15 |
| Q2 | Dữ liệu tổng hợp 11 app có tăng public không? | F5syn-final, so với F5-final (số bước gần bằng nhau) | tối nay ~23:15 |
| Q3 | Công thức F4 (LR thấp, train dài) hay F5? | F4-final | tối nay ~20:15 |
| Q4 | Trộn trọng số (soup) có lợi không? | soup(F4, F4s), sau đó soup 2 model tốt nhất | tối nay ~21:00 |
| Q5 | Còn ASR nào hơn W-PL all e4? | file của B trên cùng LLM, **chỉ xin lượt khi số rỗng ≤ 50** (mốc 53) | chiều tối nay |
| Q6 | Thêm một chu kỳ LR thấp hoặc tăng tỉ lệ dữ liệu tổng hợp có tăng nữa không? | các nhánh nối W2a | Chủ nhật ~11:00 |
| Q7 | Docker có ra đúng điểm của file nghiên cứu không? | chạy đúng mã nguồn Docker trên 634 mẫu rồi so từng dòng với file đã có điểm; chỉ tốn lượt nếu khác | Chủ nhật sáng (S1), thứ 2 trưa (S2) |

---

## 3. Kế hoạch lane A (LLM)

| Lúc | Việc | Tiêu chí / đầu ra |
|---|---|---|
| Thứ 7 16:35–18:45 | Thu từng job trong 30 phút sau khi xong. Làm file public cho checkpoint **cuối** (không phải checkpoint giữa) của: F4syn (16:40), F5 và F4 (18:30), soup(F4, F4s) (19:00), F5syn (21:35). Thêm 2 cặp đo từ các acc vừa rảnh (acc1+acc2, acc5+acc7). | Cả 5 file sẵn trước 23:30, kèm số rỗng, số hỏi lại, số mẫu > 30 s |
| Thứ 7 16:45–21:45 | **Đợt nối W2a, chạy ngay không chờ điểm** (trên chính acc của nhánh cha, ≤ 10,5 giờ, cosine mới với nửa LR): F4syn-c, F5-c, F4-c, F5syn-c, và một nhánh mới **F5-S50** (F5-final + dữ liệu tổng hợp 50%, lấy mẫu mới từ toàn bộ batch đã ghim). | Checkpoint đầu (~1,5 giờ) là pilot: A152 ≥ nhánh cha − 1,0, rỗng ≤ cha + 2, SYNTH_HOLD ≥ cha − 2. Trượt thì dừng, trả acc |
| Chủ nhật 00:05 | Đưa bạn 3 file: F5-final, F5syn-final, F4-final. Sáng đưa file thứ 4 theo luật ở phần 6. | Q1, Q2, Q3 |
| Chủ nhật 09:30 | W2a xong. **Chỉ làm file public cho nhánh nối thuộc dòng thắng** (tối đa 2 file); nhánh thuộc dòng thua thì dừng. | Lượt thứ 5 của Chủ nhật |
| Chủ nhật ≤ 12:00 | **Đợt cuối W2b** (tối đa 4 nhánh, ≤ 10,5 giờ, xong trước 23:00), xuất phát từ checkpoint có điểm public cao nhất: (i) cùng công thức, seed 2, để trộn; (ii) nếu Q2 thắng: thêm toàn bộ dữ liệu tổng hợp ở tỉ lệ thắng; (iii) dòng về nhì. Nếu Q1 và Q6 cho thấy train thêm không tăng: W2b chỉ còn seed để trộn. | Pilot như W2a |
| Chủ nhật 23:00 – thứ 2 01:30 | File public cho các model cuối của W2b và soup 2 model tốt nhất. | Sẵn trước 02:00 thứ 2 |
| **Thứ 2 09:00** (muộn nhất 10:00) | Ghi `final_llm` vào A2B: điểm public cao nhất. Hoà trong 0,5 thì ưu tiên model có học dữ liệu app mới, rồi soup, rồi ít mẫu > 30 s hơn. Không gì vượt thì giữ BEST cũ. | Một dòng báo bạn |
| Thứ 2 sau đó | Không train nữa. Trả lời B trong 30 phút, chạy đối chiếu B yêu cầu, viết bảng tổng kết. | |

Bỏ khỏi kế hoạch: file public cho nhánh D (không ship, không đáng một lượt), nối tiếp seed D, F3 (không có dữ liệu app mới), mọi hướng đã đóng trong v23.

Tuỳ chọn có hạn giờ: đào mẫu khó. Tối nay dùng 1 acc rảnh chạy F5-c1646 bằng chữ đúng trên khoảng 5.000 nguồn tổng hợp, C lọc các mẫu model làm sai để W2b ưu tiên chúng. Chỉ dùng nếu gói mẫu khó sẵn trước Chủ nhật 09:00; trễ thì bỏ.

## 4. Kế hoạch lane B (ASR, rồi đóng gói)

| Lúc | Việc | Tiêu chí / đầu ra |
|---|---|---|
| Thứ 7 đến 18:00 | (1) Thu file F5-c1646 + W-PM all e6, báo số rỗng. (2) W-PL LR thấp: pilot đạt thì chạy đến epoch 6, xuất, làm file public với F5-c1646. (3) Pilot beam search (≤ 1 giờ GPU): W-PL e4 bản giữ-lại, beam 5 so với greedy trên 534 clip dev. | (3) đạt nếu CER giảm ≥ 0,3 điểm hoặc ít tham số hỏng hơn mà thời gian vẫn ổn; khi đó làm file public beam 5. Mọi file ASR chỉ xin lượt khi rỗng ≤ 50 |
| **Thứ 7 18:00 – Chủ nhật 08:00** (cần lệnh đóng gói của bạn) | **Đóng gói S1 = F5-c1646 α1 + W-PL all5036 e4 + bản sửa bộ nhớ**, đồng hồ cứng 30 s. Trong lúc build: chạy đúng mã nguồn Docker trên **cả 634 mẫu public** bằng T4 (acc19/acc20, thêm acc18 từ 21:40) và so từng dòng với file 52,35. | Giống ≥ 98% mẫu, phần khác chỉ do đồng hồ 30 s; chạy 2 lần cho kết quả giống hệt (yêu cầu notebook của BTC); smoke CPU 3 mẫu không mạng; tar + MD5 + SUBMIT.md; bảng tham số 5,955 tỷ |
| Chủ nhật 08:00–09:00 | Giao S1 cho C kiểm độc lập, rồi báo bạn đường dẫn tar. | C trả lời GO hoặc NO-GO |
| **Chủ nhật 12:00** | Chốt `asr_ship` (sớm hơn mốc 18:00 của v23). Dừng mọi thử nghiệm ASR. | Một dòng báo bạn |
| Chủ nhật chiều | Sửa các lỗi C tìm ra. Diễn tập "đổi trọng số LLM" để S2 build trong ≤ 3 giờ. Giữ sẵn stack dự phòng nhỏ (W-PM all, tổng 5,18 tỷ) phòng khi phải hạ ASR. | |
| Thứ 2 09:00–13:00 | Build S2 = `final_llm` + `asr_ship`, đối chiếu 634 mẫu, smoke. | Chỉ thay S1 nếu stack cuối hơn stack S1 **≥ 1,0 điểm public** và qua đủ kiểm tra |
| Thứ 2 13:00–14:00 | C kiểm S2. 14:00 giao bạn. | Bạn bắt đầu upload trước 16:00 |
| Thứ 2 18:00 | **Không build lại sau giờ này.** Lỗi thì giữ S1. | |

## 5. Kế hoạch lane C (đổi vai: kiểm thử Docker, hồ sơ, phân tích)

| Lúc | Việc | Đầu ra |
|---|---|---|
| Thứ 7 13:00 | Giao xong c52 rồi **dừng sinh đại trà**. Chỉ sinh tiếp batch có mục tiêu khi A yêu cầu trong A2C. Vẫn kiểm thư mục incoming 15 phút một lần phòng bạn của bạn gửi. | |
| Thứ 7 đến 22:00 | **Bộ diễn tập private test** trên CPU (ASR và LLM giả lập): dựng thư mục test giả đúng cấu trúc BTC rồi chạy mã nguồn Docker qua các ca: không lịch sử, 12 lượt lịch sử, thiếu hoặc hỏng file wav, clip rất dài, app và tool chưa từng thấy trong catalog, context vượt 16.384 token, mẫu ném lỗi giữa chừng. | Luôn ghi đúng 1 dòng mỗi mẫu, không sập, lỗi mẫu nào thì mẫu đó rỗng, không đọc mạng, không đường dẫn cứng, catalog đọc từ thư mục test. Báo lỗi cho B qua C2B |
| Mỗi file public mới + 20 phút | So với file BEST không cần nhãn: tỉ lệ mẫu trùng hệt, rỗng và hỏi lại theo nhóm app. | A dùng để xếp lượt; file trùng ≥ 97% với file đã có điểm thì không đáng nộp |
| Chủ nhật 09:00 | Kiểm độc lập tar S1: MD5, `docker load`, không chứa dữ liệu test, không lộ thông tin tài khoản, chạy 3 mẫu. | GO / NO-GO gửi bạn |
| Chủ nhật 10:00 | **Hồ sơ tái lập** (BTC bắt buộc): lệnh, cấu hình, seed, chuỗi job của LLM (I13 → C2 → F5 → …) và của W-PL all; URL và mã băm dữ liệu, model; giấy phép, ngày phát hành, số tham số; biên bản "không có dữ liệu test" cho toàn bộ đầu vào train kể cả dữ liệu tổng hợp. | Bản nháp cho S1; bản cuối sau `final_llm` |
| Thứ 2 13:00–14:00 | Kiểm S2 như S1. | GO / NO-GO, rồi dừng |

## 6. Lịch 10 lượt nộp

| Lượt | Khi | File | Trả lời |
|---|---|---|---|
| CN-1 | CN 00:05 | F5-final + W-PL all | Q1 |
| CN-2 | CN 00:05 | F5syn-final + W-PL all | Q2 |
| CN-3 | CN 00:05 | F4-final + W-PL all | Q3 |
| CN-4 | CN sáng | Nếu CN-2 > CN-1: F4syn-final. Ngược lại: soup(F4, F4s) | Q2 lặp lại ở dòng F4, hoặc Q4 |
| CN-5 | CN ~13:00 | File tốt hơn theo luật: nhánh nối W2a của dòng thắng, hoặc file ASR của B nếu rỗng ≤ 50 | Q6 hoặc Q5 |
| T2-1 | T2 00:05 | Model cuối tốt nhất của W2b | ứng viên `final_llm` |
| T2-2 | T2 00:05 | soup 2 model tốt nhất | Q4 |
| T2-3 | T2 sáng, trước 08:00 | Model W2b thứ hai, hoặc file ASR còn lại | |
| T2-4 | T2 trước 13:00 | File do mã nguồn Docker S2 sinh ra, **chỉ nộp nếu khác file đã có điểm** | Q7 |
| T2-5 | T2 trước 20:00 | Dự phòng: phá thế hoà, hoặc đo stack dự phòng W-PM all | |

Luật chung: file ASR của B luôn dựng trên LLM có điểm cao nhất lúc đó, để lượt nào cũng có cơ hội thành BEST. Lượt không dùng trong ngày là mất, nên cuối ngày còn lượt thì nộp file xếp kế tiếp. Nếu bạn không nộp được lúc 00:05 thì nộp lúc dậy; kế hoạch không phụ thuộc vì W2a đã chạy sẵn, chỉ W2b cần điểm trước 10:00 Chủ nhật.

## 7. Phân bổ tài khoản

| Nhóm | Tài khoản | Việc |
|---|---|---|
| A, train tối nay (W2a) | acc8, acc10, acc11, acc15 + 1 acc rảnh cho F5-S50 | mỗi acc còn ≥ 18 giờ, đủ cho 10,5 giờ |
| A, train Chủ nhật (W2b) | chọn trong acc1, 2, 5, 7, 9, 12, 14, 16, 21 | mỗi acc còn khoảng 18 giờ |
| A, đo public | acc3+acc4, acc6+acc17; thêm acc1+acc2, acc5+acc7 từ 17:30 | 1,6 giờ mỗi file |
| B | acc19, acc20; lấy lại acc18 lúc 21:40 | ASR, đối chiếu mã nguồn Docker |
| C | không dùng GPU | |
| Cấm | acc13 | |

## 8. Rủi ro

| Rủi ro | Mức | Cách chặn |
|---|---|---|
| Stack BEST chưa từng đóng gói, hạn thứ 2 23:59 | cao nhất | S1 build từ tối nay, giao sáng Chủ nhật; S2 chỉ thay khi hơn ≥ 1,0 và qua kiểm tra; sau 18:00 thứ 2 không build |
| Docker sập hoặc ra khác trên private | cao | Đối chiếu 634 mẫu bằng đúng mã nguồn Docker; bộ diễn tập của C; C kiểm tar độc lập |
| Tổng tham số 5,955 tỷ sát trần 6 tỷ | vừa | Bảng đếm bảo thủ trong SUBMIT.md; giữ sẵn stack W-PM all (5,18 tỷ) |
| 14 mẫu > 30 s trên T4, chưa đo trên RTX 5090 | vừa thấp | RTX 5090 nhanh hơn T4 nhiều lần; Docker có hạn nội bộ 27 s trả về các call đã làm; ghi thời gian từng mẫu ở mọi lần chạy |
| Train thêm làm giảm điểm (quên app mới) | vừa | Q1 đo ngay lượt đầu; mọi nhánh nối có pilot; luôn giữ checkpoint có điểm cao nhất làm gốc |
| Dữ liệu tổng hợp không giúp public | vừa | Q2 đo ngay; không giúp thì bỏ khỏi W2b |
| Chọn model theo public rồi lệch trên private | thấp vừa | Hoà thì ưu tiên model học dữ liệu app mới và soup |
| Bạn không nộp được ban đêm | thấp | W2a không chờ điểm |
| Lane quên ngữ cảnh khi khởi động lại | vừa | Mỗi lane một file prompt tự đủ, có mục R |

## 9. Cần bạn quyết

1. **Duyệt hướng này** (để mình sửa vào 3 prompt chính).
2. **Lệnh đóng gói S1 từ 18:00 hôm nay** cho lane B. Đây là thay đổi lớn nhất so với v23 và cần lệnh riêng của bạn theo đúng luật bạn đặt. Lý do: stack 52,35 chưa có Docker, và đóng gói sớm một ngày là cách duy nhất để còn thời gian sửa nếu hỏng.
3. Bạn đã nộp Docker lần nào lên portal chưa, và portal cho mấy lần? Nếu còn đủ 2 lần: upload S1 Chủ nhật làm bản an toàn, S2 thứ 2. Nếu chỉ còn 1 lần: S1 chỉ là bản diễn tập và dự phòng, chỉ upload một lần duy nhất vào thứ 2.
4. Đồng ý đổi vai lane C (dừng sinh dữ liệu đại trà, chuyển sang kiểm thử Docker và hồ sơ) hay muốn C tiếp tục sinh dữ liệu?

## 10. Sau khi duyệt mình sẽ làm gì

Sửa thẳng vào 3 prompt chính, mỗi lane một file để dán (tên mới `lifemate/v24/codex-v24-{A,B,C}.md`, chép sang `research/lifemate/` trên Mac), rồi rà lại xem còn thiếu yêu cầu nào:
- **A:** trạng thái mới (BEST 52,35, 10 lượt), file public cho checkpoint cuối, W2a tối nay, lịch lượt nộp phần 6, W2b, mốc `final_llm` thứ 2 09:00, bỏ file public nhánh D.
- **B:** 3 việc ASR còn lại và mốc `asr_ship` Chủ nhật 12:00, luật "rỗng ≤ 50 mới xin lượt", phần đóng gói S1/S2 (chỉ bật khi bạn ra lệnh), đối chiếu 634 mẫu, mốc 18:00 thứ 2.
- **C:** vai mới theo phần 5, giữ nguyên mọi luật chống rò dữ liệu.
