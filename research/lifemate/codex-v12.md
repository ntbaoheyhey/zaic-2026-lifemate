# LifeMate v12 — Deep research để chọn pipeline ổn định (CHỈ NGHIÊN CỨU, KHÔNG THỬ NGHIỆM)

> Soạn 05/11/2026 lúc 21:30 VN, sau báo cáo P/R (chốt số 21:06). Dùng cho **2 chat Codex mới**:
> - **Phiên Q (nội bộ)** ở repo `zaic`;
> - **Phiên W (tài liệu ngoài)** ở `zaic/.worktrees/train`.
>
> Cả hai đọc cùng file này. Mỗi phiên làm phần của mình và lưu prompt vào `research/lifemate/codex-v12.md`.
>
> **Bắt buộc:** làm theo `research/lifemate/CHONG-QUEN-CONTEXT.md`. Q dùng `Q-NOW.md` và `Q-FINDINGS.jsonl`; W dùng `W-NOW.md` và `W-FINDINGS.jsonl`. Sau mỗi lần autocompact phải đọc lại các file này. Hai phiên trao đổi qua `outputs/handoff/research-v12.json`, ghi atomic.

## 0. Vì sao có đợt này

| Cấu hình | dev-A Kaggle audio | Public |
|---|---|---|
| pipeline-01 | 22,73 | 22,59 |
| main E5 | 27,40 | 26,44 |
| main + MMR (BEST hiện tại) | **30,56** | **29,68** |

- Gold transcript chỉ khoảng 31–32. **Oracle tập tool** đạt 50,5; thêm argument đúng thì 70,5.
- Kết quả v11:
  - lọc schema theo tập tool dự đoán chỉ +0,29;
  - pilot SFT (8 update) Δ0;
  - ASR phụ −1,25;
  - semantic retrieval không vượt MMR;
  - đã có 549 quỹ đạo R3 và 3.092 quỹ đạo R4 nhưng chưa train.
- CI95 của mức tăng trên 152 mẫu rất rộng, ví dụ [−1,21; 7,75], nên mỗi lần thử nhỏ ít khi kết luận được.

Người dùng thấy điểm tăng chậm. **Yêu cầu:** không vội. Nghiên cứu sâu trước, rồi đề xuất **một pipeline đủ ổn để phát triển tiếp**. **Mọi điều chưa biết phải được nghiên cứu (tài liệu, paper, code, dữ liệu sẵn có), không được tự chạy thử**, vì thử tốn đĩa, bộ nhớ và quota.

## 1. Luật của đợt này (quan trọng nhất)

**Cấm:**
- chạy model (Mac MLX, Kaggle, CPU nạp model);
- train;
- sinh dữ liệu mới;
- tải model hoặc dataset;
- build Docker;
- push job.

**Được phép:**
- đọc code, đọc log, đọc output và prediction đã có, đọc FINDINGS và journal;
- phân tích CPU nhẹ trên file đã có (đếm, nhóm, thống kê, bootstrap), không nạp model;
- đọc web và tài liệu (W làm chính);
- viết tài liệu.

**Đĩa:** không tạo file nặng hơn 50 MB. Kiểm `df` ở đầu mỗi lượt theo `disk-policy.md`.

**Luật chống bịa:** mọi khẳng định về paper, model hay benchmark phải có link, tác giả hoặc tổ chức, năm và trích nguyên văn ngắn. Thiếu nguồn thì ghi "chưa kiểm chứng". Mọi khẳng định về hệ thống của mình phải có file, số liệu và lệnh tái tạo (chỉ lệnh phân tích). Ghi truy vấn vào `research/lifemate/<q|w>-sources.jsonl`.

**Dừng an toàn:**
- ghi "v12 research tiếp quản" vào `INBOX-P.md` và `INBOX-R.md`;
- tắt lịch A và R (không huỷ job Kaggle nào đang chạy, chỉ ghi lại trạng thái);
- mỗi phiên tạo **một** lịch mỗi giờ trỏ về `<Q|W>-NOW.md`;
- việc backup tar02 lên Drive đang dở: Q để nó tự chạy xong, chỉ kiểm hash, không khởi động thêm.

## 2. Phiên Q — nghiên cứu nội bộ: hiểu thật vì sao các hướng vừa rồi không ăn

Chỉ dùng dữ liệu, prediction và log **đã có**.

1. **Bản đồ điểm hiện tại của BEST (MMR).** Từ prediction Kaggle 152 của BEST và prediction gold của main trên Mac (đã có), phân rã mất điểm theo nhóm lỗi D3: sai tool, sai argument, thừa call, chưa hoàn tất, empty, timeout. Ghi nhóm nào đã thu hẹp từ v10 tới nay, nhóm nào giữ nguyên.
2. **Vì sao oracle tập tool +19 mà lọc theo dự đoán chỉ +0,29.** Đọc output R1 rồi đo:
   - recall và kích thước tập dự đoán;
   - những mẫu oracle cứu được thì dự đoán có chứa đủ tool không;
   - khi tập dự đoán đúng mà điểm vẫn không tăng, lỗi chuyển sang dạng nào.

   Kết luận phải là một trong ba: (a) dự đoán kém; (b) lọc schema không phải cơ chế giúp, cái giúp là "biết tool"; (c) chưa đủ dữ liệu để kết luận.
3. **Vì sao SFT gần như không đổi điểm gold.** Main gold 31,47 so với BEST gold 32,25. Đọc config và log train (main, fast, R5):
   - số update, LR, loss masking (có học cả phần observation không);
   - template, max length và có cắt ngắn không;
   - tỉ lệ mẫu no-call, phân bố tool trong data so với dev-A;
   - heldout loss so với điểm.

   Liệt kê những điểm khác với các recipe công bố mà W tìm được.
4. **Độ nhiễu của phép đo.** Từ các run lặp có sẵn, ước phương sai của điểm 152 mẫu. Tính cần bao nhiêu mẫu để phát hiện mức tăng +2 với power 80%. Đề xuất bộ đánh giá phát triển lớn hơn, ví dụ dev-A cộng train-heldout cố định, chỉ dùng partition hợp lệ.
5. **Dữ liệu R3/R4 đã có:** độ phủ tool, độ đa dạng, rủi ro lệch phân bố. Đọc báo cáo R31 và review của P. Đánh giá đủ hay chưa để train, nhưng **không train**.
6. **Đầu ra:** `research/lifemate/q-internal-v12.md` (≤ 4 trang). Ghi các câu hỏi chưa trả lời được vào `research-v12.json` để W tìm trong tài liệu.

## 3. Phiên W — nghiên cứu tài liệu: cách người khác làm tốt bài này

Mỗi chủ đề phải có nguồn sơ cấp (paper, model card, repo chính thức), con số báo cáo và **điều kiện áp dụng cho bài của mình**: < 6B, tiếng Việt, 30 giây trên A30, 1.081 train, model phát hành trước 26/10/2026.

1. **Recipe fine-tune function calling cho model ≤ 8B:** xLAM-2, Hammer (function masking, chống thiên vị tên tool), ToolACE, Qwen tool-use, Granite/Llama function calling, APIGen-MT. Với mỗi recipe ghi: lượng dữ liệu, cách render quỹ đạo nhiều lượt, loss masking, LR/epoch, LoRA hay full, kết quả BFCL. Trả lời các câu hỏi của Q.
2. **Chọn tool khi catalog lớn:** tool retrieval (ToolRet, Gorilla retriever, COLT…), function masking, mô tả tool tốt hơn, chọn tool theo hai bước. Vì sao "biết tool" giúp mà lọc schema không giúp? Tìm bằng chứng.
3. **Agent nhiều bước có trạng thái:** τ-bench, BFCL multi-turn, ReAct so với plan-then-execute, state tracking, quyết định ask/finish. Model nhỏ nào làm tốt và nhờ đâu.
4. **Lấy ví dụ few-shot** (MMR đang thắng): nghiên cứu về chọn demo cho tool use. Có cách nào tốt hơn có bằng chứng không.
5. **Từ giọng nói đến hành động:** pipeline SLU → tool trong DSTC speech-aware, STOP, SpokenWOZ; cách giảm lỗi ASR lan truyền; ASR tiếng Việt tốt dưới 1B (WER có nguồn).
6. **Chọn model nền:** so các LLM ≤ 5B phát hành trước 26/10/2026 về tool calling (BFCL) và tiếng Việt (VMLU hoặc tương đương). Qwen3.5-4B có phải lựa chọn tốt không, có model nào rõ ràng tốt hơn không. Phải có số liệu, không phải cảm tính.
7. **Đánh giá với tập nhỏ:** paired bootstrap, power, cách tránh overfit dev khi lặp nhiều lần.
8. **Luật thi:** trích lại điều khoản về synthetic data, model ngoài, giới hạn tham số và độ trễ, để biết hướng nào hợp lệ.

**Đầu ra:** `research/lifemate/w-literature-v12.md` (≤ 6 trang, có bảng nguồn).

## 4. Báo cáo chung và đề xuất pipeline (Q và W cùng viết)

`research/lifemate/pipeline-v12-design.md` (≤ 6 trang), tiếng Việt, câu đầy đủ:

1. **Hệ thống hiện tại** (BEST MMR) và bản đồ mất điểm cập nhật.
2. **Giải thích có bằng chứng** vì sao tool filter, SFT pilot và ASR phụ không ăn.
3. **Pipeline đề xuất để phát triển tiếp:** sơ đồ các khối. Mỗi khối ghi: nhóm lỗi nó nhắm, nguồn chứng minh nó hiệu quả ở bài tương tự, rủi ro, chi phí đĩa/RAM/GPU.
   - **Ổn định trước:** đánh giá đáng tin, reproducible, một đường chạy duy nhất cho Mac, Kaggle và Docker.
   - **Nâng cấp sau:** các khối nâng điểm, xếp theo thứ tự.
4. **Recipe train đề xuất** (nếu có): dữ liệu (dùng R3/R4 thế nào), render, loss masking, LR/epoch, ước GPU-giờ. Kèm điều kiện để chạy và điều kiện để dừng.
5. **Kế hoạch thí nghiệm tối thiểu** cho người dùng duyệt, chỉ những thí nghiệm mà tài liệu không trả lời được. Mỗi thí nghiệm ghi: câu hỏi, vì sao tài liệu không đủ, chi phí ước tính (GPU-giờ, đĩa), tiêu chí giữ. Tối đa 6 thí nghiệm, xếp theo giá trị.
6. **Những gì đã biết là không nên làm nữa**, kèm bằng chứng.
7. **Đánh giá thẳng thắn** mức điểm có thể đạt trước 16/11 với pipeline đề xuất, kèm cơ sở.

Xong thì nhắn người dùng ≤ 12 dòng, kèm đường dẫn. **Sau đó dừng và chờ người dùng duyệt kế hoạch thí nghiệm.** Không tự chạy gì.

## 5. Luật giữ nguyên
- Không đổi BEST, không submission, không merge `main`, không force-push, không chi tiền, không nộp portal.
- Không dùng helper, subagent hay trình duyệt điều khiển bằng tay. Đọc web bằng công cụ có sẵn của Codex.
- Không ghi đường dẫn tuyệt đối. Trước commit có code (nếu viết script phân tích): unittest + Ruff.
