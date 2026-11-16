# LifeMate — LLM dự phòng v6

Nghiên cứu ngày 03/11/2026. **Đề xuất tạm thời: Qwen3-4B-Instruct-2507 là dự phòng chính; Granite-4.0-Micro là phương án thứ hai cần đo.** Chưa có ứng viên mới được chứng minh vượt E6. Qwen3 đã có phép đo gold, nhưng cả hai chưa đủ bằng chứng để chuyển cấu hình nộp ngay.
Phần nghiên cứu nguồn và đối chiếu lịch sử đã làm; **phần smoke 10 và 152 dev-A gold mới chưa thực hiện** vì Mac có reservation submission active. Mục tiêu có thêm một bản dự phòng được kiểm chứng đầy đủ chưa đạt. Không thay BEST, allowlist hay pipeline; không train, Kaggle, audio, dev-B, validation hoặc public trong nghiên cứu này.

## 1. Phạm vi và cách đọc bằng chứng

Nguồn nội bộ: `research/lifemate/model-research-v6.md`, `research/lifemate/e6-v4-summary.json`, `research/lifemate/BEST.json`, `research/lifemate/g2-model-tensor-audit-01.json`, `research/lifemate/p0-model-tensor-audit.json`, `configs/models.json`, `src/lifemate/native_agent.py`, `src/lifemate/backends.py`.
H là cộng tích shape trong header safetensors của checkpoint ghim; A là metadata Hub; C là model card/config. H kiểm được cấu trúc khai báo, **chưa xác minh payload toàn trọng số**. Cache nguồn có revision, SHA-256 tài liệu/header và hash LFS được công bố tại `outputs/model-research/llm-backup-sources-01/`; chưa tải checkpoint mới đầy đủ. Mỗi repo có `run.json`; các audit cũ được dẫn từ báo cáo v6 trước.
Bảng dùng toàn bộ model, kể cả vision/MTP, không dùng active/effective size để vượt luật. Mọi ứng viên phải có LLM <5B và LLM + **0,94B ASR** <6B; lượng tử hóa không làm giảm số tham số. Sau merge LoRA và trên CUDA vẫn phải đếm lại. K là 1.024 token; context model khác giới hạn runtime LifeMate 16.384.
Ngày “upload” chỉ xác nhận lịch sử repo, không chứng minh ngày chuyển private→public. Checkpoint đề xuất phải có bằng chứng công khai trước 26/10/2026. Mốc freeze **16/11/2026** lấy từ yêu cầu người dùng; báo cáo v6 trước ghi đã đọc portal, nhưng phiên này chưa xác minh độc lập và `docs/submission-checklist.md` chưa xác nhận mốc đó.
BFCL-v2/v3/v4, subset function-calling, τ-bench và SEA-HELM không có cùng thang đo. Không xếp hạng bằng cách trộn các số này; điểm đa ngôn ngữ không được đổi tên thành điểm tiếng Việt. [BFCL chính thức](https://gorilla.cs.berkeley.edu/leaderboard.html).

## 2. Bảng sàng lọc rộng

“MLX/TF” dưới đây là đường triển khai được tài liệu hoặc mã nguồn hỗ trợ, **không phải đã chạy thành công trên Mac/CUDA của nhóm**. TF là Transformers. Với model bị loại sớm, chưa kiểm tiếp kernel/QLoRA là chủ ý; không coi ô thiếu là đã đạt.

| Model và nguồn | Tham số; context | Phát hành / licence | Tools và tiếng Việt | Kiến trúc, Mac/CUDA; quyết định |
|---|---|---|---|---|
| [Qwen3.5-4B][q35] | 4.659.865.088 H; 256K | 02/03/2026; Apache-2.0 | BFCL-v4 50,3; TAU2 79,9 với sửa đổi airline trong card; chưa có điểm Vi riêng tương đương. | DeltaNet + attention; MLX đã dùng, TF cần kiểm FLA cho tốc độ. Đây là BEST, không phải ứng viên mới. |
| [Qwen3-4B-Instruct-2507][q3i] | 4.022.468.096 H; 256K | [06/08/2025][qrelease]; Apache-2.0 | BFCL-v3 61,9; tools chính thức; E6 gold 27,83 là bằng chứng LifeMate. | Attention GQA, MLX 4-bit đã chạy; TF/SDPA không cần kernel recurrent. **Giữ làm dự phòng chính có điều kiện.** |
| [Qwen3-4B][q3] | 4.022.468.096 H cũ; 40K | 28/04/2025; Apache-2.0 | Tools chính thức; chưa có lợi thế Vi/tools tại LifeMate so 2507. | GQA, MLX/TF; không ưu tiên đo lại nhánh cũ. |
| [Qwen3-4B-Thinking-2507][q3t] | 4.022.468.096 H; 256K | 06/08/2025; Apache-2.0 | BFCL-v3 71,2; TAU1 retail 66,1/airline 48,0; template chỉ thinking. | GQA, MLX/TF; `enable_thinking=False` không tắt được thinking của bản này. Không ưu tiên với 256 output token/30 giây; chưa đo nên không khẳng định chắc chắn timeout. |
| [Qwen3-VL-4B-Instruct][qvl] | 4.437.815.808 H cả vision; 256K | Upload 11/10/2025; Apache-2.0 | Tools chính thức; chưa thấy bằng chứng Vi/tools vượt E6. | Attention + vision; MLX/TF có đường text; ưu tiên bản SEA-LION cùng base nếu nghiên cứu hướng Vi. |
| [Granite-4.0-Micro][gm] | **3.402.836.480 H**; 128K | [02/10/2025][grelease]; Apache-2.0 | BFCL-v3 **59,98**; template tools chính thức; Vi ngoài 12 ngôn ngữ công bố, chưa có điểm Vi. | **40 lớp attention**, dù config tên granitemoehybrid; [MLX 8-bit][gmlx], có thể tự chuyển 4-bit; TF/SDPA. **Dự phòng thứ hai, chưa kiểm chứng.** |
| [Granite-4.0-H-Micro][gh] | 3.191.396.096 H; 128K | 02/10/2025; Apache-2.0 | BFCL-v3 57,56; tools; chưa có điểm Vi riêng. | 36 Mamba2 + 4 attention; MLX 4-bit có sẵn, CUDA nhanh cần Mamba/causal-conv. Không ưu tiên để tránh lại rủi ro kernel hybrid. |
| [Granite-3.1-3b-a800m][g31] | 3.298.793.472 H; 128K | [18/12/2024](https://www.ibm.com/new/announcements/ibm-granite-3-1-powerful-performance-long-context-support-and-more); Apache-2.0 | Tools được tài liệu hóa; chưa tìm được đối chứng Vi/LifeMate tốt hơn E6. | MoE attention; 800M active không phải tổng; MLX/TF cần kiểm checkpoint cụ thể. Xếp sau Granite4 Micro. |
| [SmolLM3-3B][smol] | 3.075.098.624 H; 64K | 08/07/2025; Apache-2.0 | Card BFCL 92,3 nonthinking/88,8 thinking, chưa xác lập version/subset; cùng bảng Qwen3-4B 95,0/95,5. Vi không trong sáu ngôn ngữ chính. | GQA + NoPE; MLX 4-bit/TF. Template có schema nhưng mất lịch sử assistant tool_calls với input hiện tại; cần adapter. Xếp sau hai đề xuất. |
| [Phi-4-mini-instruct][phi] | 3.836.021.760 H; 128K | [26/02/2025][phirelease]; MIT | [Report][phipaper] BFCL 70,3, version chưa xác lập; format tools rõ; Vi không trong 24 ngôn ngữ công bố. | GQA, MLX 4-bit/TF; template nhận tools trong system message, không theo tools kwarg hiện tại. Cần adapter và đo Vi; chưa chọn. |
| [Qwen-SEA-LION-v4-4B-VL][sea] | **4.437.815.808 H**; 256K | [04/12/2025][searelease]; MIT + nghĩa vụ base Apache-2.0 | Có huấn luyện Vi; SEA-HELM overall **46,53 vs base 44,72**, không phải riêng Vi; chưa thấy BFCL phù hợp. | Attention + vision; [MLX 4-bit][seamlx], TF; template hợp protocol hiện tại. **Đáng đo thứ hai sau Granite**, chưa thay lựa chọn dự phòng chính. |
| [Ministral-3-3B-Instruct-2512 BF16][minis] | **3.849.090.048 H**; 256K | [02/12/2025][mrelease]; Apache-2.0 | Format tool Mistral chính thức; chưa tìm được số Vi/tools đủ so E6. | Attention + vision; MLX/TF; T4 dùng BF16 checkpoint nạp FP16/NF4, không dựa runtime FP8. Cần adapter riêng; chưa chọn. |
| [Llama-3.2-3B-Instruct][llama] | 3.212.749.824 A; 128K | 25/09/2024; Llama 3.2 Community | BFCL-v2 67,0; tools chính thức; Vi ngoài tám ngôn ngữ hỗ trợ. | GQA, MLX/TF; nguồn gated trả 401, chưa kiểm H trong phiên này. Chưa qua đủ audit để chọn. |
| [Hermes-3-Llama-3.2-3B][hermes] | 3.212.749.824 H; 128K | Upload 03/12/2024; card llama3, base Llama3.2 | Hermes tools được mô tả nhưng template kèm checkpoint bỏ schema/lịch sử calls; chưa có BFCL riêng bản 3B hay điểm Vi đủ dùng. | GQA, MLX/TF; cần hòa giải licence base và adapter. Không vào hai ứng viên đầu. |
| [xLAM-2-3b-fc-r][xlam] | 3.085.938.688 H; 32K | Upload 27/03/2025; **CC BY-NC 4.0** | Chuyên multi-turn tools; không chuyển điểm 8B/70B trong paper thành điểm 3B; Vi chưa biết. | Base **Qwen2**, MLX có thể chuyển/TF; tạm loại tới khi quyền dùng cuộc thi rõ. |
| [Hammer2.1-3b][hammer] | 3.085.383.680 H; 32K | Upload 12/12/2024; **Qwen Research License** | Card có BFCL-v3; tools chuyên dụng; Vi chưa biết. | Qwen2.5-Coder attention, MLX/TF khả thi; tạm loại vì licence, không gọi nhầm Apache. |
| [Qwen2.5-3B-Instruct][q25] | 3.085.938.688 H cũ; 32K | 19/09/2024; **Qwen Research License** | Có tools; chưa có bằng chứng vượt E6 ở Vi. | Attention, MLX/TF; tạm loại vì quyền dùng ngoài nghiên cứu phi thương mại chưa rõ. |
| [MiniCPM3-4B][mini] | 4B C, chưa H; 32K, mở rộng 128K | Upload 03/09/2024; **MiniCPM Model License** cho weights | BFCL-v2 76,0; format tools rõ; Vi chưa biết. | MLA, MLX có/TF cần custom implementation; Apache trên card không thay licence weights, thương mại cần đăng ký. Chưa đủ count/licence, tạm loại. |
| [GLM-edge-4b-chat][glm] | 4.327.984.128 H; **8K** | Upload 20/11/2024; **GLM-Edge License** | Template không có tools; Vi chưa biết. | Attention, TF có; không kiểm tiếp Mac vì **loại context/tools**; licence còn yêu cầu đăng ký thương mại/attribution. |
| [Intern-Decision-4B][intern] | 4.539.265.536 H; 256K | Upload 26/09/2026; Apache-2.0 | Model quyết định/calibration, dữ liệu ToolACE không chứng minh agent multi-turn hoàn chỉnh. | Base Qwen3.5 hybrid; MLX/TF cần kiểm; không giải quyết rủi ro kiến trúc hiện tại, chưa chọn. |
| [Intern-MemDec-4B][mem] | 4.547.129.856 H; 256K | Upload 06/08/2026; licence chưa giải quyết | Card yêu cầu backbone Intern-S2, không phải agent độc lập. | Decoder phụ hybrid; **loại** vì không phải bản thay thế độc lập trong ngân sách. |
| [Gemma3-4B-it][gemma] | 4.300.079.472 A; 128K | 12/03/2025; Gemma terms | Ví dụ prompt gọi hàm chưa chứng minh template tools shipped; chưa có đối chứng Vi đủ dùng. | Attention local/global + vision, MLX/TF; gated, chưa H và chưa xác minh tools nên chưa chọn. |
| [Gemma3n-E4B](https://huggingface.co/google/gemma-3n-E4B-it) / [Gemma4 E2B/E4B](https://ai.google.dev/gemma/docs/core/model_card_4) | 7.849.978.192 A / 5.123.178.979 H / 7.996.157.418 H | 2025 / 04/2026; Gemma terms / Apache-2.0 | Các bản mới có tools, nhưng effective size không phải full size. | **Loại >5B** theo audit v6 trước; không cần kiểm tiếp runtime. |
| [Llama-3.2-3B-Instruct-Frog][frog] | 3.212.749.824 H; 128K | Upload 22/10/2024; Llama3.2 | VMLU **45,13**; [benchmark tác giả][frogbench] function name 95,79%, exact match 51,05%, 2.899 mẫu single-turn/159 hàm. Không có đối chứng Qwen. | GQA, MLX chuyển được/TF; card Glaive khác JSON parameters trong template, cần adapter/multi-turn audit. Chưa chọn. |
| [Phi-4-mini-instruct-Vi][phivi] | Base 3.836.021.760; bản NF4 chưa khôi phục count; 128K | Upload 25/05/2025; card Apache-2.0, base MIT | VMLU **42,84**; tools sau fine-tune chưa kiểm. | GQA, cần chuyển NF4→MLX và giữ provenance/TF; **chưa qua count/tools**. Không coi phần tử packed là số tham số. |
| [Arcee-VyLinh][vy] | 3.397.103.616 H; 32K | Upload 29/10/2024; card Apache-2.0, base Qwen2.5-3B Research License | Việt hóa nhưng không có tool benchmark đáng dùng trong card. | Attention, MLX chuyển được/TF; **tạm loại vì nghĩa vụ licence upstream chưa giải quyết**. |
| [PhoGPT-4B-Chat][pho] | 3,7B C; **8K** | Upload 31/01/2024; BSD-3-Clause | Tiếng Việt, chưa có format tools chính thức. | MPT attention; **loại context/tools**, không tốn công port. |
| [ViettelSolutions-8B](https://huggingface.co/VTSNLP/Llama3-ViettelSolutions-8B) / [Vistral-7B](https://huggingface.co/Viet-Mistral/Vistral-7B-Chat) | 8B / 7B theo card | Xem card; không cần audit tiếp | Có hướng tiếng Việt nhưng vượt trần LLM. | **Loại kích thước**, không lượng tử hóa để né trần. |
| FPT, Zalo và adapter Việt nhỏ | Chưa xác lập checkpoint nền độc lập 3–5B mới phù hợp | [FPT](https://marketplace.fptcloud.com/en), [ZaloAI](https://huggingface.co/ZaloAI), [adapter CSKH](https://huggingface.co/Thihny/lab21-qwen3.5-4b-cskh-lora) | Dịch vụ API hoặc adapter phân loại ticket không chứng minh tools/agent tổng quát. | Không đề cử khi thiếu weights/licence/benchmark; đây là giới hạn tìm kiếm, không khẳng định không tồn tại. |

MIT/BSD/Apache cho phép dùng, sửa và phân phối theo điều kiện giữ licence/copyright; Apache còn NOTICE khi có và ghi thay đổi. [MIT](https://opensource.org/license/mit), [BSD-3-Clause](https://opensource.org/license/bsd-3-clause), [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Llama yêu cầu licence, attribution và AUP riêng; [Llama3.2 licence](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct/blob/main/LICENSE). [CC BY-NC](https://creativecommons.org/licenses/by-nc/4.0/) và [Qwen Research License][q25] không mặc nhiên cho phép mục đích thương mại; có giải thưởng không tự chứng minh được phép hoặc bị cấm. Chưa đủ bằng chứng thì không chọn cho nộp.
QLoRA FP16/NF4 cho các model attention 3–4,5B là **khả thi theo cấu trúc và thư viện, chưa được benchmark riêng** trên 2×T4 của nhóm. Dùng bitsandbytes + PEFT, gradient checkpointing, microbatch 1; hai GPU 16GB không tự thành một GPU 32GB. Không giả định bf16/FlashAttention2/FP8 chạy native trên T4; dùng FP16/SDPA và kiểm loss/VRAM ở độ dài thật. [Bitsandbytes](https://huggingface.co/docs/transformers/quantization/bitsandbytes), [PEFT LoRA](https://huggingface.co/docs/peft/developer_guides/lora).

## 3. Controller và thứ tự ưu tiên

Đã render bằng template ghim với schema, assistant call và tool result **tổng hợp**, không chạy model: Qwen3-2507, Granite4 Micro và SEA-LION giữ đủ cả ba và được `native_protocol` nhận JSON. Đây chỉ là kiểm giao diện; chưa xác minh chất lượng call, stop token, tokenizer/load parity hay offline inference. Phi/SmolLM/Hermes cần adapter mặc định tắt và test trước khi chạy; không sửa controller trong phiên này.
Xếp ưu tiên theo bằng chứng tools → tiếng Việt → prefill → công chuyển: **Qwen3-2507** có kết quả LifeMate và đường tích hợp sẵn; **Granite4 Micro** có benchmark tools xác định, template phù hợp và họ kiến trúc độc lập; **SEA-LION** có lý do thử tiếng Việt nhưng thiếu tool benchmark; Phi/SmolLM/Ministral còn chi phí protocol. Đây là thứ tự ra quyết định, không phải bảng điểm tổng hợp từ benchmark không tương thích.
Granite có 3,403B thay 4,022B và attention thường nên đáng đo khả năng giảm rủi ro runtime; chưa thể suy ra prefill nhanh hơn trên prompt P50 khoảng 4.300 token. Attention vẫn có chi phí chiều dài và KV cache; Qwen3.5 hybrid có thể nhanh hơn khi kernel tốt. **Không có số latency A30 của ứng viên mới.**

## 4. Dev-A gold: số đã đo và phần còn chờ

| Run, cùng 152 ID | Gold | Delta/CI95 so BEST hiện tại | Delta/CI95 so E6 | Timeout; P95 | Lỗi JSON/shape được ghi |
|---|---:|---|---|---|---:|
| BEST Qwen3.5, C1+L3+E5+L5 | **32,425856** | 0 (tự so) | +4,595343; [−2,094233; +11,277673] | **1/152; 27,6988 s** | 1 |
| E6 Qwen3-2507, C1+L3+E5 | **27,830514** | −4,595343; [−11,277673; +2,094233] | 0 (tự so) | **10/152; 30,0289 s** | 0 |
| Granite4 Micro / SEA-LION | **Chưa chạy** | Chưa có | Chưa có | Chưa có | Chưa có |

Nguồn: `research/lifemate/m4-l5-gold-v5-summary.json`, `research/lifemate/e6-v4-summary.json`; đã đối chiếu SHA-256 metrics với summary. CI so BEST được tính lại bằng paired bootstrap 1.000 lần, seed 2026 trên đúng 152 ID; lưu trong `outputs/model-research/llm-backup-sources-01/run.json`. So E6 ↔ BEST là **mô tả lịch sử vì cả model và L5 khác**, không cô lập tác động model.
E6 so control gốc L3+E5 giảm **3,981307** điểm, CI95 [−10,660858; +2,447173], timeout 5→10 và đã bị loại theo gate cũ. Cột lỗi chỉ đếm event `json_or_output_shape` từ traces, không phải tổng lỗi tools: E6 còn 19 ungrounded-reference, 6 argument-schema và 1 unavailable-tool; BEST còn 10 ungrounded-reference và 11 unavailable-tool. Không có lỗi JSON không đồng nghĩa agent tốt.
Đã kiểm process thật: supervisor 20543, worker 20544, bắt đầu 03/11/2026 23:06:27, command dùng snapshot submission. Reservation `pub-l5-01` vẫn active lúc kiểm; giờ hoàn tất 02:45 do phiên kia ước lượng, chưa xác nhận. Không đọc prediction public. Hai reservation nghiên cứu được ghi `waiting`; không tự chiếm slot, không có lệnh model tự chạy. **Không có run inference mới và không ghi journal benchmark giả.**
Khi được slot: tối đa Granite rồi SEA-LION; tải đúng revision vào `outputs/model-research/<tên>/`, kiểm hash toàn file, chuyển MLX affine 4-bit từ base nếu cần, đếm native tensor và phần lượng tử riêng. Mỗi run claim atomic khi không còn reservation active/job thật, launch detached, trả slot giữa smoke và full; không sửa reservation phiên khác. Bằng chứng hiện có đủ để thử, chưa đủ để bỏ qua phép đo và tuyên bố thắng.
Smoke 10 → đủ 152 gold, cùng `outputs/dev-ab.json`, `outputs/e5-fewshot-bank-v4-02`, `--block-repeated-calls --fewshot-token-budget 2048 --min-generation-seconds 3 --timeout 30 --max-steps 10 --max-tokens 256 --context-limit 16384`; chỉ đổi model, không `--resume` nếu provenance khác. Ghi score/delta/CI95 so cả BEST và E6, P95/timeout/parse, empty/ask_plus_action/dev-A-rare; mỗi run đúng một journal row `kind=llm-backup-research`. Adapter cần quá một ngày công thì dừng ứng viên và ghi rõ.

## 5. Đề xuất kích hoạt và thời gian chuyển

**Dự phòng chính — Qwen3-4B-Instruct-2507:** chọn vì đã có allowlist, model local và phép đo gold; không nói nó hơn BEST hay đã sẵn sàng nộp. Kích hoạt cân nhắc khi Qwen3.5 bị blocker kiến trúc/kernel/template/fine-tune mà Qwen3 có thể tránh; nếu vấn đề licence bao trùm cả họ Qwen thì chuyển sang đánh giá Granite. Tổng với ASR bảo thủ là **4.962.468.096**. Base revision `cdbee75f17c01a7cc42f958dc650907174af0554`, MLX đang có `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`; không chạy lại E6 chỉ để bổ sung log.
**Dự phòng thứ hai — Granite-4.0-Micro:** chỉ là ứng viên, chưa “đã kiểm chứng”; kích hoạt nghiên cứu khi cần thoát họ Qwen/hybrid và chấp nhận kiểm lại tiếng Việt. Tổng với ASR **4.342.836.480**; revision `56111ae135df9c53a78c99028e7bc24035a9e979`. BFCL-v3 59,98 thấp hơn 61,9 của Qwen3-2507 trong công bố khác nhà phát hành, nên không hứa tăng tools; lợi ích kỳ vọng là triển khai độc lập, cần đo gold/audio để quyết.
SEA-LION revision `d0734aa1b8113fce90997a83c1e4afe2c37c6205`, tổng **5.377.815.808**; chỉ thay Granite trong đề xuất sau khi có số tools/Vi LifeMate tốt hơn. Điểm SEA-HELM tổng hợp chưa đủ cho bước đó.

| Việc phải làm trước khi chuyển | Qwen3-2507 | Granite4 Micro |
|---|---|---|
| Pin/licence/count; kiểm template/load; smoke và 152 gold với cờ BEST | 2–4 giờ công; chạy gold với L5 cần lý do kích hoạt mới | 4–8 giờ công; chuyển 4-bit từ base và kiểm payload |
| 152 audio cùng ID/control; kiểm quality hoặc latency gate và nhóm hiếm | 2–4 giờ công | 2–4 giờ công |
| Render few-shot/trajectory sang output mới từ **train gốc 1.081 mẫu**, tokenizer/template mới; chuẩn bị LoRA | 2–3 giờ công | 2–4 giờ công |
| Train LoRA rồi merge/count, đo lại gold/audio | **Ước tính 9–25 giờ GPU**, cộng 2–4 giờ công | **Ước tính 9–25 giờ GPU**, cộng 3–5 giờ công |
| CUDA FP16/quant parity, latency/VRAM thật; Docker offline linux/amd64, hash và kiểm entrypoint | 4–8 giờ công | 5–10 giờ công |
| Tổng dự trù, chưa tính chờ slot/quota hoặc xử lý lỗi | **12–23 giờ công + 9–25 giờ GPU** | **16–31 giờ công + 9–25 giờ GPU** |

Các khoảng trên là **ước lượng kỹ thuật, không phải số đo**; tương đương khoảng 2–4 ngày làm việc khi tài nguyên sẵn, có thể lâu hơn nếu lỗi. Với hai GPU hoạt động suốt, 9–25 GPU-giờ tương ứng 4,5–12,5 giờ wall-clock lý tưởng, không phải cam kết tốc độ nhân đôi. Chưa train trong phạm vi này. Phải còn thời gian kiểm audio/CUDA/Docker trước freeze thực đã xác minh, không chỉ đủ thời gian train.
Gate audio khi mở phạm vi sau này: delta và CI95 lower đều dương hoặc delta ≥+2 điểm; empty giảm không quá 2, timeout tăng không quá 3; ask_plus_action/dev-A-rare không giảm. Nếu chỉ chữa latency: CI95 lower >−1 và timeout giảm ≥3 hoặc P95 giảm ≥2 giây, giữ guard empty/timeout. Khi BEST hiện có một timeout, tiêu chí giảm ba timeout không khả thi; phải dùng nhánh P95. CUDA phải đo thật, Mac/smoke/loss/parity không chứng minh tốc độ A30.
**Việc người dùng quyết sau khi có kết quả:** có cho thêm ứng viên mới vào `configs/models.json` và mở phạm vi audio/train/tích hợp hay không; có chấp nhận chất lượng giảm trong tình huống BEST không thể triển khai hay không. Hiện chưa đề nghị đổi cấu hình. Nếu không có ứng viên mới chứng minh hơn E6, giữ Qwen3-2507 làm mốc dự phòng hiện có; không nâng Granite thành bản nộp bằng suy luận.

[q35]: https://huggingface.co/Qwen/Qwen3.5-4B
[q3i]: https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554
[q3]: https://huggingface.co/Qwen/Qwen3-4B
[q3t]: https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507/tree/768f209d9ea81521153ed38c47d515654e938aea
[qrelease]: https://github.com/QwenLM/Qwen3
[qvl]: https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/tree/ebb281ec70b05090aa6165b016eac8ec08e71b17
[gm]: https://huggingface.co/ibm-granite/granite-4.0-micro/tree/56111ae135df9c53a78c99028e7bc24035a9e979
[gh]: https://huggingface.co/ibm-granite/granite-4.0-h-micro/tree/d5f01a3ea75f088947be3aae039f4ad52837dfde
[g31]: https://huggingface.co/ibm-granite/granite-3.1-3b-a800m-instruct/tree/a02780686e08a03fe0d2679a293b5c74a90efa89
[grelease]: https://www.ibm.com/new/announcements/ibm-granite-4-0-hyper-efficient-high-performance-hybrid-models
[gmlx]: https://huggingface.co/mlx-community/granite-4.0-micro-8bit
[smol]: https://huggingface.co/HuggingFaceTB/SmolLM3-3B/tree/a07cc9a04f16550a088caea529712d1d335b0ac1
[phi]: https://huggingface.co/microsoft/Phi-4-mini-instruct/tree/cfbefacb99257ffa30c83adab238a50856ac3083
[phirelease]: https://azure.microsoft.com/en-us/blog/empowering-innovation-the-next-generation-of-the-phi-family/
[phipaper]: https://arxiv.org/html/2503.01743v1
[sea]: https://huggingface.co/aisingapore/Qwen-SEA-LION-v4-4B-VL/tree/d0734aa1b8113fce90997a83c1e4afe2c37c6205
[searelease]: https://sea-lion.ai/blog/announcing-qwen-sea-lion-v4-4b-8b-additional-vision-language-models-for-southeast-asia/
[seamlx]: https://huggingface.co/mlx-community/Qwen-SEA-LION-v4-4B-VL-4bit
[minis]: https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-BF16/tree/b6d637bef2393152b3da2b2fde72eecdee30557e
[mrelease]: https://mistral.ai/news/mistral-3
[llama]: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct
[hermes]: https://huggingface.co/NousResearch/Hermes-3-Llama-3.2-3B/tree/7f1a6bec8cdce6551014fd5bbeb4cd8c0f1fbeab
[xlam]: https://huggingface.co/Salesforce/xLAM-2-3b-fc-r/tree/be83286f6a1a82c8bd4bfb751190271f58693f30
[hammer]: https://huggingface.co/MadeAgents/Hammer2.1-3b/tree/702ce4215e1391cb000a9c037b86b997660750f3
[q25]: https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/aa8e72537993ba99e69dfaafa59ed015b17504d1/LICENSE
[mini]: https://huggingface.co/openbmb/MiniCPM3-4B/tree/d6b14ddaefdb11c624dd75c3c779549bc90b08cb
[glm]: https://huggingface.co/zai-org/glm-edge-4b-chat/tree/a1817f2ab339ecdd8497c4d752ea71a65299f29a
[intern]: https://huggingface.co/internlm/Intern-Decision-4B/tree/38c9dafbbef52dd04bae943c0c6ac918419adfd5
[mem]: https://huggingface.co/internlm/Intern-MemDec-4B/tree/5d8f5b50832cc671142ea87505f09e5f515181ad
[gemma]: https://huggingface.co/google/gemma-3-4b-it
[frog]: https://huggingface.co/phamhai/Llama-3.2-3B-Instruct-Frog/tree/97b2413464d077a92b380c6cc35367229df92359
[frogbench]: https://huggingface.co/datasets/phamhai/Vietnamese-Function-Calling-Test/blob/main/README.md
[phivi]: https://huggingface.co/dinhnhat241103/Phi-4-mini-instruct-Vi/tree/a2c4a0a1fdcf0b8c5e811d57313ecc5b1346ce3a
[vy]: https://huggingface.co/arcee-ai/Arcee-VyLinh/tree/5f9751c095cdfa14c2e77489f8aef8a037da1b1c
[pho]: https://huggingface.co/vinai/PhoGPT-4B-Chat/tree/3b11fad96d853b78f2fecc76f13aedb381b02d5a
