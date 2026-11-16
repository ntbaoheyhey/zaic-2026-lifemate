# LifeMate — Nghiên cứu model tiếng Việt v6

Kiểm tra ngày 03/11/2026. **Đề xuất hiện tại: giữ Qwen3.5-4B + Qwen3-ASR-0.6B.** Chưa có bằng chứng đủ để đổi ngay; nên đo ASR fine-tune đã có trước, rồi ưu tiên PhoWhisper-medium, Whisper turbo và một hướng ASR nhỏ chuyên tiếng Việt. Dùng hết tham số không phải mục tiêu chất lượng.

## 1. Luật và ngân sách thực

[Rule và Submission Guidance của BTC](https://challenge.zalo.ai/portal/lifemate) được đọc trực tiếp ngày 03/11: LLM <5B, tổng model inference <6B, context runtime ≤16.384, offline, 30 giây; model/dataset công khai trước 26/10/2026. Hạn solution Docker/freeze là **16/11/2026 lúc 23:59 GMT+7**. [Checklist trong repo](../../docs/submission-checklist.md) chưa đủ để xác nhận mốc này; nguồn xác nhận là portal, không phải suy từ prompt nội bộ.
BTC chưa giải thích trong các mục đã đọc việc tính embedding, tied head, MTP, vision tower hoặc tham số phụ lượng tử hóa. Vì vậy chưa thể coi “tensor đếm được” là cách BTC đã chấp nhận. Báo cáo dùng khai báo thận trọng để sàng lọc và giữ thêm biên khi chưa rõ.

| Cách tính từ [G2](g2-model-tensor-audit-01.json), đối chiếu [P0](p0-model-tensor-audit.json) | LLM | ASR | Tổng | Còn dưới 6B, chưa adapter |
|---|---:|---:|---:|---:|
| Tensor native khôi phục từ MLX | 4.539.265.536 | 782.426.112 | 5.321.691.648 | 678.308.352 |
| Khai báo base thận trọng | 4.659.865.088 | 938.008.576 | 5.597.873.664 | 402.126.336 |
| Tensor MLX tính cả scale/bias lượng tử hóa | 4.670.665.216 | 801.050.624 | 5.471.715.840 | 528.284.160 |

Phần dư là **0,402–0,678B**, không phải 1B. Thay ASR khi giữ LLM phải có ASR <1.340.134.912 theo khai báo; nếu BTC tính cả phụ lượng tử hóa của LLM, trần giảm còn 1.329.334.784. Cách native cho trần 1.460.734.464 nhưng chưa dùng để duyệt model mới.
LoRA LLM 16.232.448 và ASR 5.046.272 cộng 21.278.720 nếu chạy rời; biên khai báo lúc đó còn 380.847.616. Sau merge đúng vào trọng số cùng shape không cộng adapter lần nữa; vẫn phải audit bundle cuối. [ASR export](p2-asr-finetune-v5-summary.json), [kế hoạch LoRA LLM](p5-lora-static-plan-01.json).
Header [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B/tree/main) gồm language 4.205.751.296, vision 333.514.240 và MTP 120.599.552. Không tự trừ các phần này hay embedding chỉ vì inference text không dùng chúng; “4-bit” giảm bộ nhớ, không biến 4,66B thành 1B tham số.

## 2. Bằng chứng LifeMate đã đo

[BEST](BEST.json) C1+L3+E5+L5 đạt gold 32,425856 và audio 14,818296, tức audio/gold **45,70%**; timeout audio 1/152. Khoảng cách này là lý do ưu tiên ASR, chưa phải chứng minh mọi lỗi agent đều do ASR.

| ASR, cùng 152 dev-A và 534 audio duy nhất | CER / WER toàn bộ audio | Recall tên/chuỗi | P50 / P95 mỗi mẫu | Trạng thái |
|---|---|---|---|---|
| [Control Qwen 8-bit](../../outputs/m2-control-asr-v5-01/summary.json) | 20,670846% / 36,531656% | 11/26 | 0,5803 / 1,7761 giây | Đã đo; BEST đang dùng. |
| [Qwen bf16 A1](../../outputs/m2-a1-asr-v5-01/summary.json) | 20,617555% / 36,217066% | 11/26 | 0,8761 / 2,8282 giây | CER giảm 0,0533 điểm; [agent A1](m3-a1-audio-v5-summary.json) tăng 1,4693 điểm nhưng CI qua 0 nên không giữ. |
| [Qwen ASR fine-tune epoch396](p2-asr-finetune-v5-summary.json) | Chưa có | Chưa có | Chưa có | Train/export hoàn tất; `quality_measured=false`. |
| Các ứng viên mới trong báo cáo | **Chưa đo** | Chưa đo | Chưa đo | Mac đang có reservation/job model của chat khác. |

Control mất 15/26 slot `name-or-other-text` có trong gold; nhóm này gồm cả chuỗi không phải tên riêng. Recall số 13/17, tiền 3/3, ngày giờ không có mẫu gold-present nên không tính recall. Không coi 235 chuỗi không xuất hiện trong gold là lỗi ASR.
CER/WER dùng NFC, chữ thường, bỏ dấu câu và giữ khác biệt số viết chữ/số bằng chữ số. P95 mỗi mẫu bao gồm lịch sử nhiều đoạn; P50/P95 từng đoạn của control là 0,1714/0,3556 giây, **không phải latency cố định cho audio 7 giây**. Selection SHA-256: `fdd893e4f1ad988dd910ab46d8a1d79ff898959b0a8a4a7f4754bad2c72545ec`.
E6 Qwen3-4B-Instruct-2507 giảm **3,981307 điểm gold**, CI qua 0, timeout 5→10 theo [journal](experiments.jsonl). Đây là bằng chứng tại bài toán này mạnh hơn suy luận từ tên model hoặc bảng benchmark khác phiên bản.

## 3. ASR: bằng chứng công bố và khả năng chuyển

H = tự cộng shape trong header safetensors; T = đếm tensor checkpoint sau chuyển đổi không đổi dtype; C = số từ config/model card, chưa kiểm trọng số; A = metadata Hub. Ngày “upload” là bằng chứng lịch sử file, không khẳng định thời điểm chuyển repo private→public. Bảng không suy WER LifeMate từ WER benchmark khác.

| Ứng viên và nguồn | Tham số | Phát hành / dấu vết trọng số | Licence | WER/CER tiếng Việt công bố; đánh giá |
|---|---:|---|---|---|
| [PhoWhisper-medium][pho] | **763.857.920 T**; quảng bá 769M | Upload 18/02/2024 | BSD-3-Clause | [VinAI](https://github.com/VinAIResearch/PhoWhisper): WER CMV–Vi14 **8,27**, VIVOS **4,97**, VLSP2020 T1 **14,12**, T2 **26,85**. Vừa ngân sách; ưu tiên thử. |
| [Whisper large-v3-turbo][turbo] | **808.878.080 H** | 01/10/2024 | MIT | Card không có điểm tiếng Việt tách riêng đủ dùng ở đây. Tổng khai báo với LLM **5.468.743.168**; ưu tiên nhờ backend thuận lợi, chưa có bằng chứng thắng Qwen trên tên riêng. |
| [Gipformer1.5-68M-RNNT][gip] | **68.625.511 C** | Upload 21/08/2026 | MIT | Card: WER VIVOS **4,25**, Common Voice **6,45**, VLSP-T1 **13,37**, FLEURS-vi **12,65**; cùng bảng Qwen0.6B là 10,23/16,68/18,62/13,11. Chuẩn hóa số thành chữ, khác evaluator nhóm. Rất đáng thử dù nhỏ hơn. |
| [Nemotron 3.5 ASR streaming 0.6B][nem] | **637.997.088 H** | Card: 04/06/2026 | OpenMDW-1.1 | FLEURS-vi WER LangID **12,29** ở chunk320ms, **11,18** ở1,12s; auto12,40/11,22. Chunk là độ trễ thuật toán, không phải thời gian chạy toàn audio. |
| [Parakeet CTC 0.6B vi][par] | Khoảng 600M C | Upload 17/01/2026 | NVIDIA Open Model License | Card: VIVOS blind **5,96**, MCV20 in-domain **8,58**, FLEURS in-domain **6,86**. Checkpoint `.nemo` có gate; chưa tải/đếm, chưa xác minh backend Mac. |
| [Fun-ASR-MLT-Nano-2512][fun] | Khoảng 800M C | Repo/trọng số 12/2025 | Apache-2.0 | Có tiếng Việt trong 31 ngôn ngữ; chưa tìm thấy bảng WER-vi riêng đáng dùng. Không gán benchmark bản Fun-ASR-Nano thường cho bản MLT. |
| [ChunkFormer CTC large vi][chunk] | Khoảng 110M C | Upload 04/02/2025 | CC BY-NC4.0 | Card: VIVOS **4,18**, CommonVoice **6,66**, VLSP-T1 **14,09**. Cần làm rõ điều khoản phi thương mại trước khi chọn. |
| [wav2vec2-base-vietnamese-250h][wav] | Khoảng 95M C | Checkpoint 30/08/2021 | File **CC BY-NC-SA4.0**, card ghi NC4.0 | Bảng so sánh của [ChunkFormer][chunk]: VIVOS10,77/CV18,34/VLSP-T1 13,33. Có mâu thuẫn licence; chưa duyệt. |
| [Qwen3-ASR-1.7B][q17] | **2.349.217.408 H**; unique tối thiểu 2.038.052.480 | 29/01/2026 | Apache-2.0 | [Paper](https://arxiv.org/html/2601.21337v1) đa ngôn ngữ; bảng Gipformer cho FLEURS-vi10,13. **Loại vì ngân sách**, kể cả bỏ head tied 311.164.928. |
| [PhoWhisper-large](https://huggingface.co/vinai/PhoWhisper-large) | **1.543.304.960** từ meta/config; card1,55B | Upload 19/12/2023 | BSD-3-Clause | VinAI: CMV8,14/VIVOS4,67/T1 13,75/T2 26,68. Tổng với LLM native 6.082.570.496: **loại**. |
| [suzii/vi-whisper-large-v3-turbo](https://huggingface.co/suzii/vi-whisper-large-v3-turbo) | 808.878.080 H | Upload 09/01/2025 | Không khai báo licence riêng | Chưa tìm thấy held-out WER-vi đủ kiểm chứng; không chọn chỉ vì tên “vi”. |

Khả năng triển khai dưới đây là **tài liệu hỗ trợ hoặc suy luận kỹ thuật**, chưa phải chạy thành công trên Mac này. Không có số đo tin cậy để hứa latency cho audio 7 giây trên M3/A30; tất cả ứng viên mới vẫn ghi **chưa biết**. Số tương đối “turbo nhanh hơn large” của [OpenAI](https://github.com/openai/whisper#available-models-and-languages) không quy đổi thẳng sang LifeMate.

| Họ model | Context / hotword | Backend offline và công sức | Fine-tune bằng train gốc |
|---|---|---|---|
| PhoWhisper / Whisper turbo | Initial prompt/token prefix để bias, không bảo đảm hotword | Transformers/CUDA có sẵn; MLX qua adapter mới, cần kiểm strict load và parity. Công sức vừa. | Có; chỉ 1.081 mẫu train gốc, giữ loss-dev bên trong train riêng. |
| Gipformer | Decoder có thể mở rộng bias; chưa xác minh hotword trong wrapper chính thức | [Icefall/PyTorch hoặc sherpa-onnx CPU](https://github.com/ggroup-ai-lab/gipformer); không MLX/Transformers native. Công sức vừa; cần count checkpoint, decoder/tokenizer parity. | Kiến trúc cho phép; repo hiện tập trung inference, chưa xác nhận recipe fine-tune đi kèm. |
| Nemotron streaming | Prompt LangID vi-VN; không đồng nghĩa danh sách tên hotword | [Transformers ≥5.13/NeMo CUDA][nem]; chưa kiểm MPS/MLX. Công sức vừa–cao. | NeMo hỗ trợ adaptation; chưa đo chi phí với train nhóm. |
| Parakeet / ChunkFormer / wav2vec2 | CTC có thể kết hợp lexicon/LM hoặc beam bias; wrapper và trọng số phụ phải tính riêng | NeMo/CUDA; PyTorch/ONNX; Transformers cho wav2vec2. Mac chưa kiểm. | Có về kỹ thuật; licence/gate vẫn phải giải quyết. |
| Fun-ASR-MLT-Nano | FunASR có context/hotword; hiệu quả bản MLT chưa đo | FunASR/PyTorch/CUDA, không MLX native; cần port adapter. | Có recipe trong hệ FunASR; chưa đo train nhóm. |
| Qwen3-ASR | Text context có sẵn | MLX/Transformers/CUDA đã có trong repo cho 0.6B; 1.7B không vừa. | 0.6B đã fine-tune; ưu tiên đo artifact hiện có. |

MIT yêu cầu giữ thông báo bản quyền/licence; BSD-3-Clause thêm disclaimer và không dùng tên tác giả để quảng bá; Apache-2.0 yêu cầu licence/NOTICE khi áp dụng và ghi thay đổi. Các licence này cho phép sử dụng/sửa/phân phối với điều kiện tương ứng. [MIT](https://opensource.org/license/mit), [BSD](https://opensource.org/license/bsd-3-clause), [Apache](https://www.apache.org/licenses/LICENSE-2.0).
[OpenMDW-1.1](https://openmdw.ai/license/1-1/) cho phép dùng/sửa/phân phối theo thông báo nguồn/licence. [NVIDIA Open Model License](https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/) cho phép dùng thương mại/phái sinh, yêu cầu licence và Notice khi phân phối, cùng điều khoản Trustworthy AI. Parakeet phải theo licence của **artifact HF thực tải**, không lấy licence NIM của sản phẩm khác. [CC BY-NC](https://creativecommons.org/licenses/by-nc/4.0/) chỉ cho mục đích phi thương mại; có giải thưởng không tự chứng minh được phép hay bị cấm. wav2vec2 còn yêu cầu ShareAlike theo [file đi kèm](https://huggingface.co/nguyenvulebinh/wav2vec2-base-vietnamese-250h/blob/main/CC-BY-NC-SA-4.0.txt).

## 4. LLM: chưa có ứng viên vượt cả hai điều kiện

Tất cả context trong bảng là khả năng model; runtime LifeMate vẫn khóa 16.384. “Có tools” nghĩa đã thấy format/template do nhà phát hành cung cấp, không chứng minh agent chính xác. Benchmark đa ngôn ngữ trung bình không được đổi tên thành điểm tiếng Việt.

| Model, nguồn | Tham số; context; tools | Phát hành; licence | Tool calling / tiếng Việt công bố và kết luận |
|---|---|---|---|
| [Qwen3.5-4B][q35], mốc đối chiếu |4.659.865.088 H;262.144; có |02/03/2026;Apache-2.0 |BFCL-v4 **50,3**, TAU2 **79,9** (airline có sửa theo card); MMMLU76,1/MMLU-ProX71,5 là trung bình nhiều ngôn ngữ. Chưa có VMLU cùng protocol trong card. |
| [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) / [Instruct-2507][q3] |4.022.468.096 H;40.960 /262.144; có |28/04/2025 / upload05/08/2025;Apache-2.0 |2507 BFCL-v3 **61,9**, không so trực tiếp v4. Không có bằng chứng hơn đồng thời về tools và tiếng Việt; E6 đã trượt. Không suy ngày phát hành từ hậu tố2507. |
| [Qwen2.5-3B-Instruct][q25] |3.085.938.688 H;32.768; có |19/09/2024;**Qwen Research License** |Chưa có cặp benchmark tools+Vi với Qwen3.5. Licence chỉ non-commercial research/evaluation; thương mại cần phép riêng, **không phải Apache**. |
| [Phi-4-mini-instruct][phi] |3.836.021.760 H;131.072; có |02/2025;MIT |Card có format function-calling nhưng không nêu BFCL/Vi đủ so sánh; không chứng minh vượt baseline. |
| [SmolLM3-3B][smol] |3.075.098.624 H;65.536; có |08/07/2025;Apache-2.0 |Card BFCL 92,3 non-thinking / 88,8 thinking, protocol khác v4. GlobalMMLU là đa ngôn ngữ, không có đối chứng Vi+tools cùng Qwen3.5. |
| [Qwen-SEA-LION-v4-4B-VL][sea] |4.437.815.808 H cả vision;262.144; có |[04/12/2025](https://sea-lion.ai/blog/announcing-qwen-sea-lion-v4-4b-8b-additional-vision-language-models-for-southeast-asia/);MIT + nghĩa vụ base Qwen Apache |SEA-HELM overall 46,53 so Qwen3-VL-4B 44,72; có tác vụ Việt, nhưng đây là trung bình SEA, không phải riêng Việt. Chưa có BFCL đối chứng Qwen3.5; chưa đủ lý do đổi. |
| [Gemma3-4B-it](https://huggingface.co/google/gemma-3-4b-it) |4.300.079.472 A;131.072; chưa xác minh template tools chính thức của bản này |12/03/2025;Gemma terms |Có đa ngôn ngữ; chưa đủ cặp tools+Vi với baseline. Gated weights; không coi ví dụ prompt gọi hàm là template tools đã xác minh. |
| [Gemma3n-E4B-it](https://huggingface.co/google/gemma-3n-E4B-it), [Gemma4 E2B/E4B](https://ai.google.dev/gemma/docs/core/model_card_4) |7.849.978.192 A /5.123.178.979 H /7.996.157.418 H |2025 /04/2026;Gemma terms /Apache-2.0 |Gemma4 có tools và 128K nhưng **full tensor vượt5B**; E2B/E4B là effective size. Header gồm 928 buffer elements, trừ vẫn vượt. Loại theo cách tính thận trọng. |
| [Llama3.2-3B-Instruct][llama] |3.212.749.824 A;131.072; có |25/09/2024;Llama3.2 Community |BFCL-v2 **67,0**, không so v4; tiếng Việt không nằm trong 8 ngôn ngữ hỗ trợ chính thức. Điều khoản attribution/AUP riêng. |
| [PhoGPT-4B-Chat](https://huggingface.co/vinai/PhoGPT-4B-Chat) |3,7B C;8.192; chưa có tools chính thức |Checkpoint 01/2024;BSD-3-Clause |Có nghiên cứu tiếng Việt, nhưng **không đủ 16K và tools**. |
| [Llama3.2-3B-Instruct-Frog](https://huggingface.co/phamhai/Llama-3.2-3B-Instruct-Frog) |3.212.749.824 H;131.072; kế thừa Llama, chưa kiểm tools sau fine-tune |Checkpoint 10/2024;Llama3.2 |Tự báo VMLU **45,13**; không có BFCL và Qwen3.5 cùng phép đo. |
| [Phi-4-mini-instruct-Vi](https://huggingface.co/dinhnhat241103/Phi-4-mini-instruct-Vi) |Base 3.836.021.760; NF4 chưa khôi phục count riêng; 131K từ base; tools chưa kiểm |25/05/2025;card Apache-2.0, base MIT |Tự báo VMLU **42,84**; thiếu tool benchmark. Không lấy2.275.994.001 phần tử packed làm số tham số. |
| [lab21 Qwen3.5-4B CSKH LoRA](https://huggingface.co/Thihny/lab21-qwen3.5-4b-cskh-lora) |Adapter 32.464.896 H + base; 262K từ base |08/10/2026;adapter MIT + base Apache-2.0 |Phân loại ticket JSON, không phải bằng chứng tăng tool calling tổng quát; chưa có cặp benchmark Việt+tools. |

Tra cứu VinAI/Viettel/FPT/Zalo chưa xác lập thêm model <5B đáp ứng đủ điều kiện và vượt baseline trên cả hai trục. Ví dụ [ViettelSolutions](https://huggingface.co/VTSNLP/Llama3-ViettelSolutions-8B) là 8B; [FPT Token Factory](https://marketplace.fptcloud.com/en) là danh mục dịch vụ, không chứng minh có trọng số nhỏ riêng tải offline. Đây là giới hạn tìm kiếm, không khẳng định không tồn tại model phù hợp.

## 5. Dùng phần dư theo cách khác

| Phương án | Bằng chứng / chi phí tham số | Đánh giá |
|---|---|---|
| [vn-spell-correction-base][spell] |225.950.976 H, Apache-2.0, release 30/04/2026; accuracy lỗi synthetic light 98,32% / heavy 97,03%; [OOD tự báo 79,62%](https://nom-vn.nrl.ai/vi/models). Tổng khai báo 5.823.824.640. |Vừa ngân sách nhưng lỗi gõ/OCR khác nhầm âm/tên riêng. Có thể sửa sai tên đúng và tăng latency; chưa chọn cho pipeline. |
| [punctuation-restoration-small][punct] |140.643.846 H, Apache-2.0; v1.0 03/10 và v1.1 09/10/2026. FLORES-vi F1 **0,851** cased/**0,776** lowercase. Tổng 5.738.517.510. |Chỉ chèn dấu câu, không sửa từ. Evaluator bỏ dấu câu nên không kỳ vọng CER giảm; lợi ích agent cần phép đo riêng. Pin v1.1 trước cutoff; main còn thay tài liệu sau 26/10. |
| Chuẩn hóa số/giờ bằng luật tổng quát |0 tham số; không cần model mới. |Có thể giảm khác biệt biểu diễn, cũng có thể đổi ý nghĩa. Chỉ thiết kế từ train; không hard-code giá trị dev. CER giảm do normalization chưa chứng minh agent tốt hơn. |
| Qwen ASR bf16 hoặc fine-tune hiện có |Không tăng kiến trúc; bf16 đã đo như mục2. |Không chạy lại bf16 chỉ vì còn dư. Đo fine-tune epoch396 là bước có sẵn, chi phí chuyển thấp nhất. |
| Giữ biên an toàn |0 chi phí chuyển; giữ 402M theo khai báo. |**Khuyến nghị hiện tại** khi BTC chưa rõ cách tính và chưa ứng viên nào qua quality gate. |

## 6. Đề xuất và trạng thái thực hiện

**(a) Đổi ngay:** không có ứng viên được đề xuất. Giữ BEST; chi phí GPU mới cho nghiên cứu này **0 giờ**. Bước kế tiếp hợp lý của phiên v6 là đo ASR fine-tune đã export, không cần train lại để biết CER/recall.
**(b) Đáng thử:** khi Mac rảnh, thứ tự PhoWhisper-medium → Whisper turbo; lựa chọn thứ ba ưu tiên Gipformer nếu adapter ONNX/count/license được xác minh, Nemotron là phương án thay thế chứ không chạy ứng viên thứ tư. PhoWhisper có benchmark Việt và đường chuyển thuận lợi; Gipformer có bằng chứng cùng bảng hơn Qwen0.6B trên nhiều tập, nhưng chưa biết tên riêng LifeMate. ASR nhỏ tốt hơn vẫn đáng chọn dù còn dư nhiều tham số.
Mỗi ứng viên phải chạy đủ 152 dev-A/534 audio cùng ID, CER/WER/recall từng loại/P50/P95, không text context từgold/dev. Lọc CER giảm, recall tên/chuỗi ≥11/26, P95 mỗi mẫu ≤2,7761 giây so control; sau đó mới xin phạm vi đo agent riêng. Smoke, strict-load hay unittest không thay phép đo này.
Nếu ASR thắng và người dùng cho phép tích hợp, dự trù **1–2 giờ GPU** để fine-tune lại ASR là ước lượng từ yêu cầu, chưa được đo cho Whisper/Zipformer/NeMo; còn cần audio gate và CUDA parity. Đổi LLM dự trù **9–25 giờ GPU** để render/train lại LoRA và đo lại cấu hình, cũng là ước lượng, chưa có lý do khởi động.
**(c) Không nên:** Qwen ASR 1.7B/PhoWhisper-large với LLM hiện tại; model effective 4B nhưng full >5B; model không rõ licence hoặc chưa giải quyết NC; đổi LLM chỉ dựa BFCL khác phiên bản, VMLU tự báo hay nhãn tiếng Việt. Không thêm corrector chỉ để lấp ngân sách.

Đã tải riêng hai checkpoint vào `outputs/model-research/`, kiểm SHA-256 LFS và chuẩn bị [adapter](../../scripts/model_research_asr.py) cùng [test](../../tests/test_model_research_asr.py). Adapter dùng evaluator ASR hiện có, chỉ 152 dev-A, offline, fp16 greedy Vietnamese, không prompt hoặc context chữ; các đoạn lịch sử được chép riêng; resume khóa hash dữ liệu/audio/config/backend/source. Backend **chưa được load/inference** nên chưa xác nhận chạy end-to-end. Full unittest với `LIFEMATE_DATA_ROOT`: **426 test đạt**; Ruff lint và format toàn repo đạt.
PhoWhisper `.bin` được đọc CPU bằng `torch.load(weights_only=True)`, kiểm output head bằng embedding rồi bỏ tensor trùng, giữ dtype và lưu safetensors. Đây là chuyển định dạng/đếm tensor, không phải inference hay fine-tune. Provenance/hash nằm trong `download-manifest.json` của từng model.
Mac có reservation `pub-l5-01` active và supervisor PID 20543 bắt đầu 03/11 lúc 23:06:27; đã kiểm PID/command/start time, không đọc prediction. Vì slot vẫn bị chiếm trong lúc hoàn tất báo cáo, **không chạy model nghiên cứu, không có CER mới và không thêm journal row giả**. Reservation nghiên cứu được trả lại khi kết thúc; không có job chờ tự chạy.
Nếu tiếp tục đo, cần claim atomic `model-research-asr` khi không có job/reservation khác; chạy detached bằng `launch_job.py`/`detach_job.py` với state riêng `outputs/model-research-state.json` nằm cùng thư mục để dùng chung `outputs/model-job.lock`; adapter còn kiểm reservation chung và worker identity trước load. Mỗi run thật ghi đúng một journal row; không đưa transcript vào Git.
Việc người dùng cần quyết sau nghiên cứu: có cho phép đưa ứng viên đã qua phép đo vào `configs/models.json` và mở phạm vi train/agent hay không; có hỏi BTC về tensor/tied head/MTP/vision/adapter và licence NC hay không. Nghiên cứu này chưa yêu cầu quyết định đó để hoàn thành báo cáo.

### Nguồn pinned và khả năng kiểm lại

Metadata/config/card/header cùng lịch sử commit được lưu local gitignored tại `outputs/model-research/evidence/`; mỗi audit có revision, số phần tử và hash **header**, không nhầm với hash toàn trọng số. Các model không có safetensors hoặc gated được ghi C/A rõ ràng. Model card có thể cập nhật benchmark sau ngày phát hành; điều kiện cutoff áp dụng checkpoint sử dụng.
Turbo revision `41f01f3fe87f28c78e2fbf8b568835947dd65ed9`, weight SHA-256 `542566a422ae4f3fd23f1ba11add198fca01bbf82e66e6a2857b3f608b1eb9d1`.
PhoWhisper revision `55a7e3eb6c906de891f8f06a107754427dd3be79`, `.bin` SHA-256 `699b8650035692ceb72db1d24c2879654e1cf9fa2d422a3bb14ac990b5141c59`; safetensors chuyển đổi `c6c2863b971d4e53d62c4e96cf6bb77083c088db96a51f43272abb0a54cf884e`.

[pho]: https://huggingface.co/vinai/PhoWhisper-medium/tree/55a7e3eb6c906de891f8f06a107754427dd3be79
[turbo]: https://huggingface.co/openai/whisper-large-v3-turbo/tree/41f01f3fe87f28c78e2fbf8b568835947dd65ed9
[gip]: https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt/tree/dd9227dcd8705c13f33bdbe59728d546ab94480f
[nem]: https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b/tree/ea30d66debe3740a08b573244286791d423d6b3e
[par]: https://huggingface.co/nvidia/parakeet-ctc-0.6b-vi
[fun]: https://huggingface.co/FunAudioLLM/Fun-ASR-MLT-Nano-2512
[chunk]: https://huggingface.co/khanhld/chunkformer-ctc-large-vie
[wav]: https://huggingface.co/nguyenvulebinh/wav2vec2-base-vietnamese-250h
[q17]: https://huggingface.co/Qwen/Qwen3-ASR-1.7B
[q35]: https://huggingface.co/Qwen/Qwen3.5-4B
[q3]: https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507
[q25]: https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE
[phi]: https://huggingface.co/microsoft/Phi-4-mini-instruct
[smol]: https://huggingface.co/HuggingFaceTB/SmolLM3-3B
[sea]: https://huggingface.co/aisingapore/Qwen-SEA-LION-v4-4B-VL/tree/d0734aa1b8113fce90997a83c1e4afe2c37c6205
[llama]: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct
[spell]: https://huggingface.co/nrl-ai/vn-spell-correction-base/tree/ba1e57fc3bacdfb22bfa20b19db7182a6d1b0b6b
[punct]: https://huggingface.co/Horizon-Labs/punctuation-restoration-small/tree/ee31fdfc5304f876ea3b0dd72d30eda7e940b2b1
