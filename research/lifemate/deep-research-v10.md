# LifeMate v10 — Chẩn đoán D và hướng kỹ thuật L

**BẢN LÀM VIỆC — chưa xong D6.** Cập nhật05/11/2026; chỉ còn chờ main audio cùng nền. Oracle chuỗi, H2 và phần L đã hoàn tất. Phạm vi train/dev-A, không prediction public; chưa đổi BEST. Nguồn kết luận: `D-FINDINGS.jsonl` và `.worktrees/train/research/lifemate/L-FINDINGS.jsonl`. Số liệu là proxy D1, không tuyên bố scorer BTC hoàn toàn tương đương.

## 1. Hệ thống thật và mười kết luận

```mermaid
flowchart LR
 A[Audio yêu cầu và history] --> B[ASR2]
 B --> C[Context + schema + ví dụ train]
 C --> D[Qwen3.5: tối đa256token/lượt]
 D --> E[Parse, schema, ID, chặn lặp]
 E --> F[Một ToolEnv, actual calls]
 F -->|Observation| C
 D -->|Không có call| G[Dừng]
 F --> H[Call log + state hash]
```

1. E5 hiện chọn2–3 ví dụ theo app/độ dài/ID; không phải5 ví dụ gần nghĩa (D-006).
2. Nhánh `final_text` dừng dù yêu cầu chưa thực hiện; toàn bộ false-empty main/fast đọc được là chuỗi rỗng, không lời xác nhận (D-019).
3. Gold replay đạt100 trên1.081train+152dev-A, không lỗi hash/result/schema; proxy vẫn có giả định chưa được BTC xác minh (D-003, D1).
4. BEST cùng Mac: audio17,88→gold32,25, +14,37đ, CI95[8,12;20,70]; đường audio quan trọng nhưng ASR hoàn hảo chưa đủ (D-012).
5. Main gold31,47 soBEST32,25, delta−0,78 CI95[−7,53;5,55]: chưa có bằng chứng FT cải thiện trên gold (D-017).
6. Main gold có42sai-tool,32sai-argument,18thừa-call; chỉ7false-empty. Giảm empty không đồng nghĩa tăng điểm (D-018).
7. Biết tập tool đúng trước khi sinh cho main50,54 (+19,07); chỉ sửa argument trên trajectory gốc cho48,78. Đây là các can thiệp khác nhau, không cộng delta (D-017/024).
8. Heldout150 với44false-empty thuộc **fast FT**, không phải main; mọi mẫu nằm ngoài803nguồntrain FT (D-005/013).
9. 142/924ví dụFT bước0 không-call đều là gold-empty; giả thuyết nhãn dừng đầu lượt sai bị bác bỏ trong artifact này (D-013/015).
10. BM25 tăng gold+8,50 vàaudio+7,65đ vớiCI95 dương, nhưng false-empty audio17→32 nên chưa qua cổngKaggle. Baseline khôngLLM23,18 (D-008/016/021).

Chi tiết và lệnh tái tạo: `d0-system-walkthrough.md`, `d1-measurement.md`, `d3-error-taxonomy.md`, `d4-data.md`. Nhãn364lỗi có predicted/gold calls lưu local, không commit/upload. Kiểm tay30BEST đồng ý25/30=83,33%; chưa coi nhãn heuristic là nguyên nhân duy nhất.

## 2. Thác nước có nhánh và trần lợi ích

| Nền và phép thay | Control → kết quả | Điều được đo |
|---|---:|---|
| T4 audio, BEST→mainE5 | 22,73→27,40 | +4,67 CI95[−0,27;10,18]; không kết luận từ hiệu số đơn thuần |
| Mac BEST, audio→gold | 17,88→32,25 | Tổng ảnh hưởng transcript và bỏ thời gian ASR |
| Mac main, audio→gold | Chờ →31,47 | Không lấy27,40T4 để trừ31,47Mac |
| Main gold, oracle tập tên / oracle chuỗi | 50,54 /47,87 | LLM sinh argument; chuỗi còn8timeout, chỉ104/152thực thi đủ |
| BEST gold→oracle argument / prefix | 32,25→54,73 /41,42 | Hai can thiệp độc lập trên cùng control |
| Main gold→oracle argument / prefix | 31,47→48,78 /37,60 | Hai can thiệp độc lập trên cùng control |

Oracle tập tên tăng +19,07đ, CI95[13,16;25,17]; gồm +3,29đ từ biết đúng mẫu gold-empty và +15,78đ ở nhóm cần hành động. Replay thêm argument gold trên trajectory này đạt70,51 (D-024). Oracle chuỗi tăng +16,40đ, CI95[9,20;23,44], nhưng controller/budget vẫn có thể ngăn thực thi đủ chuỗi (D-025). Names lọc schema, sequence giữ catalog đầy đủ; không dùng chênh lệch hai arm để kết luận tác dụng riêng của thứ tự. Biết số call bao gồm thông tin điểm dừng; prefix chỉ xóa phần thừa. Các phép này không phải trần chuỗi hoàn hảo và không được cộng thành90. Gold replay100 chỉ chứng minh quỹ đạo gold hợp lệ. Định nghĩa và provenance: `d2-oracle-ladder.md`.

Năm nhóm lớn nhất của **main gold**, denominator152; trần cuối là thay cả trajectory của nhóm bằng gold, không phải gain dự báo của một module:

| Nhóm | Số mẫu / tỷ lệ | Sửa đúng một yếu tố, đo trên toàn152 | Trần thay cả trajectory |
|---|---:|---:|---:|
| Sai tool | 42 /27,63% | Đổi tên theo vị trí:+2,73 | +26,81 |
| Sai argument | 32 /21,05% | Argument cùng tên/occurrence:+11,16 | +18,40 |
| Thừa call | 18 /11,84% | Xóa surplus occurrence tốt nhất:+5,78 | +9,07 |
| Ý định/chưa hoàn tất | 10 /6,58% | Chưa tách một module | +6,58 |
| Empty sai | 7 /4,61% | Reminder:+0,00 | +4,61 |

D-018; ba phản chứng lớn nhất có CI95 lần lượt[0,88;4,92], [6,62;16,27], [2,70;9,10]. Không cộng chúng với argument/prefix toàn tập. BESTgold/mainGold không timeout60s; main T4audio có3timeout30s, chưa đo gain bỏ timeout trên T4.

## 3. Đã bác bỏ và thí nghiệm xác nhận

Không có bằng chứng scorer/runtime tự làm gold sai; không có nhãn first-step dừng sai trong bộFT; template/EOS base vàmain byte-identical. Không quy44false-empty heldout cho main. Không cho rằng đổi tên tool đủ sửa nhóm wrong-tool, hay chuẩn hóa kiểu thu được22,48đ: thí nghiệm R normalization giữ nguyên score train150 và chỉ+0,2193đ dev-A (L-0015). Grammar kiểm cấu trúc vẫn nhận giờ99:99 (L-0016), không bảo đảm đúng ý định.

| Phép thử đã đăng ký | Kết quả / quyết định |
|---|---|
| H1: BM25 few-shot, cùngmodel/bank/controller | Gold+8,50; audio+7,65 CI95[2,19;13,49], nhưng false-empty+15. Giữ tín hiệu nghiên cứu, chưa gửi Kaggle do không đạt cổng empty≤+2. |
| H2: nhắc lại đúng nhánh dừng rỗng ban đầu | Delta0,CI95[0;0];13controlkhớp,139mẫu ngoài nhánh giữ nguyên. False-empty7→6 nhưng chuyển sangsaiargument; true-empty6/11khôngđổi. Loại biến thể, không audio (D-023). |
| L: BoN train12×5 và grammar generation | BoN41,67→45,83, chỉ1mẫu được thêm0,5; số mẫu đúng hoàn toàn5/12 không đổi. Chưa đủ bằng chứng để scale model chưa sửa. Grammar cả3cặp output giống nhau và đúng schema/semantic; chưa có gain. D-020/L-0024/0026. |

D5 đã kết thúc với hai giả thuyết và hai pilot của L; quyết định giữ/loại/chưa đủ bằng chứng ở bảng trên. Không mở thêm vòng tuning trên dev-A.

## 4. Pipeline đề xuất từ L

Giữ ASR2 và Qwen3.5-4B; tensor nguồn5,5979B tổng, LLM4,6599B, dưới giới hạn (L-0008). Bản main MLX text-only đã audit4,2058B, cộng ASR theo bound bảo thủ5,1382B (D-014); hai phép đếm có phạm vi khác nhau. Kiểm lại artifact deploy khi đổi gói.

**Hướng chính:** transcript/history→retrieval từtrain nếu qua gate→agent Call/Ask/Finish có căn cứ→kiểm schema và nguồn argument→một ToolEnv→observation và tiến độ yêu cầu→lượt tiếp theo. ID/giá trị chỉ từinput/history/observation; thiếu dữ kiện thì read/ask đúng lúc, không thêm mọi read bằng luật cứng. `done:true` của một tool chưa chứng minh cả yêu cầu hoàn tất. Quỹ đạo nhiều seed trêntrain được replay và chấm **ngoài agent**, rồi chỉ SFT pilot nếu có quỹ đạo đúng; scorer/label không xuất hiện ở inference.

| Khối / nhóm lỗi | Nguồn sơ cấp và giới hạn |
|---|---|
| Retrieval: chọn ví dụ cho tool/argument | [Rubin et al., NAACL2022](https://aclanthology.org/2022.naacl-main.191/), ví dụ cho in-context learning. BM25 là pilot riêng, không tái tạo dense retriever của paper. |
| Grounding và chuỗi read/write/ask/finish | [xLAM-2, Salesforce2025](https://huggingface.co/Salesforce/xLAM-2-3b-fc-r), dữ liệu tương tác mô phỏng; chỉ mượn thiết kế, không chọn checkpointNC. |
| Sinh→verify→SFT: argument/thiếu/thừa bước | [STaR2022](https://arxiv.org/abs/2203.14465), chọn lời giải đúng; [ToolACE2024](https://arxiv.org/abs/2409.00920), kiểm chứng nhiều tầng. Không mặc định chuyển gainBoN thành gainSFT. |
| Grammar/schema: cấu trúc call | [LM Format Enforcer](https://github.com/noamgat/lm-format-enforcer); cần paired nativeXML/Qwen/T4, không hứa sửa semantic. |

L-0009/0014; tài liệu nguồn và trích dẫn trong L2. Dự phòng: giữ checkpoint/controller đã xác nhận, thêm sửa hẹp chỉ khi có bằng chứng cùng nền. Audio-LLM chưa đủ căn cứ tiếng Việt/tool calling/chi phí. Synthetic được BTC cho phép khi development, không dùng dịch vụ/model ngoài ởinference (L-0006); chỉpartitiontrain.

## 5. Kế hoạch đến16/11 và đánh giá90

Đây là kế hoạch **sau khi người dùng chọn hướng**. Xếp hạng theo gain đo được×độ chắc/chi phí; không gán xác suất hay GPU-giờ giả chính xác. Ngân sách là trần lập kế hoạch, phải kiểm quota thật.

| Ưu tiên / ngày | Thí nghiệm và tiêu chí giữ | GPU-device-hours dự kiến |
|---|---|---:|
| 1 —06–07/11 | Sửa retrieval/stop trên train trước; chỉ xác nhận T4 cùng control khi Mac audio đạt cổng empty≤+2. Giữ nếu cận dưới CI95>0, không thêm lỗi schema/replay; báo empty/timeout riêng | ≤4, mộtjob2T4≤2h |
| 2 —07–09/11 | Grounding hoặc stop/ask riêng trêntrain-heldout; giữ khi state vàscore tăng, không chỉ giảmempty | ≤2 mỗi pilot |
| 3 —09–11/11 | Sau sửa grounding, kiểm 64 train×4 rollout trước. Chỉ tăng lên 256 khi có quỹ đạo đúng mới; replay/audit, SFT ngắn, heldout paired. Không có quỹ đạo đúng thì sửa dữ liệu trước | Sinh4,27–8,53 theo giả định15–30s/rollout; SFT≤2/pilot |
| 4 —11–13/11 | ASRcontext/n-best cócăn cứ từgap cùngnền; grammar chỉ khipaired không giảmsemantic | ≤2 mỗi ablation |
| 5 —14–16/11 | Regression/replay, latencyA30 nếu có quyền truy cập, đóng gói/provenance | Theo quota/thiết bị thật; không thuêGPU |

Không train full trước đúng lệnh “train full”. Không đổiBEST trong đợt nghiên cứu. Inference cần watchdog30s; mọi latencyMac không phảiA30. Notebook/dataset private; người dùng chia sẻ group **“Zalo AI Challenge 2026”** khi có artifact mới cần BTC truy cập.

**Mục tiêu90 chưa được dữ liệu hiện có hỗ trợ.** Gold chỉ31–32 cho cấu hình hiện tại, retrievalgold40,75; oracle tập tên50,54 và thêm argument gold lên70,51. Các số có nhãn đúng không phải điểm triển khai. Muốn90 cần sửa đồng thời ý định, grounding, quỹ đạo, dừng và audio; chưa có thí nghiệm đo mức tăng tổng đó. L đã hoàn tất phần kỹ thuật và nhả Mac; D còn các phép đo oracle và main audio đang chạy. Chốt báo cáo xong sẽ tạm dừng lịchD và chờ lựa chọn hướng, không tự mở train full.
