# L3 — Pipeline đề xuất, v10

Trạng thái: L1–L5 của L đã hoàn tất; BM25 gold/audio, BoN và grammar có kết quả. D tiếp tục phần chẩn đoán riêng; L dừng chờ người dùng chọn hướng. Không phải cam kết vượt90. Toàn bộ nguồn model, benchmark, license và ngày phát hành ở `l2-literature.md`; số nội bộ từ `outputs/v10-d/best-gold-diagnosis.json`.

## Quyết định chính

Giữ ASR2 và Qwen3.5-4B đang có, xây **agent có grounding và dừng theo tiến độ nhiệm vụ**, rồi học từ quỹ đạo train đã replay đúng. **Chưa mở rộng RFT bằng lấy mẫu model hiện tại**: BoN12 chỉ tăng4,1667đ oracle, full-success vẫn5/12, nhómask0/3 (L-0024). Cần sửa grounding/nguồn trajectory trước khi thử RFT quy mô lớn hơn. Đổi audio-LLM chưa có bằng chứng tốt hơn và còn thiếu cổng tiếng Việt/license. Few-shot, grammar và RFT là các khối có thể bật tách biệt để đo; không mặc định ghép tất cả.

```mermaid
flowchart TD
    A[Audio và history được phép] --> B[ASR2 greedy; giữ nguồn mỗi span]
    B --> C[Context + yêu cầu cuối + schema tool runtime]
    C --> D[Qwen: các việc cần làm và hành động kế tiếp]
    F[Bank train; retrieval chỉ khi paired thắng] -.-> D
    D --> G{Call / Ask / Finish}
    G -->|Call| H[Kiểm schema + chuẩn hóa xác định + nguồn argument]
    H -->|Thiếu ID hoặc state hiện tại| I[Read hợp lệ trong cùng ToolEnv]
    I --> J[Observation và ID thật]
    J --> D
    H -->|Đủ dữ kiện| K[Write đúng mục tiêu]
    K --> L[Kiểm tool result và tiến độ từng việc]
    L --> D
    G -->|Ask: required còn thiếu| M[Hoàn tất phần đủ dữ kiện rồi hỏi]
    G -->|Finish: đã giải quyết hết hoặc empty hợp lệ| N[Actual calls + state_hash]
    M --> N
    O[Train rollout nhiều seed] --> P[Evaluator replay ngoài agent]
    P --> Q[Chọn quỹ đạo/cặp đúng state và ít call thừa]
    Q -. SFT pilot; DPO sau .-> D
```

Inference chỉ một ToolEnv cho một mẫu. Không đọc/clone state; không lấy scorer chọn trajectory tại inference; không xoá call đã gọi khỏi submission. Gold/reward chỉ ở evaluator train. `done:true` của một tool không tự chứng minh toàn bộ yêu cầu xong. `finish` cần đối chiếu các phần yêu cầu cuối, không dùng hidden final_state. Không hardcode thêm read cho mọi write: read thừa cũng mất F1. Khi observation trả nhiều ứng viên mà input/history không chỉ ra lựa chọn duy nhất, không tự lấy ID đầu tiên; cần giữ nhánh hỏi theo contract. Pilottrain L-0023 có cả trường hợp đọc đúng rồi tự chọn thực thể và trường hợp hỏi bằng text nhưng thiếu callask.

Đối chiếu thí nghiệm đã có của R (`R-NOW.md`): hậu xử lý argument trên train150 tăng call F1 từ0,438349 lên0,441735 nhưng **score giữ nguyên**; audit dev-A repair chỉ+0,2193đ. Vì vậy “normalization” thuần định dạng không được coi là cách lấy lại22,48đ oracle. Phương ánA cần sửa chọn giá trị/ID và chuỗi hành động, không chỉ cast kiểu. FallbackB là phương án ít thay đổi nếu A chưa qua gate, không phải đường90.

## So sánh ba phương án

| Phương án | Khối và tổng tham số | Lỗi nhắm tới / quy mô theo D | Rủi ro và quyết định |
|---|---|---|---|
| **A — chính**: grounded agent + trajectory SFT đã kiểm scorer | ASR2 (Qwen3-ASR-0.6B) + Qwen3.5-4B; tổng toàn tensor nguồn **5,597873664B**, LLM4,659865088B. BM25 không thêm model; grammar/validator không tham số học. Không thêm encoder/reranker khác. | Argument oracle +22,4841đ; best-prefix +9,1689đ. Taxonomy rough: argument33/152, extra29/152, false-empty15/152, missing-read6/152; wrong-tool33/152 trộn missing-read/ask. | Thay đổi stop và grounding có thể sinh read thừa hoặc hỏi sai. Chạy ablation trước; RFT chỉ có ích khi BoN tìm được trajectory đúng. Giữ main/base nào có gold+audio paired tốt hơn theo D, không mặc định main FT tốt. |
| **B — dự phòng**: giữ controller/checkpoint tốt đã xác nhận, chỉ vá normalization xác định và kiểm argument | Cùng hai model và **5,597873664B** bảo thủ; train không bắt buộc, không đổi protocol nếu grammar chưa pass. | Chủ yếu argument/ID/time và lặp call; không hứa giải quyết planning. | Phạm vi hẹp, dễ rollback. Các rule phải có chứng cứ input/observation, dùng `env.validate` trước `call`, giữ optional/default theo schema/scorer. Nếu BM25 hoặc grammar làm giảm điểm thì bỏ. |
| **C — chưa đạt cổng**: audio-LLM end-to-end | Qwen2.5-Omni-3B full5,537120672B hoặc Phi4-MM full5,574460384B (mỗi phương án dùng một model); không cộng ASR. Gemma3n E2B full5,439438272B cũng chưa đạt cổng. | Có thể giảm mất thông tin ASR; **chưa có số D chứng minh phần đó là nút thắt chính**, và không có WER/tool score Việt đã xác minh cho các model này. | Chưa xác minh đủ LLM<5B, license cuộc thi hoặc tiếng Việt/tool calling. Không tải, không làm phương án dự phòng vận hành. |

Parameter counts là metadata HF bảo thủ của nguồn, không thay tensor audit artifact đã tách/merge. Ngày release hai model chính có release log chính thức trước26/10/2026, cards Apache2.0; xem L2§9. Tên thương mại4B/0.6B không phải tổng thật.

## Ý nghĩa các “điểm có thể cứu”

Baseline BESTgold32,2504177, còn67,7495823 điểm tới100. Argument oracle22,484051 tương ứng **33,19% phần điểm đang mất**; prefix oracle9,168945 tương ứng **13,53%**. Hai phép thử không cộng được, và dùng nhãn đúng nên không phải mức tăng kỳ vọng. Trong taxonomy độc quyền của heuristic, thay toàn gold cho nhóm wrong-argument có upper bound17,1711đ, extra-calls14,7703đ, false-empty9,8684đ, missing-read3,5714đ, wrong-tool20,8333đ. Những upper bound này thay cả trajectory, **không chứng minh một module sửa đúng từng nguyên nhân**. Kiểm tay25/30 chỉ là audit nhỏ; không chuyển thành confidence interval của toàn152.

Main FT gold của D đạt31,469298 so BEST32,250418 (delta−0,781119; pairedCI95[−7,52510;+5,55246]), false-empty7 so15 (L-0021). Ít false-empty hơn chưa kéo tổng điểm lên: không chọn checkpoint chỉ theo một chỉ số. Oracle argument của main48,775063, prefix37,603383 cũng chưa chỉ ra đường90. Không ghép main gold/Mac với main audio/Kaggle để tính phần mất do ASR.

Ngay oracle argument đưa baseline lên54,7345 và oracle prefix lên41,4194, vẫn chưa chứng minh đường tới90. Cần giảm nhiều loại lỗi đồng thời và kiểm tương tác trên audio thực. Không dùng public26,44 làm baseline paired cho các số gold/Mac.

## Ước lượng A30: kịch bản có điều kiện, chưa đo

Không suy A30 từ T4 hay Mac. Với một mẫu, dùng:

`T = T_ASR(tất cả audio user cần thiết) + T_prefill(tất cả lượt) + tokens_generated / R_decode + T_tools + T_control`.

Vì chưa có tốc độ A30 đo được, hai kịch bản dưới đây chỉ là **ước tính lập kế hoạch theo giả định**, không phải lời hứa hardware:

| Kịch bản | Giả định độc lập cần đo trên A30 | Ước tính tính bằng công thức |
|---|---|---|
| A grounded/RFT, không gọi thêm LLM verifier | ASR4s, tổng prefill4s, decode360token tại20–40token/s, tool/control1s | **18–27s**; cần p95/max thực và watchdog30. Nếu360token không đủ planning thì không cắt để đẹp latency. |
| B vá hẹp, ít lượt hơn | ASR4s, prefill3s, decode240token tại20–40token/s, tool/control1s | **14–20s**, cũng chưa kiểm chứng. |
| C audio-LLM | Audio encoder/prefill, decode và số lượt chưa có phép đo Việt đủ tin cậy | **Chưa thể ước tính đáng tin**; không mượn số của A/B hoặc vendor-throughput khác concurrency. |

Nếu R_decode chỉ10token/s, kịch bảnA thành45s và thất bại; nếu history dài thì T_ASR/prefill tăng. Bởi vậy giữ 30giây hard watchdog, ghi riêng ASR/history/prefill/decode/tool. Thử các mức output budget có control score, không giữ soft deadline khi mất điểm. Kaggle T4×2/FP16/pip dùng xác nhận chất lượng/khả năng chạy; A30 phải đo khi có quyền truy cập phù hợp, không tự thuê GPU.

## Kế hoạch kỹ thuật theo cổng quyết định

1. **Khóa phép đo**: D xác minh scorer/replay/state, đối chiếu control; giữ manifest và hash. L4 BM25 chỉ đổi retrieval; so paired với control32,2504. Chạy BoN12 train và grammar smoke thật; không sử dụng dev-B/validation/public.
2. **Grounding nhỏ**: cache observation hiện lượt, ID phải từ history/context/tool result hợp lệ; normalize time/date/unit đúng schema chỉ khi suy ra duy nhất. Không đổi giá trị free text tùy tiện vì fuzzy và state có ngữ nghĩa khác nhau. Log lý do không execute; rejected validation không tự biến thành call.
3. **Stop/ask theo nhiệm vụ**: negative “đã trả lời nhưng chưa read”, “đã write nhưng còn mục khác”, và “thêm action sau khi xong”; train cùng protocol. Không ép stop khi mới chỉ một tool báodone; không hỏi lại required đã có trong observation.
4. **RFT có điều kiện sau khi người dùng chọn hướng**: BoN hiện tại chưa đủ mạnh để mở M=256. Sửa grounding/trajectory và kiểm lại M=64,N=4 trước; chỉ tăng lên256 nếu số trajectory đúng và heldout control cho thấy lợi ích. Freeze selection trước sinh; ưu tiên cặp khác score, audit thủ công một phần; fine-tune ngắn≤1h, heldout-train control. Gold152/audio152 là kiểm đánh giá, không nguồn target. Nếu BoN không có headroom, sửa dữ liệu/grounding trước, không mở GRPO.
5. **Grammar chỉ bật khi đạt**: schema union theo tool+finish, output đúng protocol, test empty/ask/multiple independent writes, đo score và token/latency paired. Smoke3case không thay152. Finite logit/mask/EOS fail phải lưu nguyên actual calls.
6. **Xác nhận**: một notebook private gom control và tối đa3biến thể trên cùngT4×2/FP16/pip; CPU2 và preflight4, claim/quota thật. Không BEST/submission trong phiênL; không train full khi chưa được lệnh. Nếu có upload private, người dùng chia sẻ group “Zalo AI Challenge 2026”.

## Kết quả L4 đã bàn giao và phần D tiếp tục

- **BM25 đã xong**: gold152 đạt40,753636 so32,250418, +8,503218đ, paired bootstrap95%[+1,931227;+14,855014], 36win/13loss/103tie. State84/152 so82/152; false-empty22 so15. Chọn retrieval làm khối cần xác nhận audio/T4, không kết luận nó chữa false-empty. Thời gian Mac trung bình16,11s so16,77s là diagnostic60s, không suy A30. Nguồn `outputs/l10-dynamic-paired-01.json` (L-0017).
- Phân rã BM25 (L-0019): true-empty đúng7/11 so6/11, đóng góp+0,657895đ; nhóm141mẫu cầncall đóng góp+7,845324đ. Có14mẫu mới thànhfalse-empty,7mẫu hếtfalse-empty (chỉ3mẫu tăngscore); nhóm vẫncall đóng góp+8,941815đ. State đúng tăng ròng2 nhưng17mẫu được cứu và15mẫu mất; không dùng con số ròng để phủ nhận churn. Nhóm gán nhãn heuristic wrong-tool/+3,9474 và argument/+3,7939 là mô tả, không là đóng góp nhân quả.
- **BoN đã xong** (L-0024): 60rollout, greedy41,6667; sample1 33,3333; oracleN và greedy+N45,8333. Gain4,1667đ chỉ từ một mẫu0→0,5; fullsuccess5/12khôngđổi. Empty3/3,ask0/3,action2/6; khôngtimeout/error/hashinvalid. Đây là ceiling train12 có stratification cốđịnh, khôngước lượng generalization. Ưu tiên sửa dữ liệu/grounding, chưa mở rộng sampling/GRPO.
- **Grammar đã xong** (L-0026): baseline3/3 và constrained3/3 schema+semantic đúng, từngcặp output giốngnhau; setup1,468s, overhead từngcặp+0,249/+0,023/+0,111s. Maskmedian21,912ms gồmMLXsync, không so trực tiếp với CPUmask. Smoke nhỏ không chứng minh cải thiện LifeMate/nativeprotocol/T4/A30; chưa tíchhợpproduction.
- **BM25 H1audio đã xong** (L-0028): 25,534670 so17,881161, +7,653509đ, CI95[+2,188244;+13,491659];24win/9loss/119tie. 18coreSHA và534ASR transcript khớp control. State64/152 so58/152; false-empty32 so17; true-empty7/11 so4/11. Gain nhóm cầncall+5,679825đ, empty+1,973684đ. Qua sàng lọc gold/audio Mac; ưu tiên xác nhận T4 nhưng không tuyên bố chữa stop.
- Audio diagnostic60s chạy40phút02, mean15,788s so17,889s; 1mẫu>30s so9, không dự báo score watchdog30 hoặc A30 từ đó. Không BEST/submission, không train full.
- D/main audio cùng nền và names/sequence oracle là phần D tiếp tục; không cản hoàn tất deliverable của L. Phần L báo cáo chung ở `deep-research-v10.md`.
