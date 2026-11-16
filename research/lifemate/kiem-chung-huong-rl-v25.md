# Kiểm chứng lời khuyên "mô tả tool + môi trường + RL + synthetic + TTS" và đề xuất lane D

Viết thứ 7 14/11/2026, 15:45 giờ VN, bằng Fable (effort high), làm lại từ đầu (không dùng bản nháp của thread trước). Đã đọc: 2 ảnh bạn gửi (đề và lời khuyên của anh), kế hoạch v24, 3 prompt chính v24, trạng thái thật trên Mac lúc 14:30 (`A-NOW`, `B-NOW`, `C-NOW`, `PUBLIC.md`, `RESULTS.jsonl`, `A2B.json → inference_contract`, sổ claim Kaggle, `GAP-90.md`, `d3-error-taxonomy.md`, mã `native_agent.py` và catalog tool). Số liệu bài báo lấy từ chính trang bài báo, link kèm từng dòng. Chỗ nào mình chưa kiểm được thì ghi rõ là chưa kiểm.

---

## 0. Kết luận ngắn

1. **Lời khuyên của anh đúng hướng, nhưng phần mình chưa làm không phải là RL, mà là ý đầu tiên: "viết description và use case thật chi tiết cho từng tool, cái đó là prompt".** Prompt hiện tại chỉ có một đoạn luật chung và mô tả gốc của BTC, mà mô tả gốc rất ngắn (ví dụ `grocery.add_to_cart`: "Thêm vào giỏ"). Mọi lần "chỉnh prompt" trước đây chỉ là thêm một câu luật chung, chưa lần nào viết tài liệu cho từng tool. Đây lại đúng là chỗ đang mất điểm: 410/634 mẫu public dùng app không có trong train, và private có thể có app lạ nữa.
2. **RL thật (GRPO) không làm kịp và bằng chứng cho thấy lợi ích nhỏ khi model đã SFT rồi.** Nghiên cứu đối chứng mới nhất trên đúng họ model của mình (Qwen3 0,6B đến 32B, có cả 4B) kết luận: SFT + LoRA thắng 15/18 cấu hình trong miền; GRPO chỉ hơn SFT chưa tới 1 điểm khi chuyển miền; SFT rồi GRPO "không có lợi ích nhất quán". Các bài báo khoe RL hơn SFT đều train từ model gốc trên 8 đến 32 GPU lớn. Mình có T4 và 40 giờ.
3. **Dạng RL làm được trên T4 là "tự train có phần thưởng môi trường"** (lấy mẫu nhiều lời giải trong ToolEnv, chấm bằng state hash, giữ lời giải đúng, train tiếp). Rẻ, dùng lại nguyên pipeline đang chạy. Kỳ vọng thật: 0 đến +2 điểm.
4. **Synthetic và nhiễu ASR: đã làm rồi** (C sinh 114 nghìn dòng chạy lại trên ToolEnv; F3/F4/F5 học bản chép lỗi ASR). Không thêm việc.
5. **TTS để train ASR: có bằng chứng, nhưng lợi ích chủ yếu khi miền mới chưa có audio thật; đang vướng giấy phép.** Mình đề nghị chưa làm (mục 2.4). **Distill ASR: không mang tín hiệu mới** (mục 2.5).
6. **Đề xuất mở lane D** với 2 nhánh: **D-K "thẻ tool"** (ý 1 của anh, nhánh chính) và **D-R "tự train có phần thưởng"** (ý RL, nhánh phụ). Không lane nào phải làm lại từ đầu.
7. **Nói thẳng về mục tiêu 90:** không nguồn nào ở trên cho thấy một kỹ thuật đơn lẻ kéo được +38 điểm trong 2 ngày. Lane D là cược có trần cao nhất còn lại ở phía LLM; vùng thực tế mình kỳ vọng nếu thẻ tool ăn là thêm +1 đến +5 so với những gì A đang làm.

---

## 1. Đề bài nói gì liên quan trực tiếp

- Đầu ra là chuỗi tool call **thực thi thật trong môi trường**, chấm bằng `state_hash` cuối trước, rồi mới tới F1 của call. Sai một tham số là mẫu đó 0 điểm.
- Mỗi mẫu có **catalog tool kèm JSON schema** đi cùng bộ test. Train có 46 app / 147 tool, public có 36 app / 122 tool, trong đó 11 app / 34 tool không có trong train. Vậy bài toán cốt lõi là **dùng đúng tool chưa từng học**, chỉ dựa vào mô tả đi kèm.
- 3 kiểu đáp án đúng: gọi tool, `sys.ask_missing_info`, hoặc `[]`. Vì có môi trường chấm tự động nên với train và dữ liệu tổng hợp, mọi lời giải đều tự chấm được (điều kiện để làm RL).

Số đo của mình khớp với nhận định này: với **chữ đúng**, các nhánh không học bộ dev chỉ đạt khoảng 63 đến 70 trên app cũ (H20), public 52,35. Phân loại lỗi trên 152 mẫu dev (`d3-error-taxonomy.md`): sai tham số là nhóm lớn nhất (sửa riêng nhóm này bằng đáp án cho +13 đến +22 điểm), rồi gọi thừa, sai tool, thiếu bước đọc. Đây là loại lỗi mà tài liệu tool chi tiết (lấy giá trị từ đâu, định dạng nào, khi nào phải đọc trước, khi nào hỏi lại) nhắm thẳng vào.

---

## 2. Từng ý của anh: bằng chứng và đánh giá

### 2.1 "Mỗi tool viết description và use case thật chi tiết, cái đó là prompt" → CHƯA LÀM, đáng làm nhất

| Nguồn | Kết quả |
|---|---|
| Hsieh và cs. 2023, *Tool Documentation Enables Zero-Shot Tool-Usage* ([arXiv 2308.00675](https://arxiv.org/abs/2308.00675)) | Chỉ cần tài liệu tool là model dùng đúng tool chưa từng thấy, ngang với đưa ví dụ mẫu; trên bộ hàng trăm API, "tài liệu có giá trị hơn hẳn ví dụ mẫu". |
| DRAFT, ICLR 2025 ([arXiv 2410.08197](https://arxiv.org/abs/2410.08197v2)) | Viết lại tài liệu tool dựa trên việc **gọi thử tool và quan sát kết quả**: ToolBench 37 → 51 (GPT-4o), 41 → 53 (Llama-3-70B); RestBench-Spotify 28 → 70. Tài liệu viết cho model này dùng được cho model khác. Bài báo nêu rõ tài liệu thiếu hoặc quá ngắn làm model hiểu sai mục đích tool và sinh lỗi tham số. |
| EasyTool ([arXiv 2401.06201](https://arxiv.org/abs/2401.06201)) | Chuẩn hoá tài liệu tool thành hướng dẫn ngắn gọn, thống nhất, có ví dụ dùng: giảm token và tăng hiệu quả dùng tool (abstract không nêu số). |
| Anthropic, *Writing effective tools for agents* ([bài kỹ thuật](https://anthropic.com/engineering/writing-tools-for-agents)) | "Chỉnh nhỏ mô tả tool cũng cho cải thiện lớn"; mô tả phải viết như hướng dẫn cho người mới: nói rõ định dạng, thuật ngữ, quan hệ giữa các đối tượng. Kiểm trên bộ giữ lại vẫn tăng. |

**Áp vào mình.** Đã kiểm trong mã: prompt = một đoạn luật chung (`baseline_agent.SYSTEM`) + schema gốc của BTC đưa qua `tools=`. Chưa từng có tài liệu riêng cho từng tool. Mục "chỉnh prompt" bị đóng ở v20 đến v23 chỉ là các câu luật chung thêm vào system prompt.

**Giới hạn phải nói rõ.** Các bài trên đo trên model chưa fine-tune. Model của mình đã fine-tune với mô tả ngắn, nên đưa thẻ vào có thể làm lệch. Vì vậy thiết kế có 3 chốt: (a) thử trước trên model gốc với mẫu dev có nhãn (đúng chế độ "tool chưa học"); (b) thử thẻ lúc suy luận trên model đang BEST xem có vỡ không; (c) train tiếp một nhánh có thẻ, **có bỏ ngẫu nhiên thẻ** để model vẫn làm được với tool không có thẻ (app lạ ở private). Thẻ chỉ viết từ: schema trong catalog, kết quả gọi thử tool trên ToolEnv với dữ liệu tự bịa, và quy ước rút từ nhãn train. **Không dùng** câu nói, bản chép, state hay dự đoán của public.

### 2.2 "Setup môi trường training, training bằng reinforcement learning" → làm được ở dạng rẻ, đừng kỳ vọng nhiều

| Nguồn | Kết quả đo | Điều kiện |
|---|---|---|
| ToolRL, NeurIPS 2025 ([arXiv 2504.13958](https://arxiv.org/abs/2504.13958)) | Qwen2.5-3B trên BFCL v3: gốc 33,0; SFT 4 nghìn mẫu 42,0; **GRPO từ model gốc 53,0**; nhưng **SFT rồi GRPO chỉ 46,4**. Bản 7B: SFT rồi GRPO 39,3, thấp hơn cả model gốc 42,0. | Batch 512, 4 lời giải mỗi câu, 15 epoch, train từ model gốc |
| Nemotron-Tool-N1, ICLR 2026 ([arXiv 2505.00024](https://arxiv.org/abs/2505.00024v2)) | Cùng 5.518 mẫu: SFT không suy luận 81,47; SFT có suy luận 82,71; RL 83,24. Tức **RL hơn SFT khoảng 1,8 điểm**. Phần lớn lợi ích đến từ việc model được suy luận trước khi gọi tool. | 32 GPU H100 |
| **Laskar và cs. 9/2026, *SFT or RL for Tool-Calling Agents? A Controlled Study*** ([arXiv 2609.17848](https://arxiv.org/abs/2609.17848)) | Qwen3 0,6B đến 32B (có 4B), 3 bộ dữ liệu: **SFT + LoRA tốt nhất 15/18 cấu hình trong miền**; khi chuyển sang bộ dữ liệu khác GRPO thắng 29/54 nhưng "trung bình hơn SFT chưa tới 1 điểm"; **SFT rồi GRPO không có lợi ích nhất quán** và có 3 cấu hình tụt dưới cả model gốc. LoRA giữ khả năng gốc tốt hơn fine-tune toàn bộ (88,0 so với 80,4). Trộn nhiều nguồn dữ liệu cho khả năng chuyển miền tốt nhất. | 8 GPU H200 |
| TARL ([arXiv 2509.14480](https://arxiv.org/abs/2509.14480v1)) | Agent có môi trường có state (τ-bench Retail), Qwen3-8B: 42,6 → 51,3 (GRPO) → 57,4. Bản đầu vào giọng nói: 14,8 → 37,4. Nhưng **không khái quát sang miền Airline**. | Train từ model chưa fine-tune |
| ReST-EM ([arXiv 2312.06585](https://arxiv.org/abs/2312.06585)) | Vòng lặp: sinh nhiều lời giải → giữ lời giải qua kiểm tra đúng/sai → fine-tune lại. Hơn hẳn fine-tune chỉ bằng dữ liệu người (toán, lập trình). Đây là dạng RL rẻ nhất. | Không cần GPU lớn |
| Unsloth, GRPO trên T4 ([tài liệu](https://unsloth.ai/docs/get-started/reinforcement-learning-rl-guide/memory-efficient-rl)) | Qwen3-4B chạy GRPO được trên 1 T4: 40 bước trong 40 phút, đỉnh 14,5 GiB, "đầu vào dài hơn một chút là hết bộ nhớ". | Prompt ngắn, model nén 4-bit |

**Đọc bằng chứng cho đúng:**
- RL thắng lớn chỉ khi train **từ model gốc** với rất nhiều GPU. Mình đang ở tình huống "đã SFT rồi mới RL", đúng tình huống mà cả ToolRL lẫn nghiên cứu đối chứng 9/2026 đều thấy lợi ích nhỏ hoặc không có.
- GRPO trên T4 chỉ chạy được với prompt ngắn. Prompt của mình dài vài nghìn token (catalog + lịch sử), và mình ship bản fp16 chứ không phải 4-bit. **GRPO thật: không làm.**
- Giả thuyết của bạn "train mãi lên ít vì chưa biết cách" đúng một phần, nhưng "cách" còn thiếu theo bằng chứng là **tài liệu tool** (2.1) hơn là thuật toán RL.
- Dạng làm được: **tự train có phần thưởng môi trường** (kiểu ReST-EM). Chạy model đang BEST trong ToolEnv trên bài train (bản chép có lỗi ASR thật) và bài tổng hợp, mỗi bài 1 lời giải chắc + 3 lời giải lấy mẫu, chấm bằng đúng metric của đề, giữ lời giải đúng ở những bài mà lời giải chắc bị sai, train tiếp. Có cổng: nếu số bài "sửa được" dưới 300 thì tín hiệu quá nhỏ, đóng luôn.

### 2.3 "Data thì cứ synthetic" → ĐÃ LÀM

- Bằng chứng: APIGen-MT / xLAM-2, NeurIPS 2025 ([arXiv 2504.03601](https://arxiv.org/abs/2504.03601)): dữ liệu sinh tự động, **kiểm bằng thực thi**, giúp model nhỏ (từ 1B) vượt GPT-4o trên τ-bench và BFCL.
- Mình đã có 50 batch / 114.794 dòng cho 34 tool mới, chạy lại trên ToolEnv, khoảng 30% có bản nhiễu ASR. Điểm yếu đã biết: dữ liệu dễ (model chưa học vẫn đạt 92). Lane D dùng chúng làm **bài tập có đáp án** cho nhánh D-R và ưu tiên bài model làm sai, không sinh thêm.

### 2.4 "Lấy giọng TTS tự nhiên rồi làm nhiễu để train speech-to-text" → có bằng chứng, chưa nên làm

- *When Whisper Meets TTS* (Vicomtech 2023, [trang bài báo](https://www.vicomtech.org/en/rdi-tangible/publications/publication/when-whisper-meets-tts-domain-adaptation-using-only-synthetic-speech-data)): fine-tune Whisper chỉ bằng giọng tổng hợp để học từ vựng miền mới, giảm 2 đến 30 điểm WER ở ngôn ngữ ít dữ liệu.
- Pulikodan và cs. 2026 ([arXiv 2606.17662](https://arxiv.org/abs/2606.17662)), Whisper trên 3 tiếng Ấn: thêm giọng tổng hợp vào dữ liệu thật giảm WER 9 đến 15% tương đối **trên miền khác**, nhưng **trên chính miền đã có dữ liệu thật chỉ còn 0 đến 3%**; dữ liệu thật luôn hơn dữ liệu tổng hợp; 10 giọng là đủ.
- **Áp vào mình:** W-PL đã fine-tune trên 5.036 clip thật đúng miền, nên phần lợi còn lại chỉ nằm ở từ vựng của 11 app mới (tên sản phẩm, mã cổ phiếu, ga tàu). Có thể được +1 đến +2, nhưng: (1) TTS tiếng Việt nghe tự nhiên mà B tìm được (VieNeu-TTS) ghi "non-commercial" cho giọng mẫu, luật của bạn là giấy phép không rõ thì bỏ; (2) đổi ASR nghĩa là B phải kiểm lại Docker đúng lúc B đang đóng gói bản an toàn, là việc rủi ro nhất hiện nay; (3) mốc chốt ASR là Chủ nhật 12:00.
- **Đề nghị:** chưa làm. Nếu bạn xác nhận dùng được một TTS có giấy phép rõ (hoặc chấp nhận loại non-commercial cho cuộc thi), mình viết thêm một lane E riêng cho việc này, không giao cho B.

### 2.5 "Hoặc lấy một con pretrained rồi distillation" → không mang tín hiệu mới

- Distil-Whisper ([arXiv 2311.00430](https://arxiv.org/abs/2311.00430)) cần rất nhiều audio chưa nhãn để model thầy gán nhãn giả, và mục đích chính là nhanh hơn, không phải chính xác hơn (số liệu bài này mình nêu theo trí nhớ, chưa mở lại hôm nay). Audio đúng miền chưa nhãn duy nhất mình có là public/private test, **cấm dùng**. PhoWhisper-large mình đang dùng đã là model thầy cỡ lớn nhất nhét vừa trần 6 tỷ tham số. Không làm.

---

## 3. Lane D (prompt: `lifemate/v25/codex-v25-D.md`)

**Nguyên tắc:** không đụng job, file hay tài khoản của A/B/C; cùng model gốc, cùng LoRA, cùng cách suy luận, chỉ α1. Thẻ tool là một cờ mặc định tắt, nên stack 52,35 và Docker S1 không đổi một byte.

| Bước | Lúc (VN) | Việc | Cổng |
|---|---|---|---|
| D0 | T7 16:00–17:30 | Nhận việc, worktree riêng, **đo thật xem Kaggle cho mấy phiên GPU cùng lúc trên 1 acc** | file `kaggle-concurrency.json` |
| K-P1 | T7 17:30–19:15 | **Thử ý 1 của anh ở chế độ sạch:** model gốc (chưa fine-tune), chữ đúng, 152 mẫu dev: mô tả gốc so với có thẻ | có thẻ ≥ không thẻ + 3 điểm; trượt thì đóng nhánh thẻ |
| K-cards | T7 16:15–20:30 | Viết thẻ cho 34 tool mới + 88 tool cũ có trong public | kiểm máy + C kiểm rò |
| K-P2, K0 | T7 20:30–23:30 | Model BEST + thẻ lúc suy luận: kiểm không vỡ, làm file public | A152 ≥ gốc − 1, rỗng ≤ gốc + 3 → xin lượt **CN-4** |
| K1 | T7 21:00 – CN 05:00 | Train tiếp từ model BEST với thẻ (bỏ ngẫu nhiên 30% thẻ), file public ~07:30 | checkpoint đầu theo cổng của A → xin lượt **CN-5** |
| R | T7 21:30 – CN 12:00 | Tự train có phần thưởng: lấy mẫu trong ToolEnv → lọc → train R1 | ≥ 300 bài "sửa được", nếu không thì đóng |
| Đợt cuối | CN ≤ 13:00 → 23:00 | Từ model có điểm public cao nhất lúc đó + những gì đã thắng (thẻ, dữ liệu R) | file trước T2 01:30 → lượt **T2-3** |
| **KB (thêm 16:20 theo yêu cầu của bạn)** | T7 21:00 – CN 18:30 | **Làm lại từ model gốc với thẻ**, đủ công thức dữ liệu hiện có, chạy 2 chặng (acc5 rồi acc7), khoảng 21 giờ; file public ~21:00 CN. Không chờ phép thử K-P1 | chỉ dừng nếu loss hỏng hoặc sập hẳn → lượt **T2-2** (0:05 thứ 2); so với K1 để biết "từ gốc" hay "train tiếp" hơn |
| Chốt | T2 09:00 | A chọn `final_llm` trong cả ứng viên của D | điểm public cao nhất |

Tài khoản của D: acc5 và acc7 (từ ~17:30), acc14 và acc16 (từ ~18:30), acc9 (từ ~21:30), mỗi acc còn khoảng 18 đến 19 giờ. A còn 11 acc. Vẫn chỉ 4 phiên Codex: nhánh KB nằm trong lane D.

## 4. Gỡ giới hạn (đã ghi vào cả 4 prompt)

1. **Bỏ "1 job trên 1 acc":** mỗi lane được chạy 2 phiên GPU cùng lúc trên acc của mình, **sau khi D đo thật là Kaggle cho phép** (mình tin giới hạn là 2 phiên nền nhưng hôm nay không mở được trang tài liệu Kaggle để xác nhận, nên để D đo, mất vài phút). Điều kiện duy nhất: quota còn lại ≥ tổng giờ cả 2 việc + 1 giờ, và cả 2 xong trước mốc của lane. Lưu ý thật: quota mỗi acc vẫn 30 giờ, chạy 2 phiên thì hết nhanh gấp đôi; cái được là **kết quả về sớm hơn để kịp lượt nộp**, không phải có thêm giờ GPU.
2. A: bỏ trần 4 nhánh ở đợt cuối, bỏ giới hạn "tối đa 2 file public cho dòng thắng"; file là phép đo, cứ có cặp acc rảnh là làm.
3. B: ngưỡng thay Docker cuối hạ từ +1,0 xuống **+0,5** điểm public; thêm luật "ứng viên muộn": model nào có điểm cao hơn `final_llm` từ 1,0 trở lên trước T2 12:30 thì B thử đổi trọng số, kịp niêm phong và kiểm trước 18:00 thì dùng.
4. Nguyên tắc chung ghi vào cả 4 prompt: **khi phải chọn giữa chỉn chu và một cơ hội điểm cao hơn thì chọn cơ hội điểm cao hơn.** Chỉ giữ 4 sàn: Docker an toàn S1 của stack 52,35; không dùng dữ liệu test để train; chỉ α1; mốc đóng băng thứ 2 (không build lại sau 18:00).

## 5. Thay đổi với A, B, C (không lane nào làm lại)

- **A:** nhường acc7, acc14, acc16, acc9 cho D sau khi thu xong job; lượt CN-4, CN-5, T2-3 mở cho file của D nếu đạt cổng (không đạt thì giữ kế hoạch cũ); nếu thẻ thắng bản đối chứng từ 1,0 điểm thì đợt cuối của A dùng luôn thẻ; `final_llm` chọn trong cả ứng viên D.
- **B:** S1 không đổi. Chủ nhật chiều gắn sẵn cờ thẻ (mặc định tắt, kết quả phải giống hệt khi tắt) để nếu `final_llm` là model có thẻ thì thứ 2 chỉ là một lần đổi trọng số + file thẻ.
- **C:** kiểm rò file thẻ và gói dữ liệu của D trong 45 phút; thêm 4 ca diễn tập cho thẻ; so file public của D với bản đối chứng.

## 6. File

- `lifemate/v25/codex-v25-D.md`: prompt lane D (dán vào phiên Codex thứ 4).
- `lifemate/v25/codex-v25-A-followup.md`, `-B-followup.md`, `-C-followup.md`: dán vào 3 phiên đang chạy.
- Các thay đổi trên đã sửa thẳng vào 3 prompt chính `lifemate/v24/codex-v24-{A,B,C}.md` (giữ tên file, đầu file ghi "đã gộp v25"), và chép sang Mac `research/lifemate/`.
