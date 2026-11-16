# Pipeline LifeMate v12 — thiết kế hợp nhất Q + W

05/11/2026. **Bản thiết kế nghiên cứu, chưa duyệt chạy.** Q đã tích hợp phần nghiên cứu nội bộ và đóng góp W vào repo chính. Sáu phần trang; nguồn Sxx và trích dẫn nằm trong **w-literature-v12.md**. Bằng chứng Q12-001–015 và các W12 tương ứng được ghi trong Q-FINDINGS.jsonl (W được dẫn bằng tiền tố Q12-W12); nguồn gốc W tại worktree train. Không chạy lại model.

<!-- Trang 1/6 -->
## 1. Điểm xuất phát và chẩn đoán đã chỉnh

Giữ **ASR2 → history/schema/MMR few-shot → Qwen3.5-4B main native → ToolEnv**. BEST có Kaggle audio **30,5576**, public **29,68**; main/E5 trước MMR audio27,4050. MMR gold trên Mac **40,7174**: mức31–32 trong prompt là số cũ, không phải trần hiện tại. Không diễn giải chênh Mac gold/Kaggle audio thành riêng tổn thất ASR. [W12-027,029,033]

| Nhóm D3 của BEST Kaggle audio152 | Số mẫu | Điểm mất trên thang100 |
|---|---:|---:|
| Sai tool | 38 | 24,6711 |
| Sai argument | 36 | 20,8553 |
| Chưa hoàn tất/ý định | 13 | 8,5526 |
| Thừa call | 13 | 6,6353 |
| Empty sai | 8 | 5,2632 |
| Thiếu read | 6 | 3,2456 |
| Cần clarification | 1 | 0,2193 |
| Đúng | 37 | 0 |

Có2 timeout **chồng lên** các nhóm, không cộng thêm; taxonomy là quy tắc chẩn đoán, không phải phân rã nhân quả. Main→MMR audio có14 thắng/8 thua/130 hoà; Δ+3,1527, CI95 bootstrap đã lưu[−1,2053;7,7476]. MMR đáng giữ theo bằng chứng vận hành hiện có, nhưng CI chưa chứng minh gain tổng quát. [W12-033]

**Vì sao các hướng trước chưa ăn:**

- **Filter:** R1 recall309/318,39/41 mẫu oracle cứu vẫn đủ tool; trung bình23,49 tool và21,45 distractor. Oracle còn thêm gợi ý/guard/empty đúng. Kết luận(c): chưa cô lập nguyên nhân. TinyAgent, Gorilla, ToolRet cho thấy retrieval và train phải phù hợp, không bảo đảm lọc là tăng điểm. [S08–S11]
- **SFT:** main đã assistant-only, gần nguyên tắc APIGen. R5 chỉ8 update/1.148 target token, không có novel R3 call; không đại diện cho một lần SFT đủ lực. Fast cap6144 loại57,4% cặp và mất8 tool của dev; lệch dữ liệu có thật. ToolACE nhiều epoch/all-module không phải cùng recipe. [W12-002,003,027]
- **ASR phụ:** TRAIN16 có1 thua/15 hòa, delta−1,25, CI95[−3,75;0]; không có đối chứng đủ để quy hết cho một nguyên nhân. Speech papers không chứng minh correction/ensemble thắng ASR2 trên LifeMate. Kiểm agent/grounding trước vì lỗi tool và argument còn lớn; không suy ASR đã hết tiềm năng. [S16–S19]

<div style="page-break-after: always;"></div>

<!-- Trang 2/6 -->
## 2. Một đường chạy và thứ tự nâng cấp

~~~mermaid
flowchart LR
 A[Audio] --> B[ASR2 cố định]
 B --> C[History + catalog chuẩn + MMR train-only]
 C --> D[Qwen3.5 native action]
 D --> E[Validate và thực thi trên một ToolEnv]
 E --> F[Observation thật và nguồn ID/giá trị]
 F --> D
 D --> G[Ask hoặc finish theo thông tin hiện có]
 E --> H[Actual calls + state hash + telemetry]
~~~

**Ổn định trước:** chung serializer, template/parser, tool schema, scorer, timeout và manifest cho Mac/Kaggle/Docker. Backend và precision khác nhau được ghi rõ; “một đường chạy” không có nghĩa output bitwise giống nhau. Mỗi thay đổi phải có control cùng backend, artifact, prompt, bank và deadline. Không sửa BEST hoặc dựng Docker trong v12.

| Khối, thứ tự | Lỗi nhắm; căn cứ | Rủi ro và chi phí bổ sung dự kiến |
|---|---|---|
| 0. Manifest, partition, scorer, trace | Tránh kết luận nhầm; Dror/Card/Dwork và Q audit. | CPU/JSON nhỏ; 0 GPU ở v12. Log mới ≤50MB/file; không chứa data nặng. |
| 1. Grounding observation | ID/số/record sai; APIGen, BFCL stateful, lỗi argument hiện tại. | Lưu đúng giá trị, nguồn tool/turn, record tương ứng; bản ghi cũ phải đánh dấu khi có write. Thêm context có thể tăng prefill/KV; chưa biết RAM/latency. Không model mới. |
| 2. Ask/finish trong vòng agent | Empty, thiếu read, dừng sớm/thừa call; BFCL missing parameter/function, τ-bench. | Không thêm planner LLM riêng. Check schema không thay kiểm ý định; guard quá cứng có thể làm mất call hợp lệ. |
| 3. SFT đại diện | Học chọn record, dependent calls và terminal; APIGen/ToolACE. | LoRA trên model có sẵn; adapter/log, ngân sách tương lai≤2GB. Training VRAM cần preflight sau duyệt; không giả định từ paper. |
| 4. Chọn cả tập demo theo coverage | Trùng ví dụ, thiếu kiểu thao tác; Set-BSR. | Giữ token budget và bank đã khoá; CPU ranking, không retriever model mới. Gain chưa đo. |

Grounding chỉ sử dụng **user input và tool observation đã nhận**. Không đọc state ẩn, không điền ID theo demo hoặc gold. State tracker là bộ nhớ observation, không phải bản sao ToolEnv. Việc tính/chuẩn hoá giá trị phải có quy tắc từ schema và input rõ ràng; không cấm mọi argument chưa xuất hiện nguyên văn vì còn giá trị do người dùng tạo.

Ask không có nghĩa tự dựng phản hồi người dùng; finish không được gọi giả một tool ghi để khớp state. Chưa chọn một lời nhắc/guard cụ thể là “hiệu quả”: các khối1–2 là giả thuyết cần đối chứng. [W12-029,034]

<div style="page-break-after: always;"></div>

<!-- Trang 3/6 -->
## 3. Recipe SFT đề nghị sau khi được duyệt

**Dữ liệu:** bắt đầu từ original train đúng partition. R3 có549 quỹ đạo/501 source/130 tool,65 empty; R4 có3.092/773/145,120 empty. Không dùng raw row count làm trọng số: cân theo source trước, giới hạn biến thể trùng, giữ no-call/ask và chuỗi read→write. R31 chưa chứng minh đa dạng ID/số; không coi paraphrase là grounding training. Block13 source MMR chưa full-train-ready; không train full từ block này. [W12-027]

Chỉ nhận quỹ đạo có provenance/source split, schema hợp lệ và bằng chứng replay đã có. Loại heldout/dev, nhãn hay final_state khỏi prompt. Chưa tạo synthetic mới. Audit P research60 đã tìm1.243 pair/333 nguồn khớp ID/số trong nhiều record ở hỗn hợp E5; pilot32 chỉ gặp3 pair. Đó là proxy tiếp xúc, chưa chứng minh chọn đúng ngữ nghĩa hay sampler bất thường. Trước train phải audit lại render MMR, no-call, tool/source coverage và độ dài; không tự ấn định tỷ lệ R3:R4 “tối ưu”. [Q12-015]

**Render/loss:** tách từng assistant action hoặc terminal response, tiền tố gồm user/history/schema/demo và observation thật. Dùng chính template native hiện có cho cả train và inference; loss chỉ trên response đích và terminator hợp lệ, mask observation/prompt. Kiểm marker/terminator trên text/token đã có; không tự chuyển XML sang JSON. Nếu quá max length, không silent-drop/cắt mất observation hay target: dừng chuẩn bị và báo tỷ lệ/tool/source ảnh hưởng. Context inference toàn bộ không vượt16.384. [S01,S04; W12-027,034]

**Pilot một cấu hình:** tiếp tục từ checkpoint main đã chọn; LoRA **r16/α32, LR1e−4, 124 module ở16 layer cuối**, giữ optimizer/batch hiệu dụng theo manifest main. Giới hạn100–200 update và tối đa một lượt dữ liệu đã duyệt; checkpoint100/200 xác định trước. Đây là giữ control gần baseline, **không phải recipe tối ưu được paper chứng minh**. Không đồng thời thử LR, rank và all-layer. Recipe full/3epoch của APIGen/ToolACE chỉ là tham chiếu, chưa được phép train full.

Log main cũ:19.184,94 giây/307 update ≈62,49 giây/update. Ngoại suy100–200 update≈1,74–3,47 giờ **chỉ nếu** sequence/batch/hardware giống. Ngân sách dự phòng **3–6 giờ wall T4×2 = 6–12 GPU-device-hours**, chưa gồm đánh giá. Không suy A30 từ T4. [W12-028]

**Cổng chạy:** người dùng duyệt thí nghiệm; dữ liệu đủ provenance/coverage, không leakage, native mask đúng; đĩa/quota hợp lệ và preflight riêng sau duyệt. **Cổng dừng:** mất target/truncation, nonfinite/OOM, sai mask; hoặc2 checkpoint cố định không cải thiện metric đã chọn thì không mở rộng. Loss giảm không đủ promote; cần task score, nhóm lỗi và deadline. Không merge adapter hoặc tạo bản weights đầy đủ nếu chưa qua gate. [W12-034]

<div style="page-break-after: always;"></div>

<!-- Trang 4/6 -->
## 4. Tối đa sáu thí nghiệm để người dùng duyệt

Không thí nghiệm nào dưới đây đã được chạy trong v12. **Chỉ đề nghị duyệt bước1 trước**, bước sau có điều kiện; không phải yêu cầu chạy cả sáu. Budget dùng trần30 giây/mẫu, cộng tải/I/O riêng; GPU-device-hours tính cả số GPU cấp, không đồng nhất quota của dịch vụ.

| Ưu tiên | Câu hỏi và vì sao tài liệu không đủ | Thiết kế tối thiểu; ngân sách trần lập kế hoạch | Tiêu chí giữ hoặc dừng |
|---|---|---|---|
| 1. Độ lặp control | Cùng BEST còn khác score/calls do runtime không? Paper không biết backend hiện tại. | 2 run audio152 cùng môi trường;3 giờ wall dự phòng, ≤6 device-GPUh T4×2; output gọn≤100MB tổng, mỗi file≤50MB. | Manifest/prompt/bank/scorer đúng; nếu khác biệt đủ đổi quyết định thì sửa phép đo, chưa thử cải tiến. |
| 2. Grounding + ask/finish | Bổ sung observation provenance có sửa được lỗi hay gây quá hạn? Không có gain LifeMate công bố. | Một candidate so một control trên gold302:5,03 giờ wall ở trần; budget6 giờ/12 device-GPUh. Giữ một candidate đã định, không grid prompt; log≤100MB. | Δ≥2 điểm là ngưỡng giá trị, CI/nhóm lỗi báo đầy đủ; không tuyên bố thành công nếu CI còn qua0. Cần bước6 audio trước promote. |
| 3. SFT đại diện | R5 quá ít update và không phủ grounding; paper không chọn hộ mix dữ liệu này. | Pilot§3:3–6 giờ wall train; đánh giá2 checkpoint trên150 gold-heldout rồi1 checkpoint chọn trên152 gold-devA:3,77 giờ ở trần, budget5 giờ. Tổng8–11 giờ/16–22 device-GPUh; artifacts≤2GB. | Không chọn bằng train loss; task score/coverage không giảm, sau chọn cần so lại cùng control và bước6. Không full train. |
| 4. Tập demo có coverage | Set-BSR chưa thắng MMR trên LifeMate. | Chỉ nếu2–3 chưa đủ; một selector so MMR trên gold302, tái dùng control **chỉ khi manifest/input khớp**. Candidate≤3 giờ/6 device-GPUh; nếu phải rerun control thì gấp đôi. Không weights;≤100MB. | Gain đáp ứng gate chung, không tăng token budget hay leakage; nếu chỉ thay thứ hạng nhẹ, giữ MMR. |
| 5. Gợi ý tool tích cực | R1 và oracle bị lẫn filter/hint/guard, chưa biết cơ chế. | Một positive hint từ selector hiện có, giữ catalog đầy đủ và cùng controller; gold302,≤3 giờ/6 device-GPUh khi reuse control hợp lệ;≤100MB. Không dùng oracle gold lúc inference. | Nếu chỉ phân tích khám phá, không promote; cần thắng metric và không tăng timeout. Nếu còn confound, ghi chưa kết luận. |
| 6. Xác nhận candidate cuối | T4/Mac không chứng minh A30/30giây hay khái quát audio. | Tối đa1 candidate đã chọn, paired audio152 trên runtime chấm/A30 khi được cấp hợp lệ:≤2,53 giờ ở trần, budget3 giờ A30=3 device-GPUh + setup. Không tự thuê máy/chi tiền. | Offline/actual calls/params/context hợp lệ; từng mẫu≤30giây, báo cả timeout0score. Chỉ promote theo cổng§5; không dùng public tuning. |

Budget bước3 giả định tái dùng control MMR gold302 có manifest/input khớp, chẳng hạn từ bước2. Nếu thiếu, cộng một control:2,52 giờ ở trần, dự phòng3 giờ wall/6 device-GPUh; tổng bước3 thành11–14 giờ/22–28 device-GPUh. Không dùng control E5 thay MMR. [Q12-014]

Các budget là **trần tính toán/dự phòng**, không phải số đo latency. Không cộng tất cả như cam kết tiêu quota; dừng nhánh ngay khi không qua gate. Bước2 đo hiệu quả của cả gói grounding/ask/finish, không dùng nó để gán gain nhân quả cho từng thành phần. [W12-028,029,034]

<div style="page-break-after: always;"></div>

<!-- Trang 5/6 -->
## 5. Hợp đồng đánh giá và tiêu chí phát hành

**Trước bất kỳ run nào:** khoá source IDs, artifact hashes, native template/parser, bank MMR, seed, precision/backend, cap context/deadline, code/scorer và thứ tự sample. Lưu total time bao gồm ASR/agent/tool; ghi setup/load riêng và chỉ miễn khỏi deadline nếu quy định chấm thực sự cho phép. Mọi exception/timeout vẫn score0.

302 case là **gold-agent development panel**:152 dev-A +150 agent-heldout.136/150 từng train ASR,13 dùng ASR loss selection; không coi302 audio là heldout độc lập. Dev-A đã dùng chọn cấu hình cũng không phải fresh confirmation. Không mở dev-B/validation nếu chưa được phép; nếu không có tập mới, tuyên bố đúng mức “cải thiện trên development đã tái sử dụng”. [W12-027,033]

Score chính giữ nguyên state gate + actual-call F1. Bootstrap paired theo source; không loại mẫu lỗi/timeout, không bootstrap các turn độc lập. Báo Δ, CI, win/loss/tie, D3, latency và số lần chọn candidate. N≈1.552 để phát hiện+2/80% là xấp xỉ từ SD0,281173, vượt panel hiện tại; **không đủ power là chưa rõ, không phải bằng chứng gain0**. [S23–S25]

Đề nghị chốt ngưỡng giá trị **+2 điểm** trước run. Candidate có Δ tốt nhưng CI qua0 chỉ được giữ làm ứng viên, chưa khẳng định hơn BEST. Khi có nhiều so sánh xác định trước, dùng CI/kiểm định điều chỉnh số so sánh thực tế;6 experiment không mặc nhiên là6 comparison vì checkpoint và nhiều nhánh cũng là lựa chọn. Bonferroni α/m không sửa việc chọn qua nhiều lần trên cùng dev. Cần tách development và một lần xác nhận cuối. [S26]

Cổng promote chung: task score đạt ngưỡng đã chốt với bằng chứng thống kê đủ cho tuyên bố; không lỗi protocol/leakage; parameter/context dưới giới hạn; A30 đo thật đáp ứng deadline. Timeout cần báo và tính0, không giấu để đạt percentile; bất kỳ trường hợp vượt30giây là vấn đề cần xử lý trước phát hành. Nếu thiếu A30, ghi “latency chưa xác nhận” và giữ BEST.

Không tăng số tham số chỉ vì model có tên nhỏ: báo cáo tensor hiện có cho tổng bảo thủ **5.321.691.648** theo summary của chính BEST Kaggle (`outputs/kaggle/v11-p-retrieval-a152-01/results/paired-retrieval/audio152-main-mmr-quota.summary.json`). Không mặc định còn đủ chỗ thêm ASR/retriever; audit lại mọi artifact thay đổi. LoRA/data augmentation không đồng nghĩa inference cần thêm model. RAM/GPU footprint của context/LoRA phải đo sau duyệt; paper không bảo đảm fit.

Luật BTC được dẫn trong S27: model/data public trước26/10/2026, licence phù hợp; tổng<6B,LLM<5B,context≤16K,offline,A30/30giây,một ToolEnv và toàn bộ actual calls. Không build, submission, đổi BEST, merge main hay push job trong đợt nghiên cứu này. [W12-022,026,034]

<div style="page-break-after: always;"></div>

<!-- Trang 6/6 -->
## 6. Không nên làm tiếp và kỳ vọng đến16/11

Không nên:

1. Lặp một filter nhỏ rồi giải thích oracle+19 là gain sẵn có. Oracle thêm nhiều tín hiệu đúng, R1 có distractor; causal mechanism chưa tách. [W12-027,032,033]
2. Gọi pilot8 update là bằng chứng SFT thất bại, hoặc nhân hàng nghìn paraphrase thành “đủ dữ liệu”. Độ phủ source/record/ask và target token mới quyết định phép thử có ý nghĩa. [W12-027]
3. Đổi model theo BFCL khác version, MMMLU aggregate hay số effective parameters; chưa có đối chứng Việt/tool/latency đồng thời. [W12-005,007,024–026]
4. Thêm ASR phụ/ensemble hoặc retriever nặng trước khi chứng minh lợi ích dưới tổng<6B/30giây. PhoWhisper có WER Việt tốt nhưng không có so ASR2 cùng điều kiện. [W12-009,017,018]
5. Tuning bằng public leaderboard, mở tập bị khoá, hoặc gọi302 audio là độc lập. Dùng lại holdout không được “làm mới” bằng việc đặt tên freeze. [W12-020,027]
6. Dùng loss giảm, valid JSON hay schema đúng thay task score. BFCL kiểm cả state/response; argument hợp lệ về kiểu vẫn có thể chọn nhầm bản ghi. [W12-015,034]

**Kỳ vọng thẳng thắn:** mốc đã quan sát là public29,68/dev-A audio30,56; gold40,72 trên môi trường khác chỉ gợi ý còn dư địa, không phải trần audio chắc đạt. Tài liệu không cho phép dự báo có xác suất về điểm trước16/11, cũng không bảo đảm tăng+2 trong ngân sách hiện có. Kịch bản mục tiêu để quyết định đầu tư là **thêm2–5 điểm**, với khả năng kết quả cuối vẫn xấp xỉ BEST. Không hứa50–70 từ oracle; các hiệu ứng không cộng được. [W12-029]

Ưu tiên thời gian còn lại: chốt phép đo → một thay đổi grounding/finish → một pilot SFT nếu dữ liệu qua gate → xác nhận audio/A30. Các nhánh selector/demo chỉ xét khi bằng chứng còn thiếu, không mở nhiều hướng đồng thời. Nếu đến hạn chưa có candidate qua gate thì dùng BEST đã xác minh, không chọn candidate vì hết thời gian.

**Dấu vết và lệnh phân tích:** Q sở hữu metrics ở repo chính; các claim dùng ở đây đã ghi W12-027,028,033–035. Có thể đọc lại mà không nạp model:

    python3 -m json.tool research/lifemate/q-internal-metrics-v12.json
    python3 -m json.tool outputs/kaggle/v11-p-retrieval-a152-01/results/paired-retrieval/audio152-main-mmr-quota.summary.json
    python3 -m json.tool outputs/handoff/research-v12.json
    rg -n 'training_seconds|updates' outputs/kaggle/v7-b-main-resume-01/results/lora-epoch/summary.json

Các lệnh chạy ở repo chính. Tài liệu ngoài, tác giả/năm/trích ngắn và điều kiện áp dụng: w-literature-v12.md, S01–S27; lịch sử truy vấn gồm cả thất bại trong `.worktrees/train/research/lifemate/w-sources.jsonl` và `research/lifemate/q-sources.jsonl`.

**Trạng thái:** không có job W, không chạy model hay thay pipeline trong v12. Q đã hợp nhất qua outputs/handoff/research-v12.json; Q và W dừng, chờ người dùng duyệt thí nghiệm.
