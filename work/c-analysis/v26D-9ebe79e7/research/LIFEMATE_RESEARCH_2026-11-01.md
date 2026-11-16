# LifeMate — nghiên cứu và kiểm tra bộ dữ liệu thực tế

Cập nhật 01/11/2026, giờ Việt Nam. Nhóm đã chuyển từ DataMate sang LifeMate. Tài nguyên: 3 thành viên nền tảng CS, Mac M3 Pro 36 GB và Kaggle Free.

**Hướng đề xuất:** ASR tiếng Việt → LLM nhỏ hiểu context/history và schema hiện tại → gọi tool theo vòng phản hồi → xuất toàn bộ call log và hash từ runtime. Bắt đầu với Qwen3-4B-Instruct-2507 + Qwen3-ASR-0.6B; đối chứng Qwen3.5-4B với cùng ASR nếu đủ tốc độ. Đây là shortlist để đo, chưa phải kết quả benchmark.

## 1. Luật LifeMate khác hẳn DataMate

Đã đọc trực tiếp Description, Evaluation, Rule, Submission Guidance của [portal LifeMate](https://challenge.zalo.ai/portal/lifemate). Không kế thừa trần 15B/RTX 5090/6 giờ/PA của DataMate.

| Hạng mục | LifeMate |
|---|---|
| Tổng mô hình | **Nhỏ hơn 6B**, gồm ASR, LLM và thành phần khác |
| LLM | **Nhỏ hơn 5B** |
| Context LLM | Tối đa **16.384 token** |
| Thời gian | **30 giây/mẫu**; timeout hoặc lỗi thực thi nhận 0 |
| Máy chấm | **1 GPU NVIDIA A30, CPU Intel Xeon Gold 6442Y 16 core, RAM 64 GB** |
| Mạng | Offline; không API/dịch vụ bên ngoài ở inference |
| Dữ liệu/model công khai | Phát hành trước **26/10/2026**, licence cho phép |
| Synthetic training | Có thể dùng dịch vụ/model khác khi phát triển; không dùng chúng tại inference |
| Test | Cấm gán nhãn public/private bằng người hoặc dịch vụ/model ngoài để train/tune |
| App data | Agent không đọc/copy/parse file trong `<split>_environment/`; truy cập qua runtime BTC |
| Phiên thực thi | Chính xác một ToolEnv/mẫu; nộp mọi call đã gọi, kể cả call bị từ chối |
| Tái lập | Cố định seed, deterministic decoding; nếu rerun khác thì BTC chạy Docker 5 lần và lấy trung bình |

Thời hạn vẫn là: nộp Docker trước **16/11/2026 23:59**; nhận private **20/11 09:00**; nộp kết quả **23/11 23:59**, UTC+7. Public tối đa 5 lượt/ngày; solution tối đa 2 bản, BTC đánh giá bản cuối. Portal ghi mount `/data` và lấy `result/submission.jsonl`; đường dẫn tuyệt đối, entrypoint và cách đo 30 giây cần đối chiếu Docker guideline riêng, chưa có trong thư mục đã kiểm tra.

## 2. Bộ dữ liệu đã kiểm tra

Nguồn local: thư mục `train+public_test/` của thành viên, khai báo bằng `LIFEMATE_DATA_ROOT`.

`VERSION`: v3.2.0, build 24/10/2026 23:35:25 +0700. Đếm thực tế khớp VERSION, không phát hiện ID trùng trong mỗi split.

| Chỉ số | Train | Public test |
|---|---:|---:|
| Số mẫu | **1.545** | **634** |
| Có transcript/label | Có | Không |
| App trong catalog, gồm sys | 46 | 36 |
| Tool trong catalog | 147 | 122 |
| Mẫu có history | 1.018 (65,89%) | 419 (66,09%) |
| History dài nhất | 24 lượt | 24 lượt |
| Số tool được cài/mẫu, median, chưa cộng sys implicit | 31 | 30 |
| Số tool được cài/mẫu, tối đa | 62 | 59 |
| Audio được tham chiếu, cả history | 5.036 | 1.933 |
| Median audio lượt cuối | 6,94 giây | 7,21 giây |
| Tổng audio mọi lượt user/mẫu, P95 | 40,79 giây | 38,31 giây |
| Tổng audio mọi lượt user/mẫu, lớn nhất | 69,41 giây | 82,83 giây |

Tất cả audio được tham chiếu đều tồn tại và đọc được header: WAV **16 kHz, mono, PCM 16-bit**. Đây là kiểm tra file/header; chưa nghe/chấm chất lượng nhận dạng hay kiểm tra nội dung waveform.

Thống kê nhãn **train**:

| Đặc tính | Số mẫu |
|---|---:|
| Gold tool_calls rỗng | 111 (7,18%) |
| Có `sys.ask_missing_info` | 217 (14,05%) |
| Ask missing info kèm call khác | 157 |
| Có write call | 1.172 |
| Gọi nhiều app, không tính sys | 715 (46,28%) |

Train có **3.541 gold tool call**: 1.599 read, 1.725 write, 217 meta. Median 2 call/mẫu, P95 là 5, tối đa 6. Có 695 chuỗi tên tool khác nhau. Không suy ra rằng private luôn tối đa 6 call; timeout mới là ràng buộc thực.

Profile chỉ phân tích cấu trúc/schema và header audio của public; không nhận dạng, gán nhãn hoặc tạo lời giải cho public test.

## 3. Phát hiện về khả năng tổng quát hóa

Catalog public có **11 app và 34 tool không nằm trong catalog train**: các app mới gồm ecommerce, event_tickets, grocery, habit_tracker, pantry, parking, public_transit, recipes, stocks, train_bus_tickets và translator. Những tool chung không có thay đổi trong phần parameters JSON ở hai catalog đã kiểm tra.

Điều này cho thấy hệ thống phải sử dụng schema ở runtime. Một classifier chỉ dự đoán từ danh sách tool train cố định sẽ không đủ. Không hard-code tất cả API theo train, không chỉ đóng gói `train/zaic_tools` rồi giả định private dùng cùng app.

Tạo validation riêng từ train bằng cách giữ lại app hoặc tổ hợp tool bên cạnh split theo câu hỏi. Dùng schema của nhóm giữ lại khi đánh giá, nhưng không đưa trajectory của nhóm đó vào fine-tune/few-shot. Các mẫu đa app cần tránh lọt đồng thời vào train/holdout qua một app được giữ lại. Chưa có speaker ID chuẩn được xác minh, nên chưa thể tuyên bố đã chia theo speaker.

Không dùng 34 tool public để tự tạo bộ nhãn test rồi tune; schema public là tài nguyên được cung cấp cho inference, không phải giấy phép biến test thành train.

## 4. Kiểm tra tính nhất quán của gold labels

Đã chạy **một ToolEnv cho mỗi mẫu train**, replay gold calls qua runtime nguyên gốc, đối chiếu kết quả với `label.tool_results`, state thay đổi với `label.final_state`, và hash state chuẩn hóa. `get_state()` chỉ dùng cho audit train/debug theo README, không phải đầu vào của agent thi.

Kết quả trên toàn bộ 1.545 mẫu / 3.541 call:

- 0 call bị từ chối schema.
- 0 mẫu khác tool_results.
- 0 mẫu khác raw changed state hoặc canonical final state.
- 0 mẫu khác call log.
- 1 gold call trả `done:false`; do đó không được đồng nhất `ok:true` với hành động đã hoàn tất.

Đây là kiểm tra bộ kit và nhãn, **không phải model accuracy**, không phải kết quả thi 100 điểm. Không sửa file dữ liệu/runtime gốc, không chạy môi trường public.

Trong thư mục đã kiểm tra không tìm thấy full scoring script, model baseline hoặc Docker guideline. `zaic_tools --validate` là kiểm schema, không phải chấm toàn bộ metric.

## 5. Metric: đúng state trước, rồi mới xét tool F1

Theo [Evaluation chính thức](https://challenge.zalo.ai/portal/lifemate), nếu gold không rỗng:

\[
S_i = \begin{cases}
0 & \text{nếu hash khác gold hoặc không có call match}\\
2PR/(P+R) & \text{còn lại}
\end{cases}
\]

Trong đó `P=M/(M+U)`, `R=M/|G|`, M là số call match, U là số submitted call không match, gồm call lỗi schema. Điểm toàn tập là `100 × mean(S_i)`. Gold rỗng thì chỉ submitted list rỗng được 1.

Call matching không xét thứ tự; một call chỉ match một gold call. Nhưng replay thực thi có thứ tự, nên gọi write trước khi lấy ID hoặc đổi thứ tự phụ thuộc vẫn có thể làm sai state. Tên tool và non-fuzzy arguments phải khớp; fuzzy arguments cần token-F1 **lớn hơn 0,6**, chuẩn hóa lowercase + Unicode NFC theo portal.

Các suy luận thực dụng:

1. Một write thừa có thể đổi state và làm cả mẫu về 0.
2. Một read thừa thường không đổi state nhưng vẫn có thể giảm precision/F1.
3. Nếu cần read để lấy ID, phải gọi; không bỏ bước cần thiết chỉ vì tối ưu số call.
4. Có thể đúng hash nhưng thiếu nội dung text, vì fuzzy fields được loại khỏi hash; vẫn mất điểm call matching. Không dùng hash làm thước đo duy nhất.
5. Không có `abstain` kiểu DataMate. `[]` đúng với ngoài phạm vi; `sys.ask_missing_info` đúng với thiếu thông tin phù hợp, không phải nút thoát chung khi model bối rối.
6. `env.validate` không execute hay ghi call; dùng để chặn lỗi schema trước `env.call`.

Ví dụ tự tính: gold có 3 call, agent match đủ 3 nhưng gọi thêm 1 read, state đúng thì F1=6/7≈0,857. Nếu thêm một write sai khiến hash khác, điểm mẫu là 0. Đây là minh họa metric, không phải kết quả benchmark.

Không xây scorer rồi gọi là “official” khi chưa có code: cần đối chiếu cách tokenize fuzzy, so args tùy chọn và ghép call một-một. Có thể viết proxy cho phát triển, nhưng phải ghi rõ giới hạn.

## 6. History là phần chính của bài toán

README xác nhận state khởi tạo đã áp dụng các thao tác trong history. Agent chỉ xử lý yêu cầu cuối, **không replay các write trong history**.

Khoảng hai phần ba mẫu có history và public có mẫu chứa tổng 82,83 giây audio user. Vì vậy chỉ đo ASR trên clip cuối khoảng 7 giây sẽ đánh giá thiếu chi phí. Cần tính audio lượt trước, text/calls/results của assistant và thời gian dựng context.

Ví dụ dạng lỗi cần kiểm tra: “đổi cái đó sang 8 giờ”, “gửi cho người vừa rồi”, “thôi hủy đi”. Đây là ví dụ thiết kế test, không phải trích lời giải public. Cần giữ thực thể, ID đã biết, thời gian và ý định đang chờ từ history. Không tự động bỏ audio history chỉ vì assistant đã nói một câu xác nhận.

Context đầu vào + đầu ra phải nằm trong 16K. Dùng schema tool đã cài trong từng mẫu, giữ `required`, enum, `x-one-of`, `x-ref`, `x-match` và mô tả cần thiết. Đo token bằng tokenizer thật; không suy ra số token từ số ký tự hay số tool. Nếu cần thu gọn history/schema, kiểm tra recall của thông tin bị bỏ trên validation.

## 7. Ngân sách model: tên model có thể gây hiểu nhầm

Đã lấy metadata trực tiếp từ repository chính chủ; số dưới đây là tổng tensor parameters do Safetensors Hub báo cáo, dùng làm ngân sách bảo thủ trước khi kiểm đếm artifact cuối.

| Model | Tổng báo cáo |
|---|---:|
| [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | 4.022.468.096 |
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) | 4.659.865.088 |
| [Qwen3-ASR-0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B) | **938.008.576** |
| [Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B) | **2.349.217.408** |

Các repository trên có Apache-2.0 và weights trước cutoff 26/10/2026. Revision đã lưu trong `lifemate/model-inventory.json`. Khi thêm LoRA, embedding, drafter hoặc model sửa transcript phải tính lại; không lấy tên model làm phép cộng tham số.

| Tổ hợp | Tổng | Đánh giá ngân sách |
|---|---:|---|
| Qwen3-4B-Instruct-2507 + Qwen3-ASR-0.6B | **4,960B** | Ứng viên baseline |
| Qwen3.5-4B + Qwen3-ASR-0.6B | **5,598B** | Ứng viên đối chứng, ít dư địa hơn |
| Qwen3-4B-Instruct-2507 + Qwen3-ASR-1.7B | **6,372B** | Vượt trần theo metadata |
| Qwen3.5-4B + Qwen3-ASR-1.7B | **7,009B** | Vượt trần theo metadata |

Qwen3-4B-Instruct-2507 là non-thinking model theo model card, đáng thử cho hạn 30 giây. Dù model hỗ trợ context dài, cấu hình thi phải cap 16.384. Qwen3.5-4B có nhánh vision trong tổng checkpoint; ngân sách trên đã tính toàn bộ để không dựa vào giả định cắt bớt encoder.

Qwen3-ASR có tiếng Việt theo tài liệu chính chủ. Không cần forced aligner nếu mục tiêu chỉ là transcript; thêm aligner tiêu thêm tài nguyên và tham số. [Technical report](https://arxiv.org/abs/2601.21337)

[PhoWhisper-small](https://huggingface.co/vinai/PhoWhisper-small) có thể là đối chứng ASR tiếng Việt; Hub không trả cùng metadata Safetensors cho bản đã kiểm tra nên chưa ghi tổng chính xác ở đây. Không tải weights hay chạy ASR/LLM trong lượt nghiên cứu này. Chưa có bằng chứng chất lượng/latency LifeMate để chọn model cuối.

## 8. Pipeline đề xuất

```mermaid
flowchart TD
    A[Audio lượt cuối và history] --> B[ASR local]
    B --> C[Context và lịch sử hội thoại]
    D[Catalog và installed tools] --> C
    C --> E[LLM chọn bước tiếp theo]
    E --> F[Kiểm schema bằng env.validate]
    F --> G[env.call trên một phiên]
    G --> H[Đọc tool result và cập nhật tiến độ]
    H --> E
    E --> I[Kết thúc hoặc ask_missing_info đúng điều kiện]
    I --> J[get_tool_calls và get_state_hash]
```

Một controller nhỏ quản lý time budget, context và schema đủ dùng; chưa cần framework nhiều agent. LLM chỉ nhìn context/history/schema và tool results hợp lệ. Không đưa label, transcript gold của test hoặc state nội bộ vào inference.

Tool-call parser phải phân biệt lời trả lời thông thường với JSON gọi tool. Chuẩn hóa ngày/giờ dựa `context.current_time` và `timezone`, số tiền/đơn vị theo yêu cầu. Chỉ lấy ID từ context/history hợp lệ hoặc tool results, không tự bịa.

`ok:false` là lỗi schema; `ok:true, done:false` có thể là ID không tồn tại, thiếu số dư, tác vụ không thực hiện được. Controller phải kiểm tra nội dung kết quả. Với yêu cầu thiếu thông tin, đọc context/history và dùng tool tra cứu khi thích hợp trước khi gọi `sys.ask_missing_info`.

Có thể cân nhắc nhiều kế hoạch trong nội bộ trước khi gọi tool, nhưng không chạy thử chúng trên các phiên reset rồi chọn kết quả đẹp. Mỗi call thực đã xảy ra phải giữ trong log. Các lần `env.validate` chỉ kiểm schema, không được dùng như oracle đoán dữ liệu ẩn.

Train/public có các bản `zaic_tools` khác nhau. Runner cần dùng package của split được cấp khi chạy; tránh import train module rồi vô tình giữ trong `sys.modules` khi chuyển sang split khác. Thiết kế một process/split là phương án đơn giản để bắt đầu.

## 9. Đánh giá để tìm đúng bottleneck

Trên train holdout, chạy hai đường:

1. Transcript gold → agent: đo khả năng hiểu ngữ nghĩa và dùng tool, không lẫn lỗi ASR.
2. Audio → ASR → cùng agent: đo end-to-end và khoảng giảm do nhận dạng.

Không dùng `audio_text` làm đầu vào cho public/private; chúng không được cung cấp ở đó. Các mẫu dùng để chọn prompt/fine-tune cần tách khỏi holdout.

Theo dõi: state-match rate, tool-call precision/recall/F1, proxy final score, out-of-scope accuracy, missing-info behavior, schema rejection, thừa write/read, task completion, latency P50/P95/max và tỷ lệ quá 30 giây. Với ASR, ngoài WER/CER còn đo lỗi slot quan trọng: tên người, số tiền, ngày/giờ, phủ định, địa chỉ, mã thiết bị. Transcript nhìn giống vẫn có thể làm sai toàn bộ action vì một con số.

Không đặt mục tiêu “ASR tốt nhất” tách khỏi agent: ASR tăng 1% WER nhưng giảm nhầm số tiền/ngày có thể hữu ích hơn cho điểm cuối. Cũng không lấy tốc độ quảng cáo trong paper ở batch lớn để suy ra latency một mẫu trên A30.

### Các nhánh validation nên có

- Có/không history; history dài và tham chiếu lượt cũ.
- Đơn tool, nhiều bước, nhiều app.
- Ngoài phạm vi, thiếu thông tin, thiếu sau khi đã thực hiện một phần.
- Tool/app chưa thấy trong tập fine-tune.
- Tên/số/đơn vị dễ nhầm; ASR predicted thay cho transcript sạch.

Train có 157 mẫu ask_missing_info kèm call khác: không thể thiết kế toàn bộ tác vụ như lựa chọn một lần giữa “execute” và “ask” rồi dừng mà không xem tiến độ thực thi.

## 10. Nghiên cứu liên quan nên ưu tiên

- [τ-bench, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/1b126cc38b8638e07bef37e7b2bb72bf-Abstract-Conference.html): đánh giá agent qua trạng thái database cuối và tính ổn định. Học cách tổ chức kiểm tra state/trajectory, không mang nguyên user simulator hay chính sách benchmark sang LifeMate.
- [BFCL](https://gorilla.cs.berkeley.edu/leaderboard): tool selection, arguments, multi-turn và irrelevance. Hữu ích cho tiêu chí chọn model và thiết kế holdout; điểm BFCL không phải điểm dự báo LifeMate.
- [Qwen3-ASR report](https://arxiv.org/abs/2601.21337): ứng viên ASR đa ngôn ngữ với triển khai offline. Kết quả hãng cần được kiểm chứng trên audio train của cuộc thi.

So với hướng DataMate trước đó, ưu tiên đọc nghiên cứu tool use/history/speech; các paper Text-to-SQL không còn là nền tảng chính.

## 11. Phân công và kế hoạch mới

| Người | Công việc | Bàn giao |
|---|---|---|
| A | ASR và audio history | Benchmark transcript trên holdout; cache train; lỗi slot; latency |
| B | Agent và schema động | Controller/tool loop, xử lý history, missing info và ngoài phạm vi |
| C | Đánh giá và runtime | Proxy scorer có ghi giới hạn, splits, trace/error dashboard, Docker offline |

Mac dùng đọc dữ liệu, tool simulator, evaluator, code và thử model phù hợp backend Apple. Kaggle dùng thí nghiệm CUDA/ASR/fine-tune nhỏ. Số giờ Kaggle không khắc phục được trần 30 giây trên A30; model cuối phải đo trên môi trường tương đương. Việc dùng dữ liệu trên cloud riêng tư vẫn cần tuân thủ điều khoản bộ thi, không public notebook/dataset.

Thứ tự công việc đề xuất:

1. Chốt validation; hỏi/lấy evaluator và Docker guideline nếu chưa có.
2. Chạy agent bằng transcript gold trên holdout để tìm lỗi tool use.
3. Benchmark 1–2 ASR trên chính các mẫu đó, gồm history; ghép end-to-end.
4. Sửa schema, history, numeric/time slots, read/write dependencies trước fine-tune.
5. Thử SFT/LoRA trên trajectory train nếu có dạng lỗi lặp lại; giữ holdout app sạch.
6. Đo thời gian mỗi mẫu, cap context, khóa package/model revisions và chạy Docker offline trước hạn 16/11.

Mục tiêu nội bộ nên chừa dư thời gian dưới 30 giây, ví dụ 25 giây trên máy đích; đây là budget đề xuất chưa benchmark. Đừng dành thời gian cuối cho tìm model lớn: trần LLM <5B đã giới hạn rõ hướng lựa chọn.

## 12. Phần còn thiếu và những điều cần xác nhận

- Cách tính 30 giây: model cold start hay đã load, bao gồm toàn bộ history ASR, batching/concurrency và preprocessing/cache thế nào? Cho đến khi có hướng dẫn, thiết kế tính toàn bộ xử lý mẫu vào budget.
- Docker base image, entrypoint, mount/output tuyệt đối và giới hạn image.
- Code scorer F1 chính thức, cách tokenize fuzzy và xử lý optional args/call matching.
- Cách BTC kiểm đếm tham số của ASR encoder, tied weights, adapter và model phụ. Ngân sách hiện dùng số tổng Hub báo cáo.
- Gói mới/private có thay đổi runtime hay schema extensions không? Cần kiểm tra VERSION/changelog khi nhận.

Không có lý do trì hoãn baseline transcript-gold trên train trong lúc chờ các chi tiết này; nhưng chưa nên công bố một proxy score là điểm chính thức.

## Tài nguyên đã tạo

- `research/lifemate/profile_dataset.py`: audit cấu trúc và audio headers, không đọc trực tiếp môi trường.
- `outputs/dataset-profile.json` (tạo local theo `docs/setup.md`): số liệu tổng hợp và checksum JSONL/catalog.
- `research/lifemate/audit_train_replay.py`: replay gold train qua API BTC để kiểm nhãn, không phải agent.
- `outputs/train-replay-audit.json` (tạo local theo `docs/setup.md`): kết quả audit toàn bộ train.
- `research/lifemate/model-inventory.json`: metadata/checkpoint/licence các ứng viên đã tra.

Tài liệu gốc cần đọc: `README.md`, `VERSION`, `train/zaic_tools/README.md`, `executor.py`, `validate.py`, `utils.py` trong bộ kit. Báo cáo chỉ ghi thống kê/phân tích; không sao chép audio, state hoặc các dòng dữ liệu thi vào repository.
