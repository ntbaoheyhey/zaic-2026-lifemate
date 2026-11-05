# LifeMate: thiết kế lại pipeline từ bằng chứng và paper A/A*

Đối chiếu ngày **05/11/2026**, giờ Việt Nam. Đây là đề xuất nghiên cứu, chưa phải hệ thống mới đã được đánh giá. Mục tiêu 90–99 cần được kiểm chứng; hiện chưa có bằng chứng để cam kết mức điểm đó.

**Đề xuất chính:** ưu tiên thử **Gipformer FT + một Qwen3.5-4B**, cải thiện cách chọn ví dụ, quản lý tiến độ nhiệm vụ và điền tham số có nguồn; huấn luyện bằng quỹ đạo đầy đủ, dữ liệu ASR cân bằng và các tình huống sửa lỗi được kiểm chứng. Đo từng thay đổi riêng, sau đó đo tương tác khi ghép.

## 1. Cơ sở đánh giá

- Code tích hợp: **2f65005**; nhánh train: **4b86651**. Không thay đổi công việc đang chạy của P/R/S.
- Baseline hiện hành: **Main FT checkpoint200 + ASR2 checkpoint792 + C1/L3/E5/L5**, watchdog 30 giây. P đã promote Main ngày 05/11.
- Public: **26,44** theo bài người dùng đã nộp. Không phân tích prediction public để sửa theo đáp án.
- Kaggle dev-A, 152 mẫu: **27,40497**, so với baseline cũ 22,73026. Gain 4,67471 nhưng CI95 **[-0,27467; 10,17626]** còn chứa 0: chưa phải cải thiện chắc chắn về thống kê.
- Chẩn đoán D đã có trong repo được tái đọc; không tuyên bố đã chạy lại các trace trên máy đồng đội.
- Công việc mới: tải bundle LLM đúng SHA và tái tạo thứ tự huấn luyện; kiểm Gipformer v3; chấm lại 4 ASR trên 350 audio, bootstrap theo 108 nguồn; xác minh paper và hạng hội nghị. Không chạy inference/training GPU mới.
- Scorer local là **proxy**. Chưa chứng minh tương đương hoàn toàn scorer BTC ở mọi trường hợp optional argument và fuzzy text.

## 2. Những hạn chế có bằng chứng

### Transcript đúng vẫn chưa giải quyết được phần lớn bài toán

Trên cùng Mac, cùng 152 mẫu, Main audio **23,8633 → gold transcript 31,4693**, gain 7,606 điểm, CI95 [1,469; 13,618]. Phép thay này sửa cả transcript yêu cầu và history, đồng thời bỏ chi phí ASR. Không lấy 31,47 trừ điểm public 26,44 để quy lỗi cho ASR.

Main gold có **42 mẫu sai tool, 32 sai argument, 18 thừa call, 10 chưa hoàn tất, 7 dừng rỗng sai; 37 đúng hoàn toàn**. Đây là nhãn tự động chọn một lỗi chính, không phải nguyên nhân nhân quả đã xác định cho mọi mẫu.

Oracle cung cấp tập tên tool đúng đạt 50,54; oracle thay argument trên cấu trúc call gốc đạt 48,78. Hai can thiệp có thể cứu cùng mẫu nên không cộng gain. Nguồn: [D2](d2-oracle-ladder.md), [D3](d3-error-taxonomy.md).

### E5 chưa chọn ví dụ theo nghĩa yêu cầu

E5 chọn 2–3 ví dụ theo app, độ dài và ID; ngân sách 2.048 token. Đây không phải semantic retrieval. Các thử nghiệm BM25/quota/anchor đã có arm tăng điểm tổng nhưng tăng false-empty hoặc không qua cổng CI.

MMR gold tăng 9,248 điểm, giữ false-empty 7/7; nhưng audio vẫn RUNNING trong snapshot P đã đọc. Chưa được coi là gain Kaggle. Nguồn: [fewshot.py](../../src/lifemate/fewshot.py), [research-log-v11](research-log-v11.md).

### Checkpoint đang dùng chưa học hết target trong bundle

Bundle chính xác có **2.450 cặp từ 803 nguồn**, gồm 2.272 gold và 178 ASR. Job hoàn thành 307 updates/1 epoch, nhưng export checkpoint200 vì loss thấp nhất.

Tái tạo seed 2026 bằng đúng script đã chạy:

| Đại lượng | Toàn bundle | Đã đi qua checkpoint200 |
|---|---:|---:|
| Cặp prompt → completion | 2.450 | **1.600** |
| Nguồn duy nhất có target | 803 | **751** |
| Cặp gold / ASR | 2.272 / 178 | 1.483 / 117 |
| Nguồn gold / ASR, có giao nhau | 803 / 121 | 729 / 84 |

**52 nguồn trong bundle chưa có target nào đi qua checkpoint200.** 850 cặp chưa đi qua không đồng nghĩa 850 nguồn. Ví dụ nằm trong prompt few-shot có thể đã được nhìn thấy; bảng chỉ đo target exposure.

Không suy checkpoint307 chắc chắn tốt hơn. Cần chọn checkpoint bằng điểm agent trên cùng heldout; loss là tín hiệu phụ.

Có 852 cặp terminal, chiếm 34,78% số cặp, nhưng chỉ 1.704/65.981 target token, tức 2,58%. Trọng số còn phụ thuộc cách tính loss. Không kết luận model thiên lệch EOS chỉ từ số terminal. Artifact không có nhãn step0 dừng sai cho yêu cầu cần tool.

Audit cũng tìm thấy **72 nhóm source × mode thiếu ít nhất một bước trong quỹ đạo** sau chuẩn bị. Đây là vấn đề coverage cần nghiên cứu, chưa chứng minh trực tiếp gây giảm điểm.

### Dữ liệu ASR dùng để dạy LLM bị lệch phân phối

178 cặp ASR chỉ chiếm 7,27% bundle. Trong 121 nguồn ASR, **71 nguồn không cần tool — 58,68%**, so với 73/931 = 7,84% ở tập nguồn ngoài agent-heldout150.

Nhân bốn phần ASR hiện tại sẽ nhân cả thiên lệch. Cần thêm transcript nhiễu thật của các nhiệm vụ read/write/ask, giữ nhãn phù hợp với thông tin mà model thực sự còn nhận được.

### Dữ liệu ít ở một số nhóm, phép đo còn hạn chế

- Trong partition train1081, catalog có 147 tool, nhãn target phủ 145; **43 tool xuất hiện không quá 5 lần**. Hai tool chưa có target là contacts.get và smart_home.scene_run. Không suy chúng chưa xuất hiện trong history hoặc demonstration.
- Dev-A152 đã dùng qua nhiều vòng lựa chọn. CI thông thường không loại bỏ thiên lệch do thử nhiều biến thể trên cùng tập.
- Agent-heldout150 được thiết kế độc lập với **LLM và E5**; code ghi rõ ASR exposure là vấn đề riêng. Chưa được gọi là holdout sạch cho toàn pipeline audio nếu chưa kiểm giao tập theo nguồn/byte âm thanh.
- 9 timeout/634 public chỉ có thể giải thích tối đa khoảng **1,42 điểm**, nếu điểm là trung bình 100 × score trong [0,1]. Đây là bound, không phải điểm chắc chắn thu lại. 85 zero-call không đồng nghĩa 85 lỗi.

## 3. Paper A/A* liên quan trực tiếp

**A/A* là hạng hội nghị, không phải điểm chất lượng riêng của paper.** Đã kiểm bảng **ICORE2026**: [ICLR A*](https://portal.core.edu.au/conf-ranks/?search=ICLR&by=acronym&source=ICORE2026), [NeurIPS A*](https://portal.core.edu.au/conf-ranks/?search=NeurIPS&by=acronym&source=ICORE2026), [ICML A*](https://portal.core.edu.au/conf-ranks/?search=ICML&by=acronym&source=ICORE2026), [AAAI A*](https://portal.core.edu.au/conf-ranks/?search=AAAI&by=acronym&source=ICORE2026), [ACL A*](https://portal.core.edu.au/conf-ranks/?search=ACL&by=acronym&source=ICORE2026), [NAACL A](https://portal.core.edu.au/conf-ranks/?search=NAACL&by=acronym&source=ICORE2026).

Không gán hạng hội nghị cho bài chỉ đăng arXiv, workshop hoặc submission chưa được nhận.

| Paper, nơi công bố | Áp dụng cho LifeMate | Giới hạn cần giữ |
|---|---|---|
| **[ToolACE-MT](https://iclr.cc/virtual/2026/poster/10010073)** — ICLR 2026, A*; [full text](https://arxiv.org/html/2508.12685v3) | Tạo khung quỹ đạo → thêm thiếu thông tin/lỗi/no-call → kiểm chứng offline. Ưu tiên cho dữ liệu nhiều bước và history. | Thay tool output tổng hợp bằng replay ToolEnv thật. Kết quả paper không chứng minh gain tiếng Việt/30 giây của nhóm. |
| **[ToolACE-R](https://doi.org/10.1609/aaai.v40i41.40759)** — AAAI 2026, A*; [full text](https://arxiv.org/html/2504.01400v3) | Curriculum theo năng lực model; cặp dự đoán sai → sửa đúng; ví dụ giữ nguyên đáp án vốn đúng. | Main experiment tập trung single-turn. Self-refine tăng latency; chỉ thử sửa proposal trước execution, không rollback action đã làm. |
| **[ToolRL](https://neurips.cc/virtual/2025/poster/116923)** — NeurIPS 2025, A*; [full text](https://arxiv.org/html/2504.13958v1) | Reward chi tiết cho tên tool, key và value; nghiên cứu RL sau SFT. | Reward paper khác state-gated F1 của LifeMate. Không thưởng gọi nhiều tool hoặc reasoning dài. RL cần pilot, không mặc định thắng SFT. |
| **[BFCL](https://proceedings.mlr.press/v267/patil25a.html)** — ICML 2025, A* | Chấm riêng single/multi-call, nhiều bước, abstention và state; sàng lọc model theo năng lực cần dùng. | Điểm BFCL không quy đổi thành ZAIC. AST đúng vẫn có thể sai final state. |
| **[ToolACE](https://openreview.net/forum?id=8EB8k6DdCU)** — ICLR 2025, A*; [full text](https://arxiv.org/html/2409.00920v2) | Dữ liệu phải đồng thời đúng, đa dạng và đủ khó; kiểm rule + ngữ nghĩa. | Học quy trình cho LLM dưới 5B; không dùng checkpoint 8B của paper làm model nộp. |
| **[ToolLLM](https://openreview.net/forum?id=dHng2O0Jjr)** — ICLR 2024, A* | Truy hồi tool, học action/observation và sinh đường giải được kiểm trước huấn luyện. | DFS chỉ phù hợp tạo dữ liệu offline; không thử nhiều nhánh rồi reset ToolEnv khi inference. |
| **[ReAct](https://iclr.cc/virtual/2023/poster/11003)** — ICLR 2023, A*; [full text](https://arxiv.org/html/2210.03629v3) | Xen kẽ kế hoạch ngắn, action, observation; theo dõi việc chưa hoàn tất. | Pipeline đã có action → observation. Chỉ đổi tên thành ReAct không tạo gain; phải đo phần ledger/grounding mới. |
| **[HyPoradise](https://proceedings.neurips.cc/paper_files/paper/2023/hash/6492267465a7ac507be1f9fd1174e78d-Abstract-Datasets_and_Benchmarks.html)** — NeurIPS 2023, Datasets and Benchmarks, A*; [full text](https://arxiv.org/html/2309.15701v2) | Tận dụng n-best ASR và học sửa lỗi phiên âm. | Sửa tự do có thể đổi số/tên. Chưa có bằng chứng trên Gipformer tiếng Việt; thử sau single-ASR. |
| **[Learning To Retrieve Prompts for In-Context Learning](https://aclanthology.org/2022.naacl-main.191/)** — NAACL 2022, A | Chọn ví dụ giúp giải yêu cầu thay cho chọn theo app/ID. | BM25/MMR là baseline, không phải bản tái tạo dense EPR. Retriever học được phải chống self-example/family leakage và tính tham số. |
| **[Fantastically Ordered Prompts](https://aclanthology.org/2022.acl-long.556/)** — ACL 2022, A* | Thử thứ tự ví dụ trên cùng tập ví dụ cố định. | Chủ yếu tác vụ phân loại; không dùng gain của paper để dự báo điểm hành động. |

Hai hướng mới năm 2026 đáng ưu tiên là **ToolACE-MT cho dữ liệu quỹ đạo** và **ToolACE-R cho curriculum/sửa có chọn lọc**. Venue ToolACE-MT được xác nhận trên website ICLR và OpenReview. ToolACE-R được xác nhận bằng DOI/metadata nhà xuất bản; trang OJS trả lỗi 520 lúc đọc, nội dung đọc từ bản arXiv tương ứng.

## 4. Pipeline inference đề xuất

```mermaid
flowchart TD
 A["Audio yêu cầu + audio history"] --> B["ASR: ưu tiên thử Gipformer FT"]
 B --> C["Transcript + context + history đã áp dụng"]
 C --> D["Truy hồi ví dụ theo yêu cầu và tool phù hợp"]
 D --> E["Một LLM: việc còn lại, CALL / ASK / FINISH"]
 E --> F["Kiểm schema, nguồn ID, số/giờ và phụ thuộc"]
 F --> G["Một ToolEnv: thực thi, lưu mọi actual call"]
 G --> H["Observation + tiến độ nhiệm vụ"]
 H --> E
 E --> I["Kết thúc hợp lệ hoặc watchdog"]
 I --> J["Actual tool_calls + state_hash"]
```

### A. ASR: ưu tiên Gipformer, giữ ASR2 làm control

Kết quả trên **cùng 350 audio từ 108 nguồn**, cùng chuẩn hóa:

| ASR | WER | CER | Tham số ASR |
|---|---:|---:|---:|
| ASR2 hiện hành | 19,5275% | 14,0603% | 782.426.112 |
| PhoWhisper-medium FT v2 | 18,6995% | 12,9730% | 763.857.920 |
| Whisper turbo FT v2 | 18,1139% | 12,2187% | 808.878.080 |
| **Gipformer FT v3** | **11,6721%** | **8,4098%** | **69.651.511** |

Gipformer v3: preflight PASS, label uppercase đúng, 792 updates/2 epochs, không có output rỗng sau chuẩn hóa. V2 hỏng bị loại.

Chênh WER so ASR2 là **-7,8554 điểm phần trăm**; bootstrap 5.000 lần theo 108 nguồn: CI95 [-10,0291; -5,7428]. Có 172 audio ít lỗi hơn, 61 nhiều lỗi hơn, 117 hòa. Hai Whisper có CI chênh WER còn chứa 0. Heldout này đã dùng chọn epoch, nên CI chỉ mang tính mô tả, chưa khử selection bias.

Trên 30 reference chứa chữ số, WER Gipformer bằng ASR2: 22,09%. Vocabulary không chứa digit/+, dù có thể nhận số thành chữ. Đây chưa phải semantic number-slot accuracy. Cần kiểm riêng số tiền, ngày giờ, phủ định và tên thực thể.

Tích hợp backend rồi đo agent giữ nguyên LLM/prompt/E5. Sau đó mới thử n-best hoặc fallback khi không chắc. Hint chỉ lấy input/history/schema/observation hợp lệ, không đọc hidden state. Tốc độ ASR riêng không thay cho latency toàn pipeline.

### B. Retrieval: đổi chọn ví dụ trước, thu gọn tool sau

Truy vấn dùng yêu cầu cuối, history liên quan và tool được cài. Ưu tiên kết quả BM25/MMR mà P đang đo, tránh chạy trùng.

Thử đầu tiên chỉ đổi example selection, giữ catalog. Sau khi chứng minh gain mới thử tool retrieval và thu gọn schema, giữ tool đọc phụ thuộc và sys.ask_missing_info. Đo recall tool cần dùng, macro recall theo app/rare tool và điểm agent. Có cơ chế mở lại schema được phép khi thiếu ứng viên; không nhìn gold để bổ sung tool.

### C. Policy: một model, có tiến độ nhiệm vụ

Một checkpoint dùng cho kế hoạch và hành động, không ghép hai LLM 4B. Thử ledger ngắn: ý định con, dữ kiện đã biết/còn thiếu, action đã thành công và việc còn phải làm.

- **CALL:** tool/argument có bằng chứng; read trước nếu cần dữ kiện chưa quan sát.
- **ASK:** sys.ask_missing_info đúng tool/key khi không thể tìm dữ kiện từ nguồn hợp lệ.
- **FINISH:** hoàn tất hoặc thuộc trường hợp không cần tool; phân biệt với EOS sớm.

Ledger không tự bảo đảm biết lúc nào hoàn tất. Đây là giả thuyết cần SFT và ablation. Giữ protocol native làm control; nếu thêm marker nội bộ phải sửa renderer/parser đồng bộ và không ghi marker thành tool call nộp BTC. Không thêm một lượt LLM riêng vô điều kiện cho mọi mẫu.

### D. Grounding: mỗi tham số có nguồn

Mở rộng kiểm nguồn ID hiện có thành bảng bằng chứng từ user/context/history/tool result. ID trong few-shot không phải ID của môi trường hiện tại. Ngày tương đối lấy current_time/timezone trong input; số/đơn vị theo schema.

Kiểm proposal trước execution, không tự đoán ID. Phân biệt schema failure, ok nhưng done=false, và thành công. Không thêm read cho mọi write vì call thừa có thể giảm F1. Sửa proposal phải trong budget; không reset ToolEnv, không xóa actual calls.

### E. Observation và stopping

Update tiến độ bằng tool result, không bằng lời khẳng định “đã làm”. Chỉ batch write độc lập; read → write phải đợi dữ kiện. done=true của một tool không chứng minh toàn yêu cầu đã xong.

Huấn luyện đủ terminal sau hành động, no-call hợp lệ, hỏi thiếu thông tin và nhiều ý định. Đo riêng dừng sớm, call thừa, lặp history và hỏi thừa. Reminder cũ đã cho gain0; không dùng lại như giải pháp đã chứng minh.

## 5. Pipeline huấn luyện và sử dụng dữ liệu

```text
Nguồn train hợp lệ và source-family
→ replay gold, giữ quỹ đạo đầy đủ
→ gold + transcript ASR ngoài fold
→ bổ sung tình huống thiếu theo ToolACE-MT
→ kiểm schema + execution/state + ngữ nghĩa
→ SFT
→ curriculum/sửa lỗi theo ToolACE-R
→ pilot ToolRL nếu reward và tài nguyên đủ
→ chọn checkpoint bằng agent score
```

### Quản lý toàn bộ dữ liệu

Frozen split được tái tạo **khớp SHA chính xác**, không chọn lại:

| Phần | Số nguồn | Vai trò |
|---|---:|---|
| Train phát triển | 1.081 | Học ASR/LLM/few-shot, có holdout nội bộ |
| Dev-A | 152 | Development đã dùng nhiều |
| Dev-B | 80 | Xác nhận do P quản lý |
| Validation | 232 | Kiểm cuối do P quản lý |
| **Tổng official train** | **1.545** | Mọi nguồn có vai trò |

ASR: 972 nguồn/3.166 audio học, 108 nguồn/350 audio đánh giá, một nguồn bị dedup vì gần dev-B. LLM: 803 nguồn có target trong 1.026 nguồn prepared train; **223 nguồn prepared không có target trong bundle**. Chưa phân giải hết nguyên nhân theo từng nguồn ở các phiên renderer lịch sử; không gộp tất cả thành lỗi độ dài.

### Các thay đổi cần thử

1. **Coverage ledger:** mỗi source ghi vai trò, audio/history, tool, bước render, lý do bỏ, target mà checkpoint đã học. Ledger 1.081 nguồn và exposure checkpoint200 đã tạo trong audit này.
2. **Khôi phục coverage trước tăng epoch:** giữ cả quỹ đạo; giảm example dư hoặc nén schema an toàn để vừa context. Không cắt target hay observation thiết yếu. Mẫu dài có queue xử lý và báo tỷ lệ bỏ theo nhóm.
3. **ASR noise đúng phân phối:** transcript từ ASR định triển khai, ưu tiên out-of-fold theo source/audio family. Nếu mất slot đến mức input không còn cho phép suy ra target, phải soát nhãn/loại hoặc tạo tình huống clarification được kiểm. Không buộc model đoán giá trị chỉ có trong gold.
4. **Cân bằng theo nguồn và nhiệm vụ:** giữ read → write, ask, no-call, nhiều ý định, rare tool và terminal đúng. Không nhân nguyên bộ ASR đang lệch no-call.
5. **Synthetic theo ToolACE-MT/ToolACE:** biến đổi từ train được phép; bổ sung nhóm thiếu đã đo. Tool result lấy từ runtime thật; kiểm schema/replay/state và ngữ nghĩa. Mọi biến thể cùng source family phải ở cùng fold và bị loại khỏi few-shot của chính nó.
6. **Curriculum theo ToolACE-R:** tăng phần model còn yếu, nhưng giữ dữ liệu cũ để chống quên. Mỗi nguồn hợp lệ vẫn có coverage; không dùng độ khó làm lý do bỏ lâu dài mọi mẫu khó.
7. **RL chỉ sau SFT:** reward tên/key/value là tín hiệu phụ; final state và call F1 vẫn là mục tiêu. Không thưởng dài dòng, nhiều call hoặc bỏ read cần thiết. So cùng dữ liệu giữa SFT và RL để tách lợi ích của thuật toán.
8. **Checkpoint theo agent:** chấm heldout đầy đủ, state, false-empty, call thừa và latency. Loss không phải tiêu chí duy nhất; checkpoint cuối cũng không mặc định tốt nhất.

Smoke chỉ kiểm kỹ thuật. Chất lượng phải đo toàn bộ tập đã khóa; có thể dùng cross-validation theo nhóm trên pool được phép học, giữ mọi holdout hiện hành ra ngoài. Mỗi prediction ngoài fold phải do model chưa học nguồn/family tương ứng tạo ra. Báo coverage và chi phí, không coi nhiều cặp từ một source là nhiều quan sát độc lập.

Khi recipe đã đóng băng, có thể thiết kế refit với pool lớn hơn. Train+dev = 1.313, giữ 232 validation là một phương án cần nhóm chốt. Refit cả 1.545 chỉ sau khi đã khóa lựa chọn và có bằng chứng độc lập: lúc đó không còn heldout nội bộ trong 1.545 này. Không trộn holdout vào train rồi dùng lại điểm trên nó để tuyên bố tiến bộ.

## 6. Lựa chọn model

**Chưa chứng minh Qwen3.5-4B tối ưu**, nhưng chưa có đối chứng LifeMate để thay ngay. Giữ Main làm control, ưu tiên thay ASR đã có bằng chứng. Không cần dùng hết quota tham số.

| LLM | Tham số HF hiện kiểm được | Tổng với Gipformer | Vai trò đề xuất |
|---|---:|---:|---|
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) | 4.659.865.088 | **4.729.516.599** | Control có adapter. Bundle Main thực tế có 4.539.265.536; tổng native 4.608.917.047 |
| [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | 4.022.468.096 | 4.092.119.607 | Dự phòng đã có protocol; kết quả cũ chưa thắng |
| [Granite-4.0-Micro](https://huggingface.co/ibm-granite/granite-4.0-micro) | 3.402.836.480 | 3.472.487.991 | Hướng tool calling khác; cần kiểm tiếng Việt |
| [Qwen-SEA-LION-v4-4B-VL](https://huggingface.co/aisingapore/Qwen-SEA-LION-v4-4B-VL) | 4.437.815.808 | 4.507.467.319 | Có huấn luyện tiếng Việt; chưa có đối chứng agent LifeMate |
| [Phi-4-mini-instruct](https://huggingface.co/microsoft/Phi-4-mini-instruct) | 3.836.021.760 | 3.905.673.271 | Dự phòng sau, cần adapter protocol và kiểm tiếng Việt |

Các tổng chỉ gồm LLM + Gipformer. Retriever/reranker, adapter rời và model phụ phải cộng thêm. Adapter merged không đổi shape thì không cộng trùng. Quantization không làm giảm số tham số logic.

Ví dụ không nên nhìn tên: HF hiện ghi Qwen3-ASR-1.7B có **2.349.217.408** phần tử; cộng Qwen3.5 theo count thận trọng thành 7.009.082.496, vượt budget. xLAM-2-3b-fc-r có CC-BY-NC4.0; chưa chọn làm artifact nộp khi điều kiện sử dụng chưa rõ.

Model selection phải giữ nguồn train, tập đánh giá, runtime và ngân sách thử tương đương. Template/parser được điều chỉnh đúng cho từng model nhưng cần kiểm parity. Model mới chưa fine-tune so với Main FT chỉ là sàng lọc, không kết luận họ kiến trúc nào tốt nhất. Kiểm eligibility/license/revision và đếm artifact cuối.

## 7. Đánh giá từng bước, chống cải thiện bù trừ

Mỗi arm lưu code/model/data/runtime hash, seed, đủ ID, transcript, actual calls, trace và timing. Không yêu cầu mọi mẫu bất biến, nhưng phải thấy rõ mẫu thắng/thua và giữ các nhóm quan trọng.

| Bước | Chỉ thay | Chỉ số riêng | Điều kiện trước khi ghép |
|---|---|---|---|
| G0 | Hạ tầng đo | Replay, schema/hash, provenance, đủ ID | 0 lỗi đo; tái hiện frozen control |
| G1 | ASR2 → Gipformer | WER/CER; last/history; số/tên/giờ/phủ định | Cải thiện ASR và không giảm điểm agent/nhóm slot quan trọng |
| G2 | Example retrieval | Tool coverage, sai tool, false-empty | Không phá no-call; gain gold và audio qua cổng |
| G3 | Grounding rồi ledger, tách arm | ID/value, thiếu/thừa read, state | Không tăng write thiếu căn cứ; tăng state/score chứ không chỉ giảm parse error |
| G4 | Stopping/ask | False-empty, no-call đúng, call thừa, hỏi thừa | Không ép no-call thành có call; không đổi dừng sớm lấy hành động dư |
| G5 | Coverage, loss hoặc curriculum, tách arm | Coverage + agent score toàn heldout | Checkpoint được chọn bằng chất lượng, giữ nhóm bảo vệ |
| G6 | Ghép A và B | Control, A, B, A+B; score/state/nhóm | Đo tương tác; không phá metric mà A hoặc B đã cải thiện |
| G7 | Artifact triển khai | Offline, GPU container, A30 thật nếu có, 30s/memory/count | Không suy latency Mac/T4 thành A30 |

**Quy tắc đề xuất để chốt trước khi chạy:**

- Gate module đạt chưa đủ. Điểm toàn pipeline tính cả timeout cũng phải đạt. CI95 paired delta > 0 mới gọi là gain chắc chắn; tăng điểm nhưng CI chứa 0 là “hứa hẹn/chưa đủ bằng chứng”.
- Hard guards: không rò label/final_state; không mất ID/hash invalid; timeout không tăng; false-empty không tăng; no-call đúng không giảm; write thiếu căn cứ không tăng.
- Nhóm bảo vệ: ask, empty, history, nhiều ý định, rare tool, số/giờ, read → write, prompt dài. Không promote nếu gain nhóm phổ biến che regression nhóm khác. Nhóm nhỏ/CI rộng thì cần thêm bằng chứng độc lập, không đổi ngưỡng sau khi nhìn kết quả.
- Bootstrap theo source/family. Chỉ chấm run đầy đủ; không chọn subset đẹp hoặc bỏ timeout.
- Với hai thay đổi, đo **0, A, B, A+B**. Interaction = S(A+B) - S(A) - S(B) + S(0). So A+B với từng arm riêng; không cộng gain riêng để dự báo gain chung.
- Dev-B/validation chỉ dành cho ít finalists theo quy trình của P. Dev-A đã bị dùng nhiều không đủ để tuyên bố tiến bộ chắc chắn.

## 8. Thứ tự ưu tiên và mục tiêu 9x

1. **Đã làm:** audit nguồn, target exposure, ASR cùng heldout, paper và rank. Chưa có ablation LLM/pipeline mới trong lượt này.
2. **Ưu tiên cao:** tích hợp Gipformer đơn và paired agent; đồng thời chuẩn bị recipe quỹ đạo đầy đủ/ASR cân bằng. Không bật n-best, retrieval và ledger cùng lúc.
3. **Ưu tiên cao:** tiếp nhận kết quả MMR của P; thử grounding và completion coverage riêng. Dùng ToolACE-MT bổ sung nhóm thiếu đã đo.
4. **Sau SFT có gain:** pilot curriculum/sửa lỗi theo ToolACE-R; mở ToolRL khi reward/replay ổn và đủ quota.
5. **Sau recipe ổn:** thử LLM khác, đánh giá tương tác với ASR thắng, chốt holdout và runtime.

Mục tiêu 9x đòi hỏi gần đúng toàn chuỗi. Với gold không rỗng, proxy là **state đúng × call F1**. Ví dụ minh họa: nếu 96% mẫu có state đúng và F1 trung bình có điều kiện là 98%, nhóm đó đạt 94,08 trước ảnh hưởng timeout. Đây là tích xác suất state với F1 có điều kiện, không giả định các khối độc lập.

Đặt mốc được xác nhận 40 → 60 → 80 → 90. Nếu gold agent còn 31–40, ưu tiên decision/grounding/training; nếu gold cao nhưng audio thấp, ưu tiên speech/robustness; nếu train cao nhưng heldout thấp, ưu tiên tổng quát hóa và audit leakage.

**Chưa có bằng chứng 90 là khả thi với cấu hình này, cũng chưa có cơ sở kết luận 90 bất khả thi.** Thêm paper hay tăng số epoch không thay thế kết quả trên tập độc lập.

## 9. Tái lập và giới hạn

Aggregate nằm trong PIPELINE_REDESIGN_EVIDENCE_2026-11-05.json cạnh báo cáo. Artifact chi tiết ở submission-work/pipeline-audit-20261105 trong workspace: data-audit.json, source-coverage.private.json, asr-paired-audit.json, collection.json, papers/venue-ranks.json và metadata/text paper.

- Data: kiểm SHA dataset, frozen manifest, 2.450 pairs, trainer và dataset loader; tái tạo shuffle/cursor200 trên CPU.
- ASR: đúng version v2/v2/v3, đủ metadata/350 prediction; preflight/label audit/792 steps/export inventory; điểm tái tính khớp summary trong sai số 1e-12. Chưa tải weight để kiểm toàn bộ byte, chưa đo backend mới trong pipeline.
- Paper: official ICLR/NeurIPS/PMLR/ACL, ICORE2026; AAAI publisher DOI; full text tương ứng. Không chuyển gain của paper thành dự báo ZAIC.
- Báo cáo không sửa production code, BEST, checkpoint, lịch hay job P/R/S. Chưa có thử nghiệm chất lượng của pipeline đề xuất; các cổng trên là thiết kế cần thực hiện.
