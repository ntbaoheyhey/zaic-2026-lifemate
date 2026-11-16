# W — Nghiên cứu tài liệu LifeMate v12

05/11/2026. Chỉ nghiên cứu; không chạy model, train, sinh dữ liệu hay tải weights/dataset. Sổ bằng chứng: **.worktrees/train/research/lifemate/W-FINDINGS.jsonl W12-001–037**; truy vấn: **.worktrees/train/research/lifemate/w-sources.jsonl** (đường dẫn tính từ repo chính). Sáu phần trang dưới đây là bản báo cáo ngắn; S01–S27 dẫn tới bảng nguồn có tác giả, năm, trích ngắn. Số benchmark là kết quả của tác giả, không phải kết quả LifeMate.

<!-- Trang 1/6 -->
## 1. Kết luận và recipe function calling

**Giữ ASR2 + Qwen3.5 + MMR làm nền.** Ưu tiên hợp đồng đánh giá, rồi grounding argument từ observation và quyết định ask/finish; chỉ sau đó thử SFT đủ đại diện. Chưa có bằng chứng đồng thời về tool use, tiếng Việt và 30 giây/A30 để khẳng định một model khác tốt hơn. Với 1.081 train, không sao chép nguyên recipe hàng chục nghìn mẫu hoặc full fine-tune H200. [W12-029,034]

| Recipe | Dữ liệu và render | Loss; huấn luyện công bố | Kết quả, giới hạn |
|---|---|---|---|
| **xLAM-2 / APIGen-MT** [S01] | 3.820 quỹ đạo đã xác minh, **cộng** dữ liệu function calling/agent khác; tách tại mỗi assistant response, giữ tiền tố hội thoại và tool feedback. Tổng hỗn hợp chưa rõ. | Chỉ loss assistant đích, mask prompt/các message khác. Full FT BF16, AdamW, ZeRO3, tối đa 3 epoch; LR/steps/max length chưa công bố trong phần đã đọc. | 3B: BFCLv3 **65,11**, multi-turn **56,00**; τ-bench trung bình **38,2**. Đủ nhỏ về tên model; tiếng Việt/A30 chưa đo. |
| **Hammer** [S02] | 60k function calling + 7.500 no-call; thay tên function/parameter và đồng bộ nhãn, buộc dựa vào mô tả. | Chưa xác minh đủ LR, epoch chính, full/LoRA, token mask, max length. Function masking **khác** loss masking. | Bảng 20/09/2024: 1.5B **73,04**, 4B **76,05**, 7B **83,92**. Không so trực tiếp BFCLv3/v4, không gán số này cho Hammer2.1. |
| **ToolACE** [S03] | 26.507 là **số API**, không phải số hội thoại train. Có dependent calls/clarification và kiểm chứng; tổng train chính chưa xác minh. | LoRA mọi module, r16/α32, LR 1e−4, batch48, 3 epoch, cosine, warmup0,1. Token mask/max length chưa xác minh. | BFCLv3 snapshot 20/09/2024: **59,22**, multi-turn **14,37**. Model8B không hợp lệ inference LifeMate. |
| **Qwen tool use** [S04,S05] | Qwen3 có native Hermes template, phản hồi function được thêm vào history; **không áp template Qwen3 thay Qwen3.5 một cách máy móc**. | Card không cho bộ recipe function-specific đủ số mẫu/mask/LR/epoch/full-vs-LoRA. Giữ template thực của artifact hiện có. | Qwen3.5-4B: BFCLv4 **50,3**; τ² **79,9**, nhưng tác giả sửa airline protocol. |
| **Granite / Llama** [S06,S07] | Granite: SFT hỗn hợp synthetic, agent traces, human data rồi RL; Llama3.2 card không tách recipe tool cụ thể. | Các card đã đọc không đủ số mẫu/render/mask/LR/epoch/LoRA để tái tạo fine-tune tool use. | Granite4.2-3B BFCLv4 **52,41**; Llama3.2-3B BFCLv2 **67,0** (BF16). Khác protocol/phiên bản; chưa có so tiếng Việt tương ứng. |

**Trả lời Q-W1:** completion-only của main đã cùng nguyên tắc APIGen; không có bằng chứng rằng phải học observation. Main 307 update/chọn200, LR1e−4/r16/α32 gần ToolACE nhưng chỉ 124 module ở 16 layer cuối. R5 chỉ 8 update/1.148 target token, 7 module: kết quả Δ0 không bác bỏ SFT. Fast bỏ 1.406/2.450 cặp vì cap6144 là lệch phân bố thực, cần sửa trước thử LR. [W12-027]

<div style="page-break-after: always;"></div>

<!-- Trang 2/6 -->
## 2. Chọn tool, nhiều bước và few-shot

**Catalog lớn:** recall tool đơn lẻ chưa đủ; cần đủ cả tập, xử lý distractor và ràng buộc sau observation. TinyAgent1.1B [S08], chỉ 16 tool tiếng Anh/macOS, báo success all-tools **78,89%**; RAG cơ bản recall0,949/success74,88%; retriever được train recall0,998/success80,06%. Prompt giảm 2.762→1.397 token. Đây là bằng chứng trực tiếp rằng lọc có thể làm giảm điểm dù giảm context; chưa phải bằng chứng cho LifeMate.

ToolRet [S09] có 7,6k nhiệm vụ/43k tool, chỉ tiếng Anh: ToolBench G1 + GPT3.5 đạt **50,60** với bge-large, oracle **62,00**. COLT [S10] tăng ANCE trên ToolLens: completeness@3 **54,23→80,50**, recall@3 **80,62→92,15**; đó là retrieval, chưa phải execution. Gorilla [S11], Table2 TorchHub: model train không retriever đạt zero-shot59,13/BM25 37,63/oracle54,83; train với oracle và dùng oracle đạt67,20. Không đồng nhất hàng ở các bảng khác nhau.

**Trả lời Q-W2:** ở LifeMate R1 đã chứa 309/318 gold tool, nhưng trung bình giữ23,49 tool và thừa21,45. Trong41 mẫu oracle cứu,39 vẫn đủ tool mà chỉ5 được R1 cải thiện. Oracle đồng thời thêm gợi ý đúng, hard guard và nhánh empty hoàn hảo. Vì thế chọn **(c), chưa đủ dữ liệu cô lập cơ chế**, không kết luận “retrieval kém” hay “filter vô dụng”. Mô tả rõ ý nghĩa, required/enum và điều kiện dùng có cơ sở giao thức [S04], chưa có gain riêng. Không thêm một model retriever hay planner riêng trước khi định lượng chi phí <6B/30 giây. [W12-006,012,013,027,032,033]

**Stateful agent:** τ-bench [S12] đánh giá trạng thái cuối và độ lặp: GPT4o retail pass¹ khoảng61, airline35; retail pass⁸ khoảng25. pass^k yêu cầu **tất cả k lần** đúng, khác pass@k. BFCLv3 [S13] có200 case mỗi loại base/missing parameter/missing function/long context; kiểm cả state và response mỗi turn. xLAM-2-3B đạt multi-turn56,00 nhờ dữ liệu tương tác có kiểm chứng; không chứng minh phần nào riêng lẻ tạo toàn bộ gain.

ReAct [S14] báo +34/+10 điểm tuyệt đối ở ALFWorld/WebShop với1–2 demo so với baseline trong paper; không phải so trực tiếp plan-then-execute trên4B Việt. TinyAgent dùng lập kế hoạch thực thi, nhưng bài toán/công cụ khác. **Chưa có đối chứng phù hợp để chọn planner dài thay vòng action→observation.** Nên lưu nguồn ID/giá trị đã quan sát, xác định việc còn thiếu trước finish; đây là thiết kế cần thử.

**Trả lời Q-W3:** paraphrase/reorder giữ toolset không tự tạo bài học về ID/số/ngày. R31:90/90 giữ tool multiset;83 đổi câu,6 đổi thứ tự,1 giống;0 đổi ID/số/ngày. Dùng R3/R4 đã verify như bổ sung có cân theo source; không coi số dòng là độ đa dạng ngữ nghĩa.

**Few-shot:** Set-BSR [S15] đạt tới **+17 điểm** so independent ranking trên các bài compositional trong15 dataset; không phải thắng MMR trên tool execution. Nó ủng hộ chọn **cả tập demo** để tăng độ phủ và giảm trùng. MMR đang có bằng chứng nội bộ; giữ bank/train partition và token budget cố định. Coverage-aware selection là ứng viên sau grounding, chưa có lý do đổi sang semantic retrieval chỉ vì tên phương pháp. [W12-010,029]

<div style="page-break-after: always;"></div>

<!-- Trang 3/6 -->
## 3. Giọng nói và chọn model nền

| Nguồn | Kết quả đã công bố | Điều kiện áp dụng |
|---|---|---|
| STOP [S16] | Test semantic EM: cascade ASR→parser **72,36**, E2E HuBERT+LibriASR **69,36**, gold text **85,25**. | Tiếng Anh, semantic parsing; không có stateful tool/A30. Ủng hộ giữ phân lớp để chẩn đoán, không suy gain ASR2. |
| DSTC11 participant [S17] | T5-base D3ST JGA **23,3→28,7** khi thêm ASR correction; full recipe validation41,6; T5-large final official test40,2. | Dataset/protocol khác; correction dùng thêm model, chi phí và nhiễu sửa sai cần đo. Không cộng gain từng thành phần. |
| SpokenWOZ [S18] | SPACE JGA **22,73**, thêm WavLM alignment **25,65**; bỏ cross-turn slots đạt28,15. | Khó khăn nằm cả ở nhớ slot qua lượt; JGA không phải WER hay điểm LifeMate. |
| PhoWhisper [S19] | Small244M: WER CMV-Vi/VIVOS/VLSP2020T1/T2 = **11,08/6,33/15,93/32,96**. Medium769M: **8,27/4,97/14,12/26,85**; fine-tune844 giờ. | Hai lựa chọn tiếng Việt <1B; không có so trực tiếp ASR2 trên cùng audio/decode hay latency A30. Không tải để thử trong v12. |

**Ứng dụng:** theo dõi sai intent, tên/ID, số/ngày và stop ngoài WER tổng. Chỉ dùng transcript/observation thật; không tự “sửa” giá trị theo ví dụ retrieved. ASR phụ đã −1,25 theo tổng kết v12, chưa đủ lý do thêm correction model. Chưa chọn E2E speech→action hay ensemble nhiều ASR. [W12-017,018,008,009,029]

| Nền ≤5B danh nghĩa | Điểm tool có nguồn | Tiếng Việt và quyết định |
|---|---|---|
| Qwen3.5-4B [S05] | BFCLv4 **50,3**. MMMLU **76,1** là đa ngôn ngữ tổng hợp. | Không gọi MMMLU là điểm Việt. Giữ vì đã có baseline LifeMate; artifact hiện có trước cutoff. |
| Granite4.2-3B [S06] | BFCLv4 **52,41**; metadata tổng **3.659.737.600** tham số. | 12 ngôn ngữ kiểm thử không có Việt; chênh card không bảo đảm protocol bằng nhau. Ứng viên dự phòng, chưa đủ thay Qwen. |
| xLAM-2-3B [S01] | BFCLv3 **65,11**, multi-turn56,00. | Không so trực tiếp Qwen v4; thiếu VMLU/A30. Học recipe trước. |
| Hammer2.1-3B [S02b] | Card BFCLv3 dạng ảnh chưa trích số đáng tin. | Không mượn điểm Hammer2024; thiếu phép đo Việt tương ứng. |
| Qwen3-4B-2507 / Llama3.2-3B [S05b,S07] | BFCLv3 **61,9** / BFCLv2 **67,0**. | Khác phiên bản BFCL, không xếp hạng chéo. |
| Phi4-mini3.8B / Gemma3-4B [S20] | Card đã đọc chưa có BFCL phù hợp; Phi MMMLU49,3 là aggregate. | Chưa có bằng chứng tool+Vi vượt baseline; không đổi chỉ dựa MMLU. |

VMLU chính thức [S21] chưa có hàng Qwen3.5-4B/Granite4.2-3B/xLAM2-3B/Hammer2.1-3B ở lần đọc này. Vietcuna3B34,79 và DeepSeek-R1-Distill-Qwen1.5B33,36 không tạo được đối chứng tool tốt hơn. Gemma4-E2B [S22] là **5,1B tổng**, dù effective2,3B: không hợp lệ theo LLM<5B.

Ngày phát hành: các họ2024–2025 đều trước cutoff; artifact Qwen đang dùng được metadata ghi nhận02/03/2026, ASR29/01/2026; Granite blog25/08/2026. Chỉ kết luận cho revision đã kiểm, không cho revision tương lai. **Chưa có model rõ ràng tốt hơn trên đồng thời tool, Việt, runtime và luật thi.** [W12-024–026,035]

<div style="page-break-after: always;"></div>

<!-- Trang 4/6 -->
## 4. Đánh giá tập nhỏ, luật thi và câu hỏi còn mở

**Trả lời Q-W4:** bootstrap **cặp source ID**: lấy lại cùng ID cho baseline/candidate, tính chênh score đầy đủ gồm state gate, timeout/exception=0. Không coi các turn/paraphrase cùng source là mẫu độc lập. Báo số win/loss/tie, CI và toàn bộ thử nghiệm. Dror [S23] yêu cầu chọn kiểm định phù hợp statistic; Card [S24] nhấn mạnh power phụ thuộc effect/variance/n.

Q đo paired SD=0,281173; với hiệu ứng0,02, α hai phía0,05, power80%, xấp xỉ:
**n ≈ ((1,96+0,842)×0,281173/0,02)² ≈ 1.552**.
Đây là lập kế hoạch từ contrast đã chọn, không phải cỡ mẫu bảo đảm. 302 case chỉ khoảng23,5% power với giả định ấy; không thể hứa phát hiện +2. Phương sai giữa các run152 cùng nền chưa có đủ bằng chứng. [W12-011,019,033]

Dwork [S25]: dùng lại holdout để chọn cấu hình có thể overfit. Freeze302 hôm nay không xoá lịch sử tuning; gọi nó **development panel**, không gọi fresh confirmation. NIST [S26]: nếu có6 so sánh xác định trước thì Bonferroni α/6≈0,00833; nó không sửa adaptive selection. Chốt câu hỏi, metric, ngân sách và tiêu chí trước khi chạy.

**Lưu ý partition quan trọng từ Q:** 302 = dev-A152 + agent-heldout150 chỉ dùng để nghiên cứu **gold-agent**;136/150 đã nằm trong ASR-train,13 trong ASR loss-heldout. Không báo302 là audio heldout độc lập. Dev-B/validation vẫn khoá. [W12-027,033]

**Luật BTC** [S27]: nguồn là snapshot sơ cấp04/11/2026; thử đọc API05/11 trả InvalidRequest, nên không khẳng định đã tái xác minh thay đổi mới. Trích ngắn tổng cộng dưới25 từ: **“fewer than 6B”; “fewer than 5B”; “before 26 October 2026”; “Synthetic data may be generated”; “within 30 seconds”; “fully offline”.**

Diễn giải: tổng mọi model <6B, LLM<5B, context≤16.384. Public model/data phải phát hành trước26/10/2026 và licence phù hợp. Synthetic bằng dịch vụ/model khác được phép **trong phát triển**, không dùng dịch vụ đó lúc inference; không gán nhãn public/private test để train/tune. Chấm trên1 A30, CPU16 core, RAM64GB, deadline30 giây; timeout/failure=0. Seed cố định, deterministic decoding. Mỗi mẫu đúng một ToolEnv; mọi call thật phải xuất hiện trong submission; không đọc trực tiếp environment/state, clone hay dùng get_state lúc inference. Cho phép synthetic theo luật **không huỷ lệnh v12 cấm sinh mới**. [W12-022]

**Chưa thể trả lời bằng tài liệu:** gain của grounding/finish trong controller hiện tại; model/candidate nào nhanh đủ A30; hiệu quả SFT đủ update và dữ liệu thật đại diện; nguồn nhiễu giữa các lần chạy. Những câu hỏi này nằm trong bản thiết kế thí nghiệm chờ duyệt, không tự chạy. Không có cơ sở suy điểm50–70 từ oracle hoặc dự báo điểm16/11 kèm xác suất. Mốc quan sát hiện tại public29,68; +2–5 chỉ là kịch bản mục tiêu, không dự báo. [W12-029,034]

<div style="page-break-after: always;"></div>

<!-- Trang 5/6 -->
## 5. Bảng nguồn sơ cấp — recipe và agent

Các trích dẫn ngắn dưới đây phục vụ truy nguyên; điều kiện và số liệu nằm ở phần tương ứng. Nguồn đọc05/11/2026; bản text nhỏ/hash trong sổ nguồn nếu có.

| ID | Nguồn, tác giả/tổ chức, năm | Trích nguyên văn ngắn; bằng chứng |
|---|---|---|
| S01 | [APIGen-MT](https://arxiv.org/html/2504.03601v1), Salesforce/Prabhakar và cs., 2025 | “predict only the assistant response tokens”; §5.1, Tables1–2. W12-002 |
| S02 | [Hammer](https://arxiv.org/html/2410.04587v2), Qiqiang Lin và cs., 2024 | “Labels in batch are updated”; W12-004,023 |
| S02b | [Hammer2.1-3B card](https://huggingface.co/MadeAgents/Hammer2.1-3b), MadeAgents, 2025 | “Multi-Turn Function Calling”; bảng ảnh chưa lấy số. W12-023 |
| S03 | [ToolACE](https://arxiv.org/html/2409.00920v2), Weiwen Liu và cs., 2024/v2 2025 | “rank as 16 and alpha as 32”; AppendixC/Table2. W12-003,023,030 |
| S04 | [Qwen function calling](https://qwen.readthedocs.io/en/stable/framework/function_call.html), Qwen Team, tài liệu Qwen3 2025 | “We recommend using Hermes-style tool use for Qwen3”; W12-031 |
| S05 | [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B), Qwen Team, 2026 | “except for the airline domain”; W12-005 |
| S05b | [Qwen3-4B-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), Qwen Team, 2025 | “BFCL-v3”; W12-005 |
| S06 | [Granite4.2-3B](https://huggingface.co/ibm-granite/granite-4.2-3b), IBM, 2026; [release blog](https://huggingface.co/blog/ibm-granite/granite-4-2) | “other languages may work but have not been fully tested”; W12-007,026,035 |
| S07 | [Llama3.2-3B](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct), Meta, 2024 | “BFCL V2”; cột BF16. W12-024 |
| S08 | [TinyAgent](https://bair.berkeley.edu/blog/2024/05/29/tiny-agent/), Sehoon Kim và cs./BAIR, 2024 | “using the wrong set of functions”; W12-006 |
| S09 | [ToolRet](https://arxiv.org/html/2503.01763), Zhengliang Shi và cs., 2025 | “our benchmark is confined to the English language”; §7. W12-012 |
| S10 | [COLT](https://arxiv.org/html/2405.16089), Changle Qu và cs., 2024 | “optimize both accuracy and completeness”; Table3. W12-013 |
| S11 | [Gorilla](https://shishirpatil.github.io/publications/gorilla-2023.pdf), Shishir G. Patil và cs., 2023 | “does not always lead to improved performance”; Table2. W12-032 |
| S12 | [τ-bench](https://arxiv.org/html/2406.12045), Shunyu Yao và cs./Sierra, 2024 | “the chance that all”; pass^k. W12-014 |
| S13 | [BFCLv3](https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html), Huanzhi Mao và cs./Berkeley, 2024 | “state-based evaluation and response-based evaluation”; W12-015 |
| S14 | [ReAct](https://arxiv.org/html/2210.03629), Shunyu Yao và cs., 2022 | “an absolute success rate of 34% and 10% respectively”; W12-016 |

<div style="page-break-after: always;"></div>

<!-- Trang 6/6 -->
## 6. Bảng nguồn sơ cấp — speech, few-shot, đo lường và luật

| ID | Nguồn, tác giả/tổ chức, năm | Trích nguyên văn ngắn; bằng chứng |
|---|---|---|
| S15 | [Coverage / Set-BSR](https://aclanthology.org/2023.findings-emnlp.930/), Shivanshu Gupta, Matt Gardner, Sameer Singh, 2023 | “selects redundant examples while omitting important information”; W12-010 |
| S16 | [STOP](https://arxiv.org/html/2207.10643v3), Paden Tomasello và cs./Meta, 2022 | “initialization obtained from ASR pre-training is adequate”; Table7. W12-017 |
| S17 | [DSTC11 speech-aware DST](https://arxiv.org/html/2308.15053), Jaeseok Yoon và cs., 2023 | “our model achieved third place”; W12-018 |
| S18 | [SpokenWOZ](https://arxiv.org/html/2305.13040), Si và cs./Renmin–Alibaba, 2023 | “modeling cross-turn slots is challenging for current models”; Table7. W12-008 |
| S19 | [PhoWhisper repo](https://github.com/VinAIResearch/PhoWhisper), Thanh-Thien Le, Linh The Nguyen, Dat Quoc Nguyen/VinAI, 2024 | “an 844-hour dataset that encompasses diverse Vietnamese accents”; bảng WER. W12-009 |
| S20 | [Phi4-mini](https://huggingface.co/microsoft/Phi-4-mini-instruct), Microsoft, 2025; [Gemma3-4B](https://huggingface.co/google/gemma-3-4b-it), Google, 2025 | Các card chưa cung cấp BFCL/VMLU phù hợp trong phần đọc; không suy từ “multilingual”. W12-024 |
| S21 | [VMLU leaderboard](https://vmlu.ai/leaderboard), ZaloAI–JAIST, 2024–2026 | “using zero-shot prompting”; W12-025 |
| S22 | [Gemma4 card](https://ai.google.dev/gemma/docs/core/model_card_4), Google DeepMind, 2026 | “2.3B effective (5.1B with embeddings)”; W12-026 |
| S23 | [Statistical Significance Testing for NLP](https://aclanthology.org/P18-1128.pdf), Rotem Dror, Gili Baumer, Segev Shlomov, Roi Reichart, 2018 | “the paired student’s t-test”; chọn test theo metric. W12-019 |
| S24 | [With Little Power Comes Great Responsibility](https://aclanthology.org/2020.emnlp-main.745/), Dallas Card và cs., 2020 | “Underpowered experiments make it more difficult”; W12-011 |
| S25 | [Reusable Holdout](https://arxiv.org/abs/1506.02629), Cynthia Dwork và cs., 2015 | “overfitting to the holdout set itself”; W12-020 |
| S26 | [Bonferroni](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm), NIST/SEMATECH, không đề ngày; đọc2026 | “picked out a particular set of pairwise comparisons”; W12-021 |
| S27 | [Luật LifeMate](https://challenge.zalo.ai/portal/lifemate), BTC Zalo AI Challenge, 2026 | Các trích nguyên văn tại §4. Snapshot: outputs/l10-sources/rule-exact-readable.txt; provenance l-sources.jsonl dòng61. W12-022 |

**Truy nguyên nội bộ:** số Q trong báo cáo lấy từ outputs/handoff/research-v12.json và research/lifemate/q-internal-metrics-v12.json ở repo chính, kế thừa vào W12-027,033. Kiểm lại bằng phân tích thuần file:

    python3 -m json.tool outputs/handoff/research-v12.json
    python3 -m json.tool research/lifemate/q-internal-metrics-v12.json

Lệnh thứ hai chạy từ repo chính. Recipe train đọc bằng:

    rg -n 'predict only|at most 3 epochs' outputs/w12-sources/apigen.txt
    rg -n 'rank as 16|learning rate' outputs/w12-sources/toolace.txt

**Giới hạn xác minh:** không gán giá trị cho hyperparameter chưa công bố; không suy WER từ JGA; không so BFCL khác phiên bản thành thứ hạng; không coi toàn bộ model card mới đọc là bằng chứng revision có trước cutoff. w-sources.jsonl ghi cả truy vấn thất bại. File cache dror.txt là bài Reimers/Gurevych tải nhầm, **không dùng làm nguồn Dror**; S23 là ACL chính xác. Bản thiết kế đi kèm là đề xuất để duyệt, không phải kết quả thí nghiệm.
