# L2 — Khảo sát có kiểm chứng cho LifeMate v10

Ngày truy cập 04/11/2026. Sổ truy vấn: `l-sources.jsonl`; bản nguồn nhỏ và hash: `outputs/l10-sources/`. Đây là đánh giá khả năng áp dụng, không quy đổi điểm benchmark thành điểm LifeMate. Kết quả L4 được bổ sung riêng sau khi chạy xong. Bằng chứng nội bộ do D cung cấp là oracle độc lập, không phải phân rã nhân quả.

## 1. Ưu tiên theo lỗi đo được

D báo BEST/gold: sửa argument bằng oracle **+22,4841 điểm**, chọn best prefix **+9,1689**, chỉ thay tên theo vị trí **−0,6756** (`outputs/v10-d/best-gold-diagnosis.json`). Kiểm tay đạt **25/30** đồng thuận với taxonomy; “wrong tool” nhiều khi thực chất thiếu read/ask (`outputs/v10-d/manual30-review.json`). Vì vậy ưu tiên: grounding thực thể và giá trị → quyết định read/write/ask/finish → dữ liệu quỹ đạo → cấu trúc output. Không cộng ba oracle; không coi 33 mẫu “wrong argument” là 33 lỗi độc lập hoàn toàn.

## 2. Model nhỏ và function calling

| Nguồn thật / tác giả, năm | Trích ngắn đã đọc | Bài học áp dụng; nhóm lỗi D | Mức tăng và giới hạn |
|---|---|---|---|
| [xLAM-2-3b card](https://huggingface.co/Salesforce/xLAM-2-3b-fc-r), Salesforce, 2025 | “generates high-quality training data through simulated agent-human interactions” | APIGen-MT tạo hội thoại có phản hồi tool. Học cả quan sát, quyết định kế tiếp và kết thúc; phù hợp missing-read, argument và stop. | Card có bảng BFCL dạng ảnh; chưa xác minh số riêng 3B, **không khẳng định hạng nhất**. Card nghiên cứu, CC-BY-NC-4.0; không chọn làm artifact chính. |
| [Hammer paper](https://arxiv.org/abs/2410.04587), Qiqiang Lin và cộng sự, 2024; [Hammer2.1 card](https://huggingface.co/MadeAgents/Hammer2.1-3b), MadeAgents, 2024–2025 | “incorporates function masking techniques to minimize misleading” | Tránh học thuộc tên tool; thêm negative có tool không phù hợp, đồng thời giữ tỷ lệ positive cần call. Sửa tool selection/false empty. | Không có gain LifeMate; không lấy con số BFCL từ ảnh chưa đọc. Qwen Research License chỉ non-commercial; chưa xác nhận phạm vi cuộc thi/triển khai. |
| [ToolACE](https://arxiv.org/abs/2409.00920), Weiwen Liu và cộng sự, 2024 | “a dual-layer verification system combining rule-based and model-based checks” | Dùng verifier schema + replay thật để lọc synthetic train. Nhắm argument, thiếu/thừa bước. Không cần dùng chính checkpoint của paper. | Paper nêu “even with only 8B parameters”; checkpoint đó vượt LLM<5B, **loại inference**. Không dẫn một gain không có trong abstract. |
| [Qwen3.5-4B card](https://huggingface.co/Qwen/Qwen3.5-4B), Qwen, 2026 | “Number of Parameters: 4B” | Giữ tokenizer/chat template đúng checkpoint, `enable_thinking=False`, tool schema thực, học target cùng protocol inference. | Model hiện có; chưa có ablation chứng minh template là nguyên nhân của LifeMate false-empty. Không dùng điểm card thay kiểm chứng paired. |

**Vì sao có thể trả lời văn bản:** các card cho phép non-function reply khi tool không liên quan; đây là hành vi được học, không mặc định là parser lỗi. Template/protocol không khớp, dữ liệu empty lệch, thiếu grounding, hoặc dừng sớm đều là giả thuyết cần phân biệt bằng raw generations và nhãn train. Không ép mọi mẫu phải call: gold empty hợp lệ phải còn đường `finish`. Không nhầm “empty” của fast FT với main; D đã sửa phạm vi đó. Audit training của D có2450completion/852EOS-only, nhưng142step0empty trên924 đều thuộc goldempty (`outputs/v10-d/training-terminal-audit-02.json`); chưa có bằng chứng nhãn stop đầu lượt sai. “Stopping bias do training” vẫn là giả thuyết, không phải kết luận.

## 3. Học theo scorer: ưu tiên offline trước online RL

| Hướng, nguồn / tác giả, năm | Trích ngắn | Áp dụng LifeMate và chi phí | Kết quả được phép dẫn |
|---|---|---|---|
| [STaR](https://arxiv.org/abs/2203.14465), Eric Zelikman, Yuhuai Wu, Jesse Mu, Noah Goodman, 2022 | “fine-tune on all the rationales that ultimately yielded correct answers; repeat” | Lấy ý tưởng generate → verify → SFT, **không cần xuất chain-of-thought**. Chọn quỹ đạo actual calls đúng state, rồi học hành động/quan sát/finish. | Abstract so với model “30× larger” trên CommonsenseQA; không phải gain tool use, không dùng làm dự báo. |
| [DPO](https://arxiv.org/abs/2305.18290), Rafael Rafailov và cộng sự, 2023 | “eliminating the need for sampling from the LM during fine-tuning” | Cặp chosen/rejected cùng input, sai argument hoặc thừa call; cần score khác nhau, lọc lỗi scorer. Precompute reference log-prob để giảm bộ nhớ. | Chỉ kết luận phương pháp đơn giản hơn pipeline PPO trong nguồn; không có gain LifeMate đã đo. |
| [DeepSeekMath/GRPO](https://arxiv.org/abs/2402.03300), Zhihong Shao và cộng sự, 2024 | “Self-consistency over 64 samples from DeepSeekMath 7B achieves 60.9% on MATH.” | Nhiều rollout/group, reward kiểm chứng được; state gate khiến reward thưa, rollout dài và nặng. Chỉ xét sau BoN có độ đa dạng hữu ích. | **60,9% là self-consistency MATH, không phải riêng gain GRPO**; model7B không được đề xuất inference. |

Đề xuất reward giữ nguyên scorer D xác minh: hash hợp lệ + state khớp + call F1, timeout/exception=0. Chấm sau rollout trong evaluator train; model không nhìn label/final_state. Chọn quỹ đạo tốt trong **train partition**; tạo cặp gồm lỗi điển hình để học stop, ask và ID. Không dùng oracle trên dev-A tạo training target.

Ước tính **lập ngân sách, chưa phải thời gian benchmark T4**: với M=256 input, N=4 và trung bình t=15–30 giây/rollout, sinh tuần tự tốn `M*N*t/3600 = 4,27–8,53 giờ wall`. Nếu hai T4 mỗi GPU chứa được một replica FP16+KV+runtime và không nghẽn CPU, wall có thể gần 2,13–4,27 giờ; GPU-device-hours vẫn khoảng 4,27–8,53. Giữ thêm 3 giờ quota theo luật claim. Với context dài có thể không đủ VRAM, không giả định nhân đôi throughput. SFT pilot tối đa1 giờ job; DPO pilot tối đa1 giờ sau khi có cặp; chưa ước lượng full train từ số này. GRPO online nhân số rollout với số vòng cập nhật nên ưu tiên thấp trong quota30 giờ/tuần/account. Đọc quota Kaggle thật, không suy billing từ số GPU. **Chỉ train full khi có đúng lệnh.**

## 4. Constrained decoding: cấu trúc không thay thế grounding

| Nguồn / tổ chức, năm | Trích | Hỗ trợ và bằng chứng hiện tại |
|---|---|---|
| [XGrammar](https://arxiv.org/abs/2411.15100), Yixin Dong và cộng sự, 2024/MLSys2025; [engine integration](https://xgrammar.mlc.ai/docs/latest/using_xgrammar/engine_integration.html) | “up to 100x speedup over existing solutions” | Là speedup **grammar engine**, không phải tốc độ toàn agent/T4. CPU tạo mask và có thể overlap GPU; Qwen3.5 + Transformers + T4 **chưa smoke thật**. Không suy “near-zero” cho backend repo này. |
| [LM Format Enforcer](https://github.com/noamgat/lm-format-enforcer), Noam Gat và contributors, tài liệu truy cập2026 | “Does not modify the high level loop of transformers API” | README có ví dụ Colab T4/Transformers, MIT. L đã kiểm tokenizer Qwen3.5 bằng LMFE0.11.3; đây là bằng chứng API/token-mask, chưa là `model.generate` hay CUDA. |
| [Outlines backends](https://dottxt-ai.github.io/outlines/latest/features/advanced/backends/), .txt contributors, 2025–2026 | “Transformers, LlmaCpp and MLXLM” | Tài liệu liệt kê model steerable; không có chứng cứ tổ hợp Qwen3.5/phiên bản pin/T4 của ta chạy đúng. Cần smoke thực tế. |

Smoke CPU ban đầu `outputs/l10-grammar-smoke-01.json`: 7 case đạt kỳ vọng, 82 mask calls, median0,214ms, p95=1,829ms, setup2,691s; valid JSON chứa `99:99` vẫn lọt. Đây là chi phí tokenizer-mask đơn lẻ trên Mac, **không cộng trực tiếp thành overhead A30/T4**. Schema đầu smoke chỉ là hợp đồng mẫu, chưa phủ đầy đủ điều kiện `call` phải có name/arguments. Tích hợp thực phải dùng union theo tool, required, enum, no-extra-key, và đường finish; tiếp tục `env.validate` và grounding, không thi hành thử để kiểm schema. Native protocol Qwen hiện khác JSON action schema nên phải thay cả formatter/parser cùng control, không cắm mask JSON vào XML hiện tại. Contract02 dùng union theo action đã pass9case, gồm call thiếu args và finish có name; vẫn nhận99:99 (`outputs/l10-grammar-contract-02.json`, L-0016).

## 5. Truy xuất few-shot động

[Learning To Retrieve Prompts](https://aclanthology.org/2022.naacl-main.191/), Ohad Rubin, Jonathan Herzig, Jonathan Berant, NAACL2022: “train an efficient dense retriever from this data”. Nguồn chứng minh học retrieval theo xác suất output hữu ích trên semantic parsing; abstract không cho gain số, vì vậy không tự điền gain. BM25 thử ở L4 là proxy rẻ, **không tái tạo dense retriever của paper**.

Bank chỉ train, loại source ID, lọc tool được phép và giữ token budget2048; query gồm request và hai user-history gần nhất. Nhắm false-empty, chọn ý định, mẫu read-before-write; rủi ro lấy nhầm tên/ID của ví dụ, bỏ qua lịch sử hoặc ưu tiên lexical overlap. Thử gold152 đối chứng cùng controller/model; không chỉnh BM25 theo public, dev-B/validation. Kết quả L4 đã có:40,753636 vs32,250418, delta+8,503218đ, pairedCI95[1,931227;14,855014] trên152gold; false-empty tăng15→22 nên không gọi đây là sửa stop (`outputs/l10-dynamic-paired-01.json`, L-0017). Cần xác nhận audio/Kaggle. Chi phí CPU retrieval đo riêng; không thêm embedding model vào tổng tham số khi chưa cần.

## 6. ASR và tiếng Việt

[HyPoradise](https://papers.neurips.cc/paper_files/paper/2023/hash/6492267465a7ac507be1f9fd1174e78d-Abstract-Datasets_and_Benchmarks.html), Chen và cộng sự, NeurIPS2023: “N-best decoding hypotheses provide informative elements for true transcription prediction”. Ý tưởng n-best → sửa/đọc lại thực thể có ích, nhưng không có bằng chứng WER Việt hay tool score LifeMate. Không bật stochastic n-best tại inference trái quy tắc deterministic; nếu dùng phải beam deterministic, giữ hypothesis/provenance và không đoán thực thể không có chứng cứ. Với quota/latency hiện tại, ưu tiên hotword từ **context/history được phép**, rồi read hợp lệ để resolve thực thể, hơn gọi thêm LLM sửa cả transcript. Không lấy hidden state làm hotword.

| ASR đã đọc / tác giả, năm | Số liệu và trích nguồn | Kết luận |
|---|---|---|
| [PhoWhisper-medium card](https://huggingface.co/vinai/PhoWhisper-medium), [bảng gốc](https://github.com/VinAIResearch/PhoWhisper), Thanh-Thien Le, Linh The Nguyen, Dat Quoc Nguyen/VinAI, 2024 | Dòng bảng: “769M \|8.27 \|4.97 \|14.12 \|26.85”; cột CMV–Vi, VIVOS, VLSP2020 task1/task2. Card BSD-3-Clause. | Dưới1B, WER VIVOS4,97; **không thể kết luận tốt nhất hiện nay** từ bảng khác dataset. Không tải model chỉ để khảo sát. |
| [Qwen3-ASR-0.6B card](https://huggingface.co/Qwen/Qwen3-ASR-0.6B), Qwen, 2026 | Card liệt kê “Vietnamese (vi)”; metadata tensor “total”:938008576; Apache2.0. | Thực tế toàn checkpoint≈0,938B, dưới1B. Bảng đa ngôn ngữ gộp cả Việt, **không coi WER trung bình là WER Việt**. Giữ ASR2 hiện có để cô lập agent; kiểm gain riêng bằng paired audio. |

Nguồn đã đọc chưa xác nhận một ASR<1B “tốt nhất Việt” trên cùng LifeMate. Truy vấn Gipformer trả401; đánh dấu chưa kiểm chứng, không đề xuất dựa trên tên/số theo trí nhớ. Qwen có context input nhưng chưa có số WER hotword Việt dưới setting của ta; mọi gain là giả thuyết.

## 7. Audio-LLM end-to-end: chưa đủ căn cứ chọn

| Card thật | Ngày/license/tham số kiểm được | Vì sao không chọn chính |
|---|---|---|
| [Qwen2.5-Omni-3B](https://huggingface.co/Qwen/Qwen2.5-Omni-3B), Qwen, 2025 | HF repo created2025-04-30 (không thay ngày release); Qwen Research non-commercial; tensor toàn bộ **5.537120672B**, không phải tổng3B. | Chưa kiểm được WER Việt và tool call tiếng Việt từ card. Chưa chốt ranh giới LLM<5B sau tách audio/vision/talker. Không thêm ASR khác vì tổng dễ vượt6B. |
| [Phi-4-multimodal-instruct](https://huggingface.co/microsoft/Phi-4-multimodal-instruct), Microsoft, 2025 | Card: “Release date: February 2025”; MIT; metadata **5.574460384B** toàn checkpoint. | Có function calling nhưng danh sách ngôn ngữ/audio benchmark đọc được không có xác nhận Việt. WER6,14% aggregate trong card **không phải WER Việt**. |
| [Gemma3n card](https://ai.google.dev/gemma/docs/gemma-3n/model_card), Google, 2025 | Card: “effective size of 2B and 4B parameters”; full E2B metadata **5.439438272B**, Gemma terms; trang cập nhật2025-06-17. | E2B không đồng nghĩa tổng2B. HF card trực tiếp trả401; chưa kiểm WER Việt/tool schema protocol và LLM<5B. Chưa có artifact đủ chứng cứ hợp luật. |

Không download ba model này. Cả ba chỉ là ứng viên **bị loại ở cổng bằng chứng**, không phải phương án sẵn sàng inference. Không coi thiếu số liệu là chứng minh chúng không biết tiếng Việt.

## 8. Synthetic data và bài thi tương tự

[Điều khoản BTC](https://api-challenge.zalo.ai/fe/api/config-detail?name=rule&title=1&utm_source=default&utm_medium=default&utm_campaign=default), Zalo AI Challenge2026, bản đọc 04/11: “Synthetic data may be generated with other services or models (LLM, TTS, …) during development”. Phần tiếp theo cấm dùng chúng inference và cấm label public/private để train/tune. Ghi nhận này thay trạng thái “chưa được phép” của L1 ban đầu. Chỉ thị L chặt hơn: chỉ dùng train partition; vì vậy không nhập benchmark ngoài để train. Không chi tiền hoặc tự gọi teacher trả phí.

Kế hoạch hợp phạm vi: thay thực thể nhất quán trong **mẫu train có thể replay**; paraphrase tiếng Việt giữ phủ định, giờ, số, đơn vị, người nhận; dùng bộ kiểm schema + replay/scorer để reject. Nếu chỉ thay câu mà environment không có thực thể tương ứng thì loại, không bịa final_state. TTS chỉ phát triển, kiểm license voice/model và ngày phát hành, không clone giọng người thật không có quyền. SFT prompt/label phải cùng protocol và raw tool responses. Tỷ lệ empty/ask/action đo từ train, không oversample empty máy móc.

[STOP Quality winner](https://arxiv.org/abs/2305.01620), Siddhant Arora và cộng sự/CMU–Sony, 2023: “exact match accuracy of 80.8, which won the 1st place at the challenge”. Nhóm kết hợp pipeline và end-to-end ở output; bài học là tách lỗi ASR/NLU và đo ensemble trước, nhưng ensemble nhiều model có thể vượt tham số/latency LifeMate. Không đề xuất chạy ensemble đó.

[STOP low-resource winner](https://arxiv.org/abs/2305.01194), Hayato Futami và cộng sự/Sony–CMU, 2023: “accuracy 63.3/75.0 (average: 69.15) for reminder/weather domain”. Paper dùng ASR/NLU riêng, MLM thay token/label và retrieval ví dụ; nhắm scarcity và intent/slot, là căn cứ cho pilot train-only retrieval/augmentation. Abstract xác nhận hạng1; không suy ra bao nhiêu điểm do từng kỹ thuật riêng. Hai điểm trên là EM parsing, không phải stateful call F1. Chưa xác minh được một lời giải Zalo speech trước đây đáp ứng đầy đủ artifact/nguồn, nên không dùng làm căn cứ chính.

## 9. Cổng model chính và ngày phát hành

Hai model **đang có** được chọn cho phương án chính/dự phòng: Qwen3.5-4B và ASR2 từ Qwen3-ASR-0.6B. Cards có tên/parameter nominal và Apache2.0. Card không ghi ngày release rõ; đối chiếu [release log Qwen3.5](https://github.com/QwenLM/Qwen3.5) “2026-03-02: Qwen3.5-9B, Qwen3.5-4B, Qwen3.5-2B, and Qwen3.5-0.8B are now available” và [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR) “2026.1.29”/“We have released”. Cả hai trước26/10/2026; không dùng `createdAt` một mình làm chứng cứ phát hành. Metadata HF toàn tensor bảo thủ 4.659865088B+0.938008576B=**5.597873664B**, LLM<5B và tổng<6B. Đây chưa thay tensor audit bộ deploy và provenance fine-tune riêng. Không tính nhầm tên4B+0.6B là tổng thực; không thêm model embedding/reranker trước audit.

## 10. Quyết định khảo sát

Ưu tiên controller grounding/stop và scorer-filtered trajectory SFT. BM25 là thử rẻ đang có control; grammar thêm sau khi protocol thống nhất và chứng minh không làm giảm semantic score. DPO chỉ sau khi có cặp hữu ích; GRPO, đổi ASR, end-to-end chưa là ưu tiên. Không có nguồn nào chứng minh các thay đổi này đưa LifeMate vượt90; mức tăng cần đo tuần tự với control, confidence interval và gate state/calls/latency.

## 11. Cập nhật thử nghiệm L4 ngày05/11

BoN12train đãchốt3empty/3ask/6action, greedy+N4:41,6667→45,8333oracle; chỉ mộtmẫu tăng0→0,5, fullsuccess5/12khôngđổi, ask0/3. Đây là headroom nhỏ của pilot chứ không phải gain RFT; chưa mở rộng sampling/GRPO từ model chưa sửa (L-0024, `outputs/l10-bon-audit-01.json`).

Grammar MLX6decode paired3case: baseline vàconstrained đều3/3 đúngschema+ngữ nghĩa, từngcặp output giốngnhau. Setup1,468s, delta+0,249/+0,023/+0,111s; maskmedian21,912ms gồmMLXsync nên không là overhead parser thuần. Attempt01 thiếuTorch do adapterTransformers, retry02 dùng TokenEnforcerTokenizerData đãpassCPU; không càiTorch. Chưa chứngminh gainLifeMate hoặc tương thíchT4 (L-0025/L-0026, `outputs/l10-grammar-generate-02.json`).

H1 BM25 audio đã hoàn tất (L-0028): **25,534670 so17,881161**, +7,653509đ, pairedCI95[2,188244;13,491659]. 18coreSHA và534transcriptASR giốngcontrol; state64/152 so58/152; false-empty32 so17; true-empty7/11 so4/11. Kết luận: giữ retrieval để xác nhận T4, tiếp tục tách stop/ask; chưa có bằng chứng grammar/RFT hoặc phối hợp các khối đạt90. Cảgold/audio là Mac diagnostic60s, không phải score30s/A30. Nguồn `outputs/l10-dynamic-audio-paired-01.json`.
