# Q — Nghiên cứu nội bộ v12

Ngày 05/11/2026. Chỉ đọc artifact và phân tích CPU; không nạp model, train, sinh dữ liệu, tải, build hay push job. Bằng chứng Q12-001–015 nằm trong `Q-FINDINGS.jsonl`; số liệu đầy đủ và SHA nằm trong `q-internal-metrics-v12.json`.

<!-- Trang 1/4 -->
## 1. Bản đồ điểm: không còn trần gold 31–32

BEST MMR đạt **30,5576 Kaggle audio** và **40,7174 Mac gold**. Con số 32,2504 thuộc base/E5 cũ; main/E5 gold là 31,4693. Không lấy chênh lệch Mac–Kaggle làm tổn thất do ASR: precision, runtime và deadline khác nhau. [Q12-002]

| Nhãn D3 | Base gold v10 | Main gold | MMR gold | E5 Kaggle audio | MMR Kaggle audio | Điểm mất MMR audio |
|---|---:|---:|---:|---:|---:|---:|
| Sai tool | 33 | 42 | 27 | 52 | 38 | 24,67 |
| Sai argument | 33 | 32 | 34 | 29 | 36 | 20,86 |
| Thừa call | 29 | 18 | 20 | 12 | 13 | 6,64 |
| Thiếu read | 6 | 5 | 3 | 6 | 6 | 3,25 |
| Chưa hoàn tất | 2 | 10 | 11 | 12 | 13 | 8,55 |
| Cần hỏi lại | 1 | 1 | 4 | 2 | 1 | 0,22 |
| Empty sai | 15 | 7 | 7 | 8 | 8 | 5,26 |
| Đúng hoàn toàn | 33 | 37 | 46 | 31 | 37 | 0 |
| Timeout, chồng nhóm | 0 | 0 | 0 | 3 | 2 | không cộng riêng |

Mỗi cột có 152 mẫu. D3 là nhãn ưu tiên theo luật, chưa kiểm tay lại; điểm mất = tổng(1−điểm mẫu)/152×100, không phải mức tăng chắc chắn sửa được. Hai timeout MMR nằm trong sai-tool và sai-argument. Tổng thiếu 69,4424 điểm. [Q12-002]

Từ base đến main gold, empty và thừa call giảm nhưng sai-tool/chưa hoàn tất tăng. Từ main đến MMR gold, sai-tool 42→27; tổn thất argument vẫn 18,3991 điểm. Trên Kaggle, sai-tool 52→38 nhưng argument 29→36; empty vẫn 8, gồm 3 cứu được, 3 lỗi mới và 5 lỗi giữ nguyên. MMR có 14 thắng, 8 thua, 130 hòa; đây là dịch chuyển lỗi, không phải mọi nhóm đều được sửa. [Q12-002/004]

<!-- Trang 2/4 -->
## 2. Oracle +19,07 nhưng filter chỉ +0,29: kết luận (c)

R1 giữ 309/318 tool-instance theo tập riêng từng mẫu: recall **97,17%**, trung bình **23,49 tool** (13–27), trong đó 21,45 tool ngoài gold. Precision theo tổng tập chỉ 309/3.570=8,66%. Đủ mọi gold tool ở 143/152 mẫu, hay 132/141 mẫu cần call; **không mẫu nào có tập dự đoán bằng đúng tập gold**. Set recall không đếm tool lặp; gold thực có 339 call. [Q12-003]

Trong 41 mẫu oracle cải thiện, **39 mẫu đã chứa đủ gold tool trong tập R1**; R1 chỉ cải thiện 5/39 và hòa 34/39. Trên toàn 143 mẫu đủ-tool: 5 thắng, 2 thua, 136 hòa. Trong 138 mẫu không tăng, 34 vốn đúng; 104 lỗi còn lại gồm sai-tool36, argument26, thừa20, thiếu-read5, chưa-hoàn-tất9, empty7, cần-hỏi1. Chín mẫu thiếu-tool gây −1,1842 điểm, bù mất phần lớn +1,4766 ở nhóm đủ-tool. [Q12-003]

Code oracle đồng thời: thu schema về tập **đúng chính xác**, thêm câu khẳng định tool cần dùng, chặn tên ngoài tập và xử lý gold-empty hoàn hảo. Riêng empty đóng góp +3,2895/19,0711 điểm. R1 chỉ lọc schema, luôn giữ ask, còn nhiều distractor. Vì vậy **(c) chưa đủ dữ liệu để kết luận cơ chế**: thiếu recall không giải thích phần lớn khoảng cách; nhưng chưa có đối chứng tách độ chính xác tập, positive hint, guard và stopping để khẳng định (b). Không chọn (a) chỉ từ delta thấp. [Q12-003]

Nguồn: `scripts/diagnostic_oracles_v10.py:43`, `.worktrees/train/src/lifemate/native_agent.py:408`, `outputs/v10-d/main-oracle-names-paired-03.json`; các join R1 nằm trong `q-internal-metrics-v12.json`.

## 3. SFT: recipe đã thực sự học gì?

| | Main | Fast | R5 pilot |
|---|---|---|---|
| Update/chọn | 307/chọn200 bằng loss | 131/chọn131 bằng loss | 8; đo4 và8, không chọn |
| LR đỉnh | 1e−4 | 1e−4 | 1e−5 |
| LoRA | r16/alpha32, 124 module, 16,23M tham số | như main | r4/alpha4, 7 module, 239.616 tham số |
| Độ dài/pairs | 8.072; 2.450 | 6.144; 1.044 | ≤8.072; chỉ học32 microbatch |
| Ngân sách | 1 epoch | 1 epoch sau lọc | 1.148 target token |

Cả ba chỉ tính loss trên completion assistant; observation là input đã mask. Main/fast lấy trung bình loss theo completion ở mỗi microbatch; heldout loss lại cân theo token. Main có 852/2.450 terminal EOS; 71/803 nguồn no-call (8,84%), fast51/386 (13,21%), dev11/152 (7,24%). Không có nhãn bước0 dừng rỗng khi gold cần call. Tần suất EOS là giả thuyết về trọng số, chưa phải nguyên nhân được chứng minh. [Q12-005/006]

Fast bỏ **1.406/2.450** pair quá dài, không cắt token; mất 8 tên tool xuất hiện trong dev. Main không bỏ thêm pair ở cap8.072; 144 tool phủ đủ108 tool dev, nhưng đã qua sàng lọc render trước đó. Khoảng cách phân bố call (TV) main/dev0,285; fast/dev0,374. Không dùng dev để chỉnh tỷ lệ tool. Template/EOS base-main cùng hash; audit803 prompt bước0 và2.450 biên completion đều khớp. Chưa kiểm định nhân quả cho các lượt sau hoặc số học runtime. [Q12-005]

<!-- Trang 3/4 -->
Main best loss0,06769 trên91 completion không so trực tiếp fast0,08844 trên48. Kiểm chung48 cho main0,06979 tốt hơn fast, nhưng đây không phải score agent. Main gold31,47 vẫn thấp hơn base32,25; không thể suy loss giảm sẽ tăng score. R5 cả step4/8 bằng control24,6141 trên150;148/150 chuỗi call không đổi. Pilot không gặp call R3 mới và không dùng pool R3 mở rộng; chưa đo tác dụng riêng của R3. [Q12-005/006]

Đối chiếu W đã xác minh [Q12-011]:
- **APIGen-MT**, Prabhakar et al./Salesforce (2025), [§5.1](https://arxiv.org/html/2504.03601v1): “predict only the assistant response tokens by masking the prompt and other messages”. Mask hiện tại cùng nguyên tắc; paper dùng full FT, “at most 3 epochs”, trộn3.820 trajectory với dữ liệu khác. Không công bố đủ LR/maxlen để sao chép; không có căn cứ chuyển sang học observation.
- **ToolACE**, Liu et al. (bản2025), [paper](https://arxiv.org/html/2409.00920v2): “rank as 16 and alpha as 32 for all modules”. Main đã cùng rank/alpha/LR1e−4, nhưng chỉ16 layer/1epoch; ToolACE all-module/3epoch. R5 nhỏ và ngắn hơn rất nhiều. Mask/maxlen ToolACE chưa kiểm chứng; model8B của paper không hợp giới hạn triển khai.

## 4. Nhiễu và bộ đánh giá

Các đối chiếu prompt giống hệt có133 gold,131 audio và83 gold mẫu giữ nguyên output/score: phương sai chênh lệch quan sát bằng0 **có điều kiện trên nhóm này**. Chưa tìm được bộ lặp độc lập full152 cùng pipeline/runtime để ước phương sai chạy-lại; không gộp các ablation, nền tảng hoặc checkpoint thành replicate. [Q12-012]

Với delta từng mẫu của Kaggle E5→MMR: SD0,28117; SE trung bình2,281 điểm; CI95 đã lưu[−1,2053;7,7476]. Giả định mẫu độc lập, hiệu ứng+0,02, kiểm định hai phíaα0,05 và power80%: `n=ceil((1.95996+0.84162)^2×0.281173^2/0.02^2)=1552`. Đây là xấp xỉ lập kế hoạch từ contrast đã chọn, không phải power bảo đảm cho mọi can thiệp. [Q12-004]

Dùng **dev-A152 + train-heldout150** cố định làm hai tầng phát triển **gold-agent**, khóa nguồn và mọi biến thể con khỏi SFT, classifier và bank; đã kiểm0 giao main/R3/R4/bank. Không gọi đây là test mới vì đã dùng nhiều lần để chọn hướng. Với SD trên,302 mẫu chỉ đạt power≈23,5% cho+2; mức tăng phát hiện được ở80%≈4,53 điểm. Repeated inference/biến thể cùng nguồn không làm tăng số mẫu độc lập. [Q12-004/008]

**Không mở rộng audio một cách tương tự:**136/150 heldout agent nằm trong ASR-train,13 nằm trong ASR loss-heldout,1 ngoài cả hai. Panel302 chỉ hợp cho gold-agent; audio152 dev-A vẫn là lớp đánh giá riêng, cũng đã dùng thích nghi. Giữ dev-B/validation cho xác nhận có kế hoạch; không đọc hay dùng thêm trong đợt này. [Q12-010]

<!-- Trang 4/4 -->
## 5. R3/R4: đủ để audit, chưa đủ cơ sở train full

| Pool đã có | Trajectory/nguồn | Tool | No-call | Chuỗi action riêng |
|---|---:|---:|---:|---:|
| R3 curated | 549/501 | 130 | 65 (11,84%) | 430 |
| R4 grounded | 3.092/773 | 145 | 120 (3,88%) | 1.384 |

R3 thiếu10 tên trong108 tool dev; R4 phủ đủ nhưng mỗi nguồn có4 biến thể, không phải3.092 yêu cầu độc lập. Cả hai0 giao dev-A/heldout150,0 nguồn ngoài train. R4 chỉ có30 biến đổi số và2 thời gian tương đối;252 alias không có căn cứ đã bị loại. Đúng replay/hash chưa chứng minh tự nhiên ngôn ngữ hay tổng quát hóa. [Q12-007]

R3 render E5 còn427 trajectory/1.188 pair/34no-call. Pool “novel”90 trajectory chỉ giữ nguyên multiset tool90/90:83 đổi text,6 reorder,1 giống;96 trường thay đổi, **0 numeric/date/ID**. Block MMR R31 còn13 nguồn/48pair/1.502 target token mỗi nhánh, không phải bộ SFT hoàn chỉnh. Prompt-token hai nhánh319.630/319.973 nên chưa equal-compute tuyệt đối. Phần common/no-call và sampler đầy đủ chưa chuẩn bị. [Q12-007]

Review P research60 bổ sung: hỗn hợp E5 cố định5.935 pair có1.243 pair/333 nguồn khớp ID/số đích trong nhiều record đã thấy; pilot32 gặp3 pair,4 ID và0 số. Đây chỉ là proxy tiếp xúc, không chứng minh chọn đúng ngữ nghĩa, học được hay sampler bất thường. Nguồn: `outputs/v11-p/research60-{record-exposure,review}-01.json`; đọc bằng `python3 -m json.tool`. [Q12-015]

Kết luận: có đủ nguyên liệu cho một đối chứng nhỏ, sau audit nguồn/render/MMR/exposure; **chưa có chứng cứ để train full hay hứa sửa lỗi binding**. Giữ no-call theo nguồn train, khống chế trọng số mỗi family và báo cáo phần rơi do cap. Không ngoại suy R31 sang toàn R3/R4. ASR phụ16 chỉ thua1/hòa15, delta−1,25; không đủ bác bỏ mọi hướng speech. [Q12-006/007/009]

## Tái tạo và việc còn mở

Từ repo `zaic`, chỉ phân tích file có sẵn:

```sh
PYTHONPATH=src:scripts .venv-full/bin/python outputs/v12-q/analyze.py
python3 outputs/v12-q/measurement.py
```

Hai script local đọc prediction/metrics/data; không inference, tokenizer, ToolEnv replay hay network. Kết quả ở `outputs/v12-q/`; bản aggregate đã lưu là `q-internal-metrics-v12.json`. Config/log SFT: `outputs/kaggle/{v7-b-main-resume-01,v6-ft-fast-epoch-01}/results/lora-epoch/{run,summary}.json`; R5: `outputs/kaggle/v11-r5-cuda-pilot-01/results/pilot/run.json`. Kiểm metadata bằng `python3 -m json.tool <file>`; loss-mask bằng `sed -n '137,157p' scripts/train_lora_cuda.py`.

W đã trả lời Q-W1..4 qua `outputs/handoff/research-v12.json`; phần chưa có bằng chứng được ghi rõ trong `w-literature-v12.md`. Chưa có variance full-run hoặc bằng chứng đủ để dự báo điểm trước16/11. Thiết kế chung đã hợp nhất ở `pipeline-v12-design.md`; mọi thí nghiệm phải chờ người dùng duyệt theo mục4 của `codex-v12.md`. Q không đổi BEST/submission và không chạy model.
