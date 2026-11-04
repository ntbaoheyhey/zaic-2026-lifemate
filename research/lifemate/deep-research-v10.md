# LifeMate v10 — Chẩn đoán D và hướng kỹ thuật L

**Báo cáo hoàn tất D0–D6, 05/11/2026.** Phạm vi: train, train-heldout và dev-A; không đọc prediction public. Kết luận lấy từ `D-FINDINGS.jsonl` và `.worktrees/train/research/lifemate/L-FINDINGS.jsonl`. Điểm dùng cùng proxy scorer đã kiểm ở D1; chưa chứng minh tương đương hoàn toàn scorer BTC.

## 1. Hệ thống thật và mười kết luận

```mermaid
flowchart LR
 A[Audio yêu cầu và history] --> B[ASR2]
 B --> C[Context, schema, ví dụ train]
 C --> D[Qwen3.5: tối đa 256 token mỗi lượt]
 D --> E[Kiểm cấu trúc, nguồn ID, call lặp]
 E --> F[Một ToolEnv, ghi actual calls]
 F -->|Observation| C
 D -->|Không có call| G[Dừng]
 F --> H[Call log và state hash]
```

1. E5 chọn **2–3 ví dụ theo app/độ dài/ID**, không phải năm ví dụ gần nghĩa. D-006.
2. `final_text` kết thúc lượt dù yêu cầu chưa được làm. False-empty main/fast đã kiểm đều là chuỗi rỗng; main gold dừng sau một token, không phải lời xác nhận. D-019.
3. Replay gold đạt **100/100 trên 1.081 train + 152 dev-A**; hash, kết quả tool và call log khớp. D-003.
4. Cùng Mac, BEST audio **17,88 → gold 32,25**; main **23,86 → 31,47**. Gain tương ứng 14,37 và 7,61, đều có CI95 dương. Transcript đúng chưa đủ. D-012/027.
5. Main gold **31,47**, so BEST 32,25: delta −0,78, CI95 [−7,53;5,55]. Chưa có bằng chứng FT cải thiện trên gold. D-017.
6. Main gold có **42 sai tool, 32 sai argument, 18 thừa call**, chỉ 7 false-empty. Giảm empty không đồng nghĩa tăng tổng điểm. D-018.
7. Cung cấp tập tool đúng cho main đạt **50,54**; cung cấp chuỗi đúng đạt **47,87**, nhưng chỉ thực thi đủ chuỗi ở 104/152 mẫu. D-024/025.
8. Heldout150 với 44 false-empty thuộc **fast FT**, không phải main; không trùng 803 nguồn train FT. D-005/013.
9. **142/924** ví dụ FT bước đầu không-call đều là gold-empty; chưa thấy nhãn dừng đầu lượt sai trong artifact này. D-013/015.
10. BM25 tăng gold **8,50** và audio **7,65** điểm, CI95 dương; false-empty audio tăng 17→32 nên chưa qua cổng Kaggle. Baseline không LLM đạt 23,18 gold. D-008/016/021.

Chi tiết: [D0](d0-system-walkthrough.md), [D1](d1-measurement.md), [D3](d3-error-taxonomy.md), [D4](d4-data.md). Có 364 nhãn lỗi kèm predicted/gold calls, chỉ lưu local. Kiểm tay 30 mẫu BEST đồng ý 25/30 (83,33%); nhãn tự động giúp phân tích, chưa phải nguyên nhân duy nhất của mỗi mẫu.

## 2. Thác nước có nhánh và trần lợi ích

| Nền và phép thay | Control → kết quả | Diễn giải |
|---|---:|---|
| T4 audio, BEST → main E5 | 22,73 → 27,40 | +4,67; CI95 [−0,27;10,18], chưa đủ chắc chắn |
| Mac BEST, audio → gold | 17,88 → 32,25 | Transcript đúng và bỏ thời gian ASR |
| Mac main, audio → gold | 23,86 → 31,47 | +7,61; CI95 [1,47;13,62], không timeout 60s |
| Main gold → oracle tập tên / chuỗi | 31,47 → 50,54 / 47,87 | Hai can thiệp có nhãn, LLM sinh argument |
| BEST gold → oracle argument / prefix | 32,25 → 54,73 / 41,42 | Hai nhánh độc lập trên cùng control |
| Main gold → oracle argument / prefix | 31,47 → 48,78 / 37,60 | Hai nhánh độc lập trên cùng control |

Main audio/gold khớp 19 hash code và LLM manifest; 534 transcript ASR khớp BEST. Gold sửa cả request/history và bỏ thời gian ASR; đây chưa phải tác động thuần của lỗi phiên âm hay benchmark latency. D-027.

Oracle tập tên tăng **19,07** điểm, CI95 [13,16;25,17]; trong đó 3,29 điểm do biết đúng các mẫu gold-empty. Thêm argument gold trên trajectory mới này đạt **70,51** (D-024). Oracle chuỗi tăng **16,40**, CI95 [9,20;23,44], còn 8 timeout và 36 mẫu hết lượt sinh. Names lọc schema; sequence giữ catalog đầy đủ. Vì thế không coi chênh lệch hai arm là tác dụng riêng của thứ tự, cũng không gọi 47,87 là trần khi chuỗi được thực thi hoàn hảo (D-025).

Ngay khi được chỉ tên call kế tiếp, model vẫn trả rỗng **146 lượt trên 57 mẫu**; đó là thiếu proposal, không phải 146 lỗi cú pháp (D-026). Các can thiệp có thể cứu cùng mẫu nên **không cộng delta**. Prefix chỉ xóa call cuối thừa; oracle chuỗi đã chứa thông tin điểm dừng. Replay gold 100 chỉ chứng minh quỹ đạo gold hợp lệ. Định nghĩa và lệnh tái tạo: [D2](d2-oracle-ladder.md).

Năm nhóm lớn nhất của **main gold**, tính trên 152 mẫu. Cột cuối thay toàn bộ trajectory của nhóm bằng gold: đây là giới hạn lạc quan, không phải gain dự báo của một module.

| Nhóm | Mẫu / tỷ lệ | Sửa riêng yếu tố, gain trên toàn tập | Trần thay cả trajectory |
|---|---:|---:|---:|
| Sai tool | 42 / 27,63% | Đổi tên theo vị trí: +2,73 | +26,81 |
| Sai argument | 32 / 21,05% | Argument cùng tên/occurrence: +11,16 | +18,40 |
| Thừa call | 18 / 11,84% | Xóa surplus occurrence tốt nhất: +5,78 | +9,07 |
| Ý định/chưa hoàn tất | 10 / 6,58% | Chưa tách một module | +6,58 |
| Empty sai | 7 / 4,61% | Reminder: +0,00 | +4,61 |

D-018/023; CI95 của ba phản chứng lớn nhất lần lượt [0,88;4,92], [6,62;16,27], [2,70;9,10]. BEST/main gold không timeout 60s; main T4 audio có 3 timeout 30s, chưa đo gain thực thu khi bỏ giới hạn này. Không cộng các trần nhóm với oracle toàn tập.

## 3. Kết quả phủ định và quyết định D5

Gold replay không phát hiện lỗi scorer/runtime làm gold sai; điều này chưa chứng minh mọi prediction được chấm giống BTC. Template và EOS của base/main giống nhau; không thấy nhãn first-step dừng sai. Chưa xác định được nguyên nhân causal của stopping bias nằm ở loss, dữ liệu hay prompt. Không quy 44 false-empty heldout cho main.

Đổi tên tool không sửa hết nhóm “sai tool”. Chuẩn hóa kiểu cũng không thu lại oracle argument +22,48: normalization của R giữ nguyên score train150, chỉ tăng 0,2193 trên dev-A (L-0015). Grammar vẫn chấp nhận giờ 99:99 trong thử nghiệm cấu trúc, nên không bảo đảm đúng ý định (L-0016).

| Phép thử có control | Kết quả và quyết định |
|---|---|
| H1: BM25 few-shot | Gold +8,50; audio +7,65, CI95 [2,19;13,49]. Cùng 18 hash code và 534 transcript ASR. **Giữ tín hiệu nghiên cứu**, chưa gửi Kaggle vì false-empty tăng 15, vượt cổng ≤+2. D-021. |
| H2: nhắc lại khi dừng rỗng đầu lượt | Delta 0, CI95 [0;0]. 13 control chạy lại khớp, 139 mẫu ngoài nhánh giữ nguyên. False-empty 7→6 nhưng mẫu đổi vẫn sai argument; true-empty 6/11 không đổi. **Loại biến thể**, không chạy audio vì gold gain <1. D-023. |
| L: BoN train12×5 | Greedy 41,67 → oracle 45,83; chỉ một mẫu tăng từ 0 lên 0,5. Đúng hoàn toàn vẫn 5/12. **Chưa đủ bằng chứng** để mở rộng sinh dữ liệu bằng model chưa sửa. D-020. |
| L: grammar, ba cặp generation | Cả hai arm đúng schema/semantic 3/3, output từng cặp giống nhau. **Khả thi về tích hợp; chưa có bằng chứng gain LifeMate.** D-020. |

D5 kết thúc với hai giả thuyết và hai pilot của L; không mở thêm vòng tuning trên dev-A. Lỗi runner ở attempt02 xảy ra trước treatment, không được coi là kết quả âm; bản sửa qua 687 unittest và Ruff, attempt03 đã đo hợp lệ (D-022).

## 4. Pipeline đề xuất từ L

**Ưu tiên grounding và quyết định read/write/ask/finish**, kết hợp retrieval nếu qua gate. ID và giá trị phải có nguồn từ input, history hoặc observation hợp lệ. Thiếu thông tin thì read/ask đúng lúc; không thêm read cho mọi write. `done:true` của một tool chưa chứng minh cả yêu cầu đã xong. Mỗi mẫu chỉ một ToolEnv, output giữ mọi actual call.

Luồng đề xuất: **ASR2 → request/history → ví dụ train → Call/Ask/Finish → kiểm schema và nguồn argument → ToolEnv → observation và tiến độ yêu cầu → lượt tiếp theo.** Ở development, sinh quỹ đạo từ train rồi replay/chấm ngoài agent; chỉ SFT pilot khi có thêm quỹ đạo đúng. Scorer, label và hidden final_state không đi vào inference.

| Khối / lỗi nhắm đến | Nguồn sơ cấp và giới hạn áp dụng |
|---|---|
| Retrieval: chọn tool và ví dụ argument | [Rubin et al., NAACL 2022](https://aclanthology.org/2022.naacl-main.191/): chọn ví dụ cho in-context learning. BM25 là pilot riêng, không tái tạo dense retriever của paper. |
| Grounding, read/write/ask/finish | [xLAM-2, Salesforce 2025](https://huggingface.co/Salesforce/xLAM-2-3b-fc-r): dữ liệu tương tác mô phỏng; mượn thiết kế, không chọn checkpoint NC làm inference. |
| Sinh → verify → SFT: argument, thiếu/thừa bước | [STaR 2022](https://arxiv.org/abs/2203.14465), [ToolACE 2024](https://arxiv.org/abs/2409.00920): chọn và kiểm chứng lời giải. Gain oracle BoN chưa bảo đảm gain SFT. |
| Grammar: cấu trúc call | [LM Format Enforcer](https://github.com/noamgat/lm-format-enforcer): cần paired native XML/Qwen/T4; không hứa sửa semantic. |

Nguồn và trích dẫn được L kiểm tại L-0009/0014, `l2-literature.md` và `l3-pipeline.md` trong worktree train. Dự phòng: giữ checkpoint/controller đã xác nhận, chỉ thêm sửa hẹp có chứng cứ cùng nền. Audio-LLM chưa đủ căn cứ về tiếng Việt, tool calling và chi phí.

Giữ Qwen3.5-4B + ASR2. Tensor HF nguồn: LLM 4,6599B, tổng 5,5979B (L-0008); main MLX text-only: 4,2058B, tổng bound 5,1382B (D-014). Hai phép đếm khác phạm vi; phải audit lại gói deploy. BTC cho phép synthetic khi development, cấm dịch vụ/model ngoài ở inference (L-0006). Phiên này chỉ dùng partition train để học và chọn ví dụ.

## 5. Kế hoạch đến 16/11 và mục tiêu 90

Kế hoạch dưới đây chỉ mở sau khi người dùng chọn hướng. Ưu tiên theo gain đo được × độ chắc / chi phí; GPU-device-hours là ngân sách dự kiến, phải kiểm quota thật.

| Ưu tiên / ngày | Thí nghiệm và tiêu chí giữ | GPU-device-hours |
|---|---|---:|
| 1 — 06–07/11 | Sửa retrieval/stop trên train; xác nhận T4 cùng control khi Mac audio qua cổng empty ≤+2. Giữ nếu cận dưới CI95 gain >0, không thêm lỗi schema/replay; báo empty/timeout riêng. | ≤4: một job 2 T4 ≤2h |
| 2 — 07–09/11 | Grounding hoặc stop/ask riêng trên train-heldout; giữ khi state và score tăng, không chỉ giảm empty. | ≤2 mỗi pilot |
| 3 — 09–11/11 | Sau sửa grounding, kiểm 64 train×4 rollout trước; chỉ lên 256 khi có quỹ đạo đúng mới. Replay/audit rồi SFT ngắn và heldout paired. | Sinh 4,27–8,53 theo giả định 15–30s/rollout; SFT ≤2/pilot |
| 4 — 11–13/11 | ASR context/n-best theo gap cùng nền; grammar chỉ giữ khi paired không giảm semantic. | ≤2 mỗi ablation |
| 5 — 14–16/11 | Regression, replay, đo A30 thật nếu có quyền truy cập; đóng gói và kiểm provenance. | Theo quota/thiết bị thực; không thuê GPU |

Inference cần watchdog 30s; latency Mac/T4 không suy ra A30. Notebook/dataset private; người dùng chia sẻ group **“Zalo AI Challenge 2026”** khi có artifact mới cần BTC truy cập. Không train full trước đúng lệnh **“train full”**; BEST giữ nguyên trong đợt nghiên cứu.

**Chưa có bằng chứng hỗ trợ mục tiêu 90.** Gold hiện chỉ 31–32; retrieval gold 40,75; oracle tập tên 50,54 và thêm argument gold lên 70,51. Đây là phép chẩn đoán có nhãn, không phải điểm triển khai, cũng không chứng minh 90 bất khả thi. Cần sửa đồng thời ý định, grounding, quỹ đạo, dừng và audio; chưa đo được mức tăng tổng đó. D/L đã hoàn tất nghiên cứu được giao. Bước tiếp theo là người dùng chọn hướng trong kế hoạch; không tự mở thêm thí nghiệm hoặc train full.

Bàn giao D-028: lịch D đã **PAUSED**, job cuối hoàn tất và khóa Mac đã nhả. BEST giữ nguyên; chờ người dùng chọn hướng.
