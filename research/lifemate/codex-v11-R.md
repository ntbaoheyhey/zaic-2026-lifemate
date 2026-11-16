# LifeMate v11 — Phiên R: đánh vào lỗi lớn nhất (chọn tool, argument) và dữ liệu train mới

> Soạn ngày 05/11/2026, sau khi đọc `deep-research-v10.md`. Mở **chat Codex mới trong `zaic/.worktrees/train`**. Lưu prompt vào `research/lifemate/codex-v11-R.md`.
>
> **Bắt buộc:**
> - Làm theo `research/lifemate/CHONG-QUEN-CONTEXT.md`, dùng `R-NOW.md` và `R-FINDINGS.jsonl`.
> - Đầu mỗi lượt đọc `INBOX-R.md`.
> - Phân luồng theo v8.2, đĩa theo `disk-policy.md`.
>
> R **không** ghi BEST và không tạo submission. R giao ứng viên cho **P** qua `outputs/handoff/candidates.json`, kèm `needs`, số đo của R và `kaggle_source` nếu là model.

## 0. Vai trò
Đặt `user_paused=false`. Bật lại đúng một lịch R mỗi giờ, nội dung: "đọc `INBOX-R.md`, `R-NOW.md`, `CHONG-QUEN-CONTEXT.md`, rồi làm Bước kế tiếp theo `codex-v11-R.md`". Tắt lịch L. Không kết thúc lượt khi còn job.

## 1. Bằng chứng nền
- **Lỗi lớn nhất của main trên gold là chọn sai tool** (42/152 mẫu). Oracle tập tên tool (lọc schema chỉ còn đúng các tool cần dùng) đưa điểm từ 31,47 lên **50,54**, CI95 [13,16; 25,17].
- Thêm argument gold thì đạt 70,51. Argument sai ở 32 mẫu, phản chứng cho +11,16.
- Main trả rỗng 146 lượt ngay cả khi đã được chỉ tên call kế tiếp. Nghĩa là model thiếu khả năng tự đề xuất call, không phải lỗi cú pháp.
- BoN không gợi ý trên train12×5 gần như không tăng. BM25 few-shot có tín hiệu tốt (P làm).
- Luật BTC cho phép dữ liệu synthetic khi phát triển, nhưng cấm model hay dịch vụ ngoài lúc inference (L-0006, xem lại trích dẫn).

## 2. Việc theo thứ tự (ghi R-NOW và FINDINGS sau mỗi bước)

- [ ] **R1. Dự đoán tập tool rồi lọc schema.** Đây là hướng có trần cao nhất mà giá rẻ.
  1. Dùng **CPU**, xây bộ dự đoán tập tool từ transcript, history và environment. Thử ba cách:
     - (a) kNN/BM25 trên train: hợp các tool của k mẫu gần nhất;
     - (b) phân loại multi-label nhẹ (TF-IDF + logistic) học trên train;
     - (c) hợp của (a) và (b).

     Thêm luôn các tool đọc thường đi kèm theo thống kê train.
  2. Đo **recall@k** của tập tool và kích thước tập trung bình trên train-heldout (chọn k ở đây), rồi báo cáo trên dev-A gold và dev-A ASR.
     - Mục tiêu: recall ≥ 95% với tập ≤ 1/3 catalog.
     - Recall thấp thì dừng hướng này và ghi lại bằng chứng.
  3. Viết cờ `--tool-filter knn|clf` (mặc định tắt) để lọc schema trong prompt. Luôn giữ thêm các tool "an toàn" như hỏi lại hoặc kết thúc, nếu có.
  4. Sàng lọc trên Mac với main, giữ khóa Mac chung với P:
     - chạy gold 152 rồi audio 152, so cặp với control main E5;
     - kết hợp với BM25 nếu P đã giữ BM25.

     Giao cho P khi delta > 0 và cận dưới CI95 > −0,5.
- [ ] **R2. Grounding argument (nhắm vào 32 mẫu sai argument).**
  1. Đo trên train-heldout và dev-A gold: tỉ lệ argument sai thuộc loại **ID hoặc giá trị có trong observation hay environment nhưng model chép sai hoặc bịa**, so với loại **cần suy luận**.
  2. Nếu loại "chép sai/bịa" chiếm phần lớn: thêm bước kiểm nguồn argument. Giá trị ID không có trong input, history hay observation thì cho LLM sinh lại một lần với gợi ý danh sách ID hợp lệ. Bước này phải chạy trong ToolEnv thật, không dùng nhãn.
  3. Sàng lọc trên Mac, giao `agent-flag`.
- [ ] **R3. Dữ liệu train mới bằng "gợi ý rồi bỏ gợi ý" (STaR rationalization, có nguồn trong L2).**
  1. Trên **train** (không heldout), chạy main ở chế độ **có gợi ý tập tool đúng**. Nhãn train được phép dùng cho việc tạo dữ liệu train. Lấy N = 2–4 quỹ đạo mỗi mẫu.
  2. Chấm bằng scorer với gold của train. Giữ quỹ đạo đạt điểm tối đa, replay được trong ToolEnv và hash khớp. Rồi **xoá gợi ý khỏi prompt** để tạo mẫu SFT.
  3. Pilot trước: 64 mẫu × 4 rollout. Báo tỉ lệ quỹ đạo đúng mới, nghĩa là đúng ở những mẫu greedy không gợi ý đang sai. Tỉ lệ ≥ 15% thì mới mở rộng lên toàn bộ train, chạy trên Kaggle, chia nhiều tài khoản.
- [ ] **R4. Tăng dữ liệu theo kiểu đổi thực thể (an toàn, không cần model ngoài).** Từ các quỹ đạo gold của train:
  - đổi tên thực thể, số, thời gian một cách nhất quán giữa câu nói, environment và argument;
  - kiểm bằng replay trong ToolEnv (hash phải hợp lệ);
  - tạo khoảng 3–5 lần dữ liệu.

  Nếu cần audio, ghi rõ chưa làm TTS. Dùng cho SFT text-only. Đoạn ASR-mix dùng transcript ASR thật của train.
- [ ] **R5. SFT vòng 2 (pilot ≤ 2 GPU-giờ).**
  - Dữ liệu: main data + R3 + R4, render đúng prompt inference (BM25 hoặc tool-filter nếu P/R1 đã giữ), cân bằng tỉ lệ mẫu empty theo train.
  - LoRA ngắn từ checkpoint main. Chọn checkpoint bằng **điểm agent trên train-heldout150**, không dùng loss.
  - Pilot thắng main trên train-heldout (cận dưới CI95 > 0) thì gộp, export FP16 trên Kaggle, rồi giao P.
  - **Chỉ train đầy đủ khi người dùng nhắn đúng "train full".** Đến lúc đó, ghi đề xuất vào INBOX-P để P báo người dùng.
- [ ] **R6. ASR** (ưu tiên thấp hơn, làm khi Mac rảnh). Đo phần audio còn mất trên main: 23,86 audio so với 31,47 gold trên Mac. Thử n-best (2–3 giả thuyết đưa vào LLM) hoặc context tên riêng giới hạn. Mỗi thử nghiệm sàng lọc bằng điểm agent, không chỉ CER.

## 2b. Vừa làm vừa research (bắt buộc, chạy song song với các việc ở mục 2)

Người dùng muốn phiên vừa triển khai vừa tiếp tục nghiên cứu cách tối ưu. Quy tắc:

1. **Khi đang chờ** (job Kaggle hoặc Mac đang chạy, chờ khóa, chờ phiên kia), dùng thời gian đó để research. Không ngồi `sleep` suông. Mỗi lần chỉ làm một câu hỏi, giới hạn 45 phút.
2. **Câu hỏi research phải xuất phát từ số đo mới nhất.** Ví dụ: nhóm lỗi còn lớn nhất sau thí nghiệm vừa xong, vì sao một biến thể thua, hay kỹ thuật nào sửa đúng nhóm lỗi đó. Ghi câu hỏi vào `R-NOW.md` trước khi bắt đầu.
3. **Có nguồn thật** (luật chống bịa của v10-L): link, tác giả hoặc tổ chức, năm, trích ngắn. Không có nguồn thì ghi "chưa kiểm chứng". Ghi mọi truy vấn vào `research/lifemate/r-sources.jsonl`. Phát hiện ghi vào `R-FINDINGS.jsonl` với `status: hypothesis`.
4. **Biến research thành thí nghiệm:** mỗi ý tưởng có nguồn và gắn với một nhóm lỗi đã đo thì thêm vào cuối danh sách việc như một mục mới, có control và tiêu chí giữ, rồi chạy theo phân luồng v8.2: thử rẻ trên Mac hoặc CPU trước. Ý tưởng không gắn với lỗi đo được thì chỉ ghi lại, không chạy.
5. **Mỗi ngày lúc khoảng 22:00** (hoặc khi xong một việc lớn), cập nhật `research/lifemate/research-log-v11.md` (≤ 1 trang, P và R mỗi bên một mục): đã học được gì, nguồn, thí nghiệm sinh ra, kết quả, và bước tiếp theo nên là gì. Nhắn người dùng ≤ 6 dòng chỉ khi có kết quả giữ được hoặc một hướng mới đáng đổi kế hoạch.
6. **Không để research chặn việc chính.** Job xong thì quay lại việc ở mục 2 ngay. Research không được tự train full, không đổi BEST nếu chưa có số Kaggle.

## 3. Luật
- Train, few-shot, ngưỡng và chọn checkpoint chỉ dùng partition train và train-heldout. Dev-A chỉ để báo cáo và sàng lọc theo cổng, **không chọn tham số trên dev-A**.
- Không dùng dev-B, validation hay public.
- Model ngoài chỉ được dùng để tạo dữ liệu nếu luật cho phép (trích lại điều khoản). Không dùng lúc inference.
- Data tiếng Việt. LLM < 5B, tổng < 6B.
- Kaggle claim theo v7.2, R giữ tối đa 4 tài khoản. Mọi thứ private, nhắc người dùng share cho group **"Zalo AI Challenge 2026"**.
- Mỗi run một dòng journal.
- Không ghi BEST, không làm submission, không merge `main`, không force-push, không chi tiền, không nộp portal, không dùng helper, subagent hay trình duyệt, không ghi đường dẫn tuyệt đối.
- Trước commit có code: unittest + Ruff.
