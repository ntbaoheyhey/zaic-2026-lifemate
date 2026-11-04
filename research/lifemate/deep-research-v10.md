# LifeMate v10 — Pipeline và kế hoạch kỹ thuật của L

Phần L đã hoàn tất ngày 05/11/2026 để D ghép vào báo cáo chung ≤5 trang. Phần chẩn đoán, waterfall và phân rã ASR do D phụ trách. Bằng chứng của phần này nằm trong `L-FINDINGS.jsonl`; nguồn và trích dẫn đầy đủ ở `l2-literature.md`, thiết kế chi tiết ở `l3-pipeline.md`.

## Kết luận hiện tại

Giữ ASR2 từ Qwen3-ASR-0.6B và Qwen3.5-4B. Tổng tensor nguồn là **5,597873664B**, riêng LLM **4,659865088B**; hai model dùng Apache-2.0 và có release log trước 26/10/2026. Đây là kiểm tra nguồn, cần audit artifact deploy riêng. Các audio-LLM khảo sát chưa đủ bằng chứng về tiếng Việt, tool calling và giới hạn tham số để thay thế (L-0008/L-0009; [card ASR](https://huggingface.co/Qwen/Qwen3-ASR-0.6B), [card LLM](https://huggingface.co/Qwen/Qwen3.5-4B)).

| Thử nghiệm đã hoàn tất | Kết quả | Ý nghĩa |
|---|---|---|
| BM25, 152 gold transcript | **40,75 so với 32,25**, tăng **8,50 điểm**, paired bootstrap 95% **[+1,93; +14,86]**; 36 thắng, 13 thua, 103 hòa | Đáng xác nhận trên audio. False-empty tăng 15→22; chưa sửa được lỗi dừng. L-0017/L-0019. |
| BM25, 152 mẫu audio với ASR thật | **25,53 so với 17,88**, tăng **7,65 điểm**, CI95 **[+2,19; +13,49]**; 24 thắng, 9 thua, 119 hòa | Qua cổng sàng lọc Mac. False-empty tăng 17→32; cần xác nhận T4 và xử lý stop/ask riêng. L-0028. |
| Best-of-N, 12 mẫu train, greedy + 4 mẫu ngẫu nhiên | Greedy **41,67**, oracle **45,83**; chỉ một mẫu tăng 0→0,5. Số mẫu đạt điểm 1 giữ nguyên **5/12** | Headroom nhỏ. Nhóm cần hỏi thêm: 15 lượt sinh đều 0 điểm. Chưa mở rộng RFT từ model hiện tại. L-0023/L-0024. |
| Grammar, 3 tình huống × 2 chế độ | Baseline và constrained đều đúng schema/ngữ nghĩa **3/3**, từng cặp output giống nhau | Xác nhận tính khả thi trên MLX; chưa có gain LifeMate. L-0026. |

H1 audio dùng đúng 18 hash mã nguồn của đối chứng; **534 transcript ASR giống hệt**. State đúng tăng 58→64/152, true-empty đúng 4→7/11; không timeout so với 1 ở control. Gain gồm +1,97 điểm từ nhóm empty và +5,68 điểm từ nhóm cần call. Cả gold và audio đều là **Mac diagnostic với timeout 60s**, chưa xác nhận T4 hoặc đạt watchdog 30s/A30. Trung bình Mac 15,79s so với 17,89s không đủ để kết luận về A30 (L-0028).

BM25 làm true-empty đúng tăng 6/11→7/11. Có 17 mẫu chuyển sang đúng state nhưng 15 mẫu mất state; mức tăng ròng 2 mẫu không thể hiện hết thay đổi. Main FT của D đạt 31,47 gold so với BEST 32,25; CI của chênh lệch chứa 0 dù false-empty giảm 15→7. Vì vậy phải chọn theo tổng điểm và state, không chỉ số call. Audit training cũng chưa thấy nhãn dừng đầu lượt sai: 142/924 step-zero empty đều thuộc gold-empty (L-0018/L-0021).

## Pipeline đề xuất

```mermaid
flowchart LR
 A[Audio và history hợp lệ] --> B[ASR2]
 B --> C[Request, history, schema tool]
 T[Ví dụ từ train; BM25 nếu qua gate] --> C
 C --> Q[Qwen: Call / Ask / Finish]
 Q --> V[Kiểm schema, nguồn argument]
 V --> E[Một ToolEnv; actual calls]
 E --> O[Observation, tiến độ yêu cầu]
 O --> Q
 Q --> F[Finish khi yêu cầu đã được giải quyết]
 R[Quỹ đạo train] --> S[Replay, scorer ngoài agent]
 S -. SFT có điều kiện .-> Q
```

**Phương án chính:** sửa grounding và quyết định read/write/ask/finish, rồi học từ quỹ đạo train đã replay đúng. ID và giá trị phải có căn cứ từ input, history hoặc observation hợp lệ. Khi có nhiều thực thể phù hợp mà yêu cầu chưa xác định được một lựa chọn, giữ nhánh hỏi lại; không tự lấy ID đầu tiên. Không chèn read cho mọi write vì call thừa cũng mất điểm. `done:true` của một tool không chứng minh toàn bộ yêu cầu đã xong. Cho phép finish với yêu cầu không cần tool, gọi tool hỏi khi thiếu thông tin bắt buộc, và kiểm tiến độ từng phần của yêu cầu.

| Khối | Lỗi và bằng chứng nội bộ | Căn cứ nghiên cứu |
|---|---|---|
| Retrieval từ bank train | Chọn ví dụ hợp ý định và chuỗi hành động; gain gold đã đo, cần audio xác nhận | [Rubin, Herzig, Berant, NAACL 2022](https://aclanthology.org/2022.naacl-main.191/): “train an efficient dense retriever from this data”. BM25 là pilot riêng, không tái tạo phương pháp dense retrieval. |
| Grounding và quỹ đạo tương tác | D: argument oracle +22,48 điểm, prefix oracle +9,17; không cộng hai số. Normalization đơn thuần của R không tăng score train150 | [Salesforce, xLAM-2, 2025](https://huggingface.co/Salesforce/xLAM-2-3b-fc-r): “simulated agent-human interactions”. Dùng ý tưởng dữ liệu, không chọn checkpoint NC làm inference. |
| Replay → chọn quỹ đạo → SFT | Chỉ mở rộng sau khi tạo được quỹ đạo đúng mới; BoN hiện tại còn yếu | [Zelikman và cộng sự, STaR, 2022](https://arxiv.org/abs/2203.14465): “fine-tune on all the rationales that ultimately yielded correct answers; repeat”. Mượn quy trình generate–verify–SFT, không cần train rationale. [Liu và cộng sự, ToolACE, 2024](https://arxiv.org/abs/2409.00920): “a dual-layer verification system combining rule-based and model-based checks”. |
| Grammar/schema | Chặn lỗi cấu trúc; không sửa được sai ý định, ID hoặc giờ | [Noam Gat và contributors, LMFE, tài liệu truy cập 2026](https://github.com/noamgat/lm-format-enforcer): “Does not modify the high level loop of transformers API”. Native XML của repo cần tích hợp riêng; chưa xác nhận T4. |

**Dự phòng:** giữ checkpoint/controller đã xác nhận; chỉ thêm retrieval nếu audio thắng và sửa argument xác định có chứng cứ. Không coi chuẩn hóa định dạng là cách thu lại 22,48 điểm oracle. Chưa chọn audio-LLM làm dự phòng vận hành.

Inference chỉ dùng một ToolEnv cho mỗi mẫu, giữ actual calls; không lấy label, hidden final_state hay scorer để chọn quỹ đạo. Synthetic được BTC cho phép ở development: “Synthetic data may be generated with other services or models (LLM, TTS, …) during development, but these must not be used at inference.” — [Zalo AI Challenge 2026](https://api-challenge.zalo.ai/fe/api/config-detail?name=rule&title=1&utm_source=default&utm_medium=default&utm_campaign=default), L-0006. Phiên này chỉ dùng partition train; không dùng dev-B/validation/public để train, không tự chi tiền cho teacher/TTS.

## Kế hoạch đến 16/11, sau khi người dùng chọn hướng

Các ngân sách là trần lập kế hoạch, chưa phải benchmark T4. Xếp retrieval đã có gain trước; grounding/dữ liệu trước RFT, DPO hoặc GRPO.

| Ngày | Thử nghiệm và tiêu chí giữ | Ngân sách |
|---|---|---|
| 05–06/11 | D hoàn tất main gold/audio cùng nền và oracle; L đã bàn giao BM25/BoN/grammar. Khóa baseline, manifest và hash. | Mỗi thử Mac ≤1 giờ, khóa chung ≤2 giờ; không train. |
| 06–07/11 | Xác nhận BM25 cùng control trên T4×2/FP16/pip. Giữ nếu cận dưới CI95 của gain audio >0, không lỗi replay/schema mới; báo riêng true-empty, false-empty và timeout. | Một job ≤2 giờ wall, tối đa 4 GPU-device-hours trên hai T4; quota thực đủ job +3 giờ. |
| 07–09/11 | Thử riêng grounding và stop/ask trên train/heldout-train. Giữ khi state và score tăng, không chỉ giảm empty. | Mỗi pilot ≤1 giờ/job; tối đa 2 GPU-device-hours/job trên hai T4. |
| 09–11/11 | Sau sửa dữ liệu/grounding, kiểm M=64, N=4 trước. Chỉ tăng M=256 khi có quỹ đạo đúng mới; SFT ngắn rồi đánh giá heldout-train cùng control. | M=256, N=4 với giả định 15–30 giây/rollout: 4,27–8,53 GPU-device-hours sinh; SFT pilot ≤1 giờ/job. |
| 11–13/11 | Chỉ thử ASR context/n-best deterministic khi D đã đo phần mất do ASR cùng nền. Grammar chỉ tích hợp nếu protocol mới không giảm semantic score. | Mỗi ablation ≤1 giờ/job; không tải model trước nhu cầu đo cụ thể. |
| 14–16/11 | D/P kiểm regression, đo A30 thật nếu có quyền truy cập, đóng gói và audit provenance. | Theo quota và thiết bị thực; không thuê GPU. L không đổi BEST/submission. |

A30 cần đo độc lập. Công thức: `ASR + tổng prefill + tokens / tốc độ decode + tool/control`. Giả định 4s + 4s + 360/(20–40 token/s) + 1s cho **18–27s**; nếu chỉ 10 token/s thì **45s**, không đạt. Đây là kịch bản chưa đo, không suy từ Mac/T4 (L-0014). Cần watchdog 30s, p95/max tính mọi audio history; không giữ deadline mềm nếu làm giảm điểm.

Sửa adapter grammar đã qua **666 unittest**, Ruff check/format và smoke 6 decode (L-0027). Mọi notebook/dataset phải private; nếu upload, người dùng chia sẻ group “Zalo AI Challenge 2026”.

## Mục tiêu 90

**Chưa có bằng chứng đạt 90.** Oracle argument của BEST gold chỉ lên 54,73; của main lên 48,78. Oracle dùng nhãn đúng là công cụ chẩn đoán, không phải gain triển khai. Hướng đáng làm là grounding và dữ liệu quỹ đạo, ưu tiên xác nhận retrieval trên T4 vì đã qua gold/audio Mac, rồi đo tương tác giữa các khối. Không train full trước đúng lệnh “train full”.
