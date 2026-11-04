# LifeMate v10 — Phần pipeline và kế hoạch kỹ thuật của L

Bản làm việc 05/11/2026. Phần này để D ghép với chẩn đoán vào báo cáo chung ≤5 trang. D giữ kết quả phân rã ASR, oracle và waterfall; không thay các kết quả đó bằng suy luận của L. Chỉ các kết luận có trong `L-FINDINGS.jsonl` được dùng ở bản chốt. Chi tiết nguồn: `l2-literature.md`; thiết kế đầy đủ: `l3-pipeline.md`.

## Quyết định dựa trên bằng chứng

Giữ hai model hiện có: ASR2 từ Qwen3-ASR-0.6B và Qwen3.5-4B. Metadata nguồn có tổng5,597873664B, LLM4,659865088B, Apache2.0; release log chính thức đều trước26/10/2026 (L-0008/L-0009). Cần audit tensor artifact deploy riêng. Không thêm encoder/reranker hoặc đổi audio-LLM khi chưa có bằng chứng tiếng Việt, tool calling và giới hạn tham số phù hợp.

BM25 few-shot trên152gold đạt **40,7536 so32,2504**, +8,5032đ; pairedbootstrap95%[+1,9312;+14,8550], 36win/13loss/103tie (L-0017). Đây là sàng lọc Mac với gold transcript và timeout60s, chưa phải điểm audio/Kaggle/A30. False-empty tăng15→22; true-empty đúng6/11→7/11. 17mẫu chuyển sang đúng state nhưng15mẫu mất state; tăng ròng2 không mô tả hết thay đổi. Retrieval đáng xác nhận nhưng không chữa được dừng sớm (L-0019).

Main FT gold31,4693 soBEST32,2504, delta−0,7811 vớiCI95[−7,5251;+5,5525], chưa cho thấy cải thiện dù false-empty giảm15→7 (L-0021). Không chọn checkpoint chỉ theo số call. Audit training có142step0empty/924, tất cả là goldempty; chưa thấy nhãn dừng đầu lượt sai (L-0018).

**BoN train12×5 đã xong:** greedy41,6667→oracle45,8333, chỉ một mẫu tăng0→0,5; sốmẫu điểm1 vẫn5/12. Nhómask cả15rollout đều0: tựchọn thực thể thayhỏi hoặc text-only (L-0023/L-0024). Chưa mở rộng RFT từ model hiện tại; sửa grounding/dữliệu trước. **Grammar:** cảbaseline vàconstrained đều đúng3/3, outputgiốngnhau; đây là feasibilityMLX, chưa cógain LifeMate (L-0026). H1audio đangchạy, không dùng số trunggian.

## Pipeline chính và dự phòng

```mermaid
flowchart LR
 A[Audio + history hợp lệ] --> B[ASR2]
 B --> C[Request + history + tool schema]
 T[Bank train, BM25 nếu qua gate] --> C
 C --> Q[Qwen3.5: Call / Ask / Finish]
 Q --> V[Kiểm schema và nguồn argument]
 V --> E[Một ToolEnv; actual calls]
 E --> O[Observation và tiến độ yêu cầu]
 O --> Q
 Q --> F[Finish khi đã giải quyết yêu cầu]
 R[Rollout train nhiều seed] --> S[Replay và scorer ngoài agent]
 S -. quỹ đạo đúng, SFT pilot .-> Q
```

**Phương án chính:** agent có grounding, kiểm tiến độ yêu cầu và học từ quỹ đạo train đã replay đúng. ID/giá trị phải lấy từ input, history hoặc observation hợp lệ; thiếu ID thì dùng read cần thiết, không đọc mọi state và không chèn read thừa theo luật cứng. `done:true` của một tool không chứng minh toàn bộ yêu cầu xong. Cho phép finish khi gold-empty về mặt ý định, hỏi khi thiếu thông tin bắt buộc, hoàn tất phần đủ dữ kiện trước khi hỏi nếu tool contract cho phép. Không dùng label, hidden final_state hay scorer chọn quỹ đạo tại inference; mỗi mẫu chỉ một ToolEnv.

| Khối | Lỗi nhắm tới và bằng chứng | Căn cứ nghiên cứu / giới hạn |
|---|---|---|
| BM25 từ bank train đã kiểm | Chọn ví dụ hợp ý định/chuỗi hành động; L-0017 có gain gold nhưng false-empty xấu hơn | [Rubin, Herzig, Berant, NAACL2022](https://aclanthology.org/2022.naacl-main.191/): “train an efficient dense retriever from this data”. BM25 là pilot riêng, không tái tạo dense retriever của paper. |
| Grounding argument + tiến độ read/write/ask/finish | D: argument oracle+22,4841đ, prefix+9,1689đ; hai số không cộng. Normalization đơn thuần của R không tăng score train150 (L-0015) | [Salesforce, xLAM-2, 2025](https://huggingface.co/Salesforce/xLAM-2-3b-fc-r): “simulated agent-human interactions”; dùng ý tưởng quỹ đạo tương tác, không chọn checkpoint NC làm inference. |
| Sinh train nhiều seed → replay → chọn quỹ đạo → SFT pilot | Giảm sai ID, thiếu/thừa bước; chỉ đáng làm nếu BoN tìm được quỹ đạo đúng | [Zelikman và cộng sự, STaR2022](https://arxiv.org/abs/2203.14465): “fine-tune on all the rationales that ultimately yielded correct answers; repeat”. Chỉ mượn generate–verify–SFT, không cần train rationale. [Liu và cộng sự, ToolACE2024](https://arxiv.org/abs/2409.00920): “a dual-layer verification system combining rule-based and model-based checks”. |
| Grammar/schema theo tool và finish | Ngăn sai cấu trúc; CPU9casePASS vẫn nhận99:99 (L-0016) | [Noam Gat và contributors, LMFE, tài liệu2026](https://github.com/noamgat/lm-format-enforcer): “Does not modify the high level loop of transformers API”. Chưa chứng minh tích hợp native XML/Qwen/T4; schema đúng không bảo đảm đúng ý định. |

**Dự phòng:** giữ checkpoint/controller đã được xác nhận, chỉ thêm retrieval nếu audio thắng và sửa argument xác định có chứng cứ. Không coi rule chuẩn hóa định dạng là cách thu lại22,48đ oracle. Audio-LLM chưa đạt cổng bằng chứng, không phải dự phòng sẵn dùng (L-0009/L-0014).

Luật BTC cho phép synthetic ở development: “Synthetic data may be generated with other services or models (LLM, TTS, …) during development, but these must not be used at inference.” — [Zalo AI Challenge2026](https://api-challenge.zalo.ai/fe/api/config-detail?name=rule&title=1&utm_source=default&utm_medium=default&utm_campaign=default), L-0006. Phạm vi này chỉ dùng partition train; không label public/private, không dev-B/validation, không tự chi tiền cho teacher/TTS.

## Kế hoạch đề xuất đến 16/11 — chỉ triển khai sau khi người dùng chọn hướng

Ưu tiên theo lợi ích đo được, độ chắc và chi phí; không tạo con số kỳ vọng90 từ tổng oracle. Các ngân sách dưới đây là trần lập kế hoạch, không phải benchmark T4.

| Thời gian | Việc và tiêu chí giữ | Ngân sách dự kiến |
|---|---|---|
| 05–06/11 | D hoàn tất paired main gold/audio và oracle; L bàn giao BM25/BoN/grammar. Chốt baseline, hash, manifest; không đổi BEST trong nghiên cứu. | Phép thử Mac riêng≤1h, khóa chung≤2h; không train. |
| 06–07/11 | Xác nhận BM25 cùng control trên T4×2/FP16/pip. Giữ nếu audio pairedCI95 dưới>0, không lỗi replay/schema mới; báo riêng true-empty, false-empty và timeout. Nếu không đạt, giữ baseline. | Một job≤2h wall: tối đa4GPU-device-hours nếu dùng cả2T4; quota thực phải đủ job+3h. |
| 07–09/11 | Thử riêng grounding và stop/ask trên train/heldout-train; không ghép nhiều thay đổi. Giữ khi state+score tăng, không chỉ giảm empty. | Pilot≤1h/job, tối đa2GPU-device-hours/job trên2T4; chỉ mở job tiếp khi có kết quả. |
| 09–11/11 | BoN12 hiện chưa đủ mạnh: sau sửa grounding/dữliệu, kiểm M=64,N=4 trước; chỉ tăng M=256 khi có trajectory đúng mới và heldout gain; replay, audit chosen/rejected, SFT ngắn rồi heldout-train paired. Nếu không có quỹ đạo đúng, sửa nguồn dữ liệu/grounding trước; không chuyển thẳng GRPO. | Với giả định15–30s/rollout:4,27–8,53GPU-device-hours sinh; SFT pilot≤1h/job. Không suy thời gian full train. |
| 11–13/11 | Chỉ thử ASR context/n-best deterministic khi D đã đo phần mất do ASR cùng nền. Grammar chỉ tích hợp khi paired protocol không làm giảm semantic score. | Mỗi ablation≤1h/job; không tải model mới trước nhu cầu đo cụ thể. |
| 14–16/11 | D/P xác nhận regression, latency thực trên A30 nếu có quyền truy cập, đóng gói/replay và provenance. L không đổi BEST/submission. | Đặt ngân sách theo quota/thiết bị thật; không thuê GPU. Không nộp khi chưa đạt cổng kỹ thuật. |

Inference phải có watchdog30s và actual calls. Ước tính A30 chỉ theo công thức `ASR + tổng prefill + tokens/Rdecode + tools/control`: giả định4s+4s+360/(20–40token/s)+1s cho18–27s; nếu chỉ10token/s thì45s và thất bại. Đây là kịch bản **chưa đo**, không suy từ Mac/T4 (L-0014). Đo p95/max với mọi audio history; không giữ deadline mềm nếu làm mất điểm. Full666unittest vàRuff489PASS sau sửaadaptergrammar; smoke6decodePASS (L-0027). Mọi notebook/dataset private; khi có upload, người dùng chia sẻ group “Zalo AI Challenge 2026”.

## Mục tiêu90

Chưa có bằng chứng đạt90. Ngay oracle argument của BESTgold chỉ lên54,7345; main oracle argument48,7751 (L-0014/L-0021). Oracle dùng nhãn đúng nên là chẩn đoán, không phải gain triển khai. Hướng đáng làm là tăng grounding và chất lượng quỹ đạo, giữ retrieval nếu audio xác nhận; phải đo các tương tác và ASR cùng nền. Không train full trước đúng lệnh “train full”.
