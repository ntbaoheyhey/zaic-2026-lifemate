# LifeMate v11 — Phiên P: đưa main thành BEST, retrieval few-shot, submission (triển khai sau deep research)

> Soạn ngày 05/11/2026 sau khi đọc `deep-research-v10.md`. Mở **chat Codex mới ở repo `zaic`**. Lưu prompt vào `research/lifemate/codex-v11-P.md`.
>
> **Bắt buộc:** làm theo `research/lifemate/CHONG-QUEN-CONTEXT.md`, dùng `P-NOW.md` và `P-FINDINGS.jsonl`. Đầu mỗi lượt đọc `INBOX-P.md`. Phân luồng theo `codex-v8.2-phan-luong.md`: Mac để sàng lọc, Kaggle để xác nhận. Quản lý đĩa theo `disk-policy.md`.
>
> Phiên song song: **R** (`.worktrees/train`, `codex-v11-R.md`) làm dự đoán tập tool và dữ liệu train mới. Giao nhận qua `outputs/handoff/candidates.json`.

## 0. Vai trò
P sở hữu BEST, đánh giá 152 dev-A trên Kaggle, submission, Docker. Đặt `user_paused=false`. Bật lại đúng một lịch A mỗi giờ, nội dung: "đọc `INBOX-P.md`, `P-NOW.md`, `CHONG-QUEN-CONTEXT.md`, rồi làm Bước kế tiếp theo `codex-v11-P.md`". Tắt lịch D. Không kết thúc lượt khi còn job đang chạy.

## 1. Bằng chứng nền (từ D/L, đã kiểm)
- **T4 audio 152:** BEST 22,73 → main E5 **27,40**. Delta +4,67, CI95 [−0,27; 10,18], timeout 10 → 3. Public của main E5 là **26,44**, so với BEST 22,59.
- **Mac gold:** BEST 32,25, main 31,47. Trên gold, FT chưa cho thấy tốt hơn.
- **BM25 few-shot** (thay E5 cố định): gold +8,50, audio Mac +7,65, CI95 [2,19; 13,49]. Nhưng false-empty trên audio tăng 17 → 32, nên chưa qua cổng.
- **Lỗi lớn nhất của main trên gold:**
  - sai tool: 42 mẫu;
  - sai argument: 32 mẫu, phản chứng +11,16;
  - thừa call: 18 mẫu, phản chứng +5,78.
- **Oracle tập tên tool:** 50,54. Thêm argument gold thì lên 70,51.

## 2. Việc theo thứ tự (ghi P-NOW và FINDINGS sau mỗi bước)

- [ ] **P1. Đưa main E5 thành BEST.**
  - Theo luật giữ v7 (delta ≥ +2, timeout không tăng, empty không giảm quá 2): main E5 đạt delta +4,67 và timeout giảm.
  - Kiểm guard empty trên đúng dữ liệu V2. Đạt thì cập nhật cả hai bản BEST. Ghi rõ CI95 dưới chạm 0 và public 26,44 phù hợp với dev-A.
  - Không đạt guard thì ghi lý do vào FINDINGS và giữ BEST cũ.
  - Merge `origin/codex/lifemate-train`, chạy unittest + Ruff, push.
- [ ] **P2. BM25 few-shot trên main, sửa vấn đề false-empty.** Sàng lọc trên Mac, so cặp với control **main E5** cùng nền (gold trước, audio sau). Mỗi biến thể chỉ đổi một yếu tố:
  1. BM25 thuần, trên main (D đã đo trên BEST gốc);
  2. BM25 + **đảm bảo tỉ lệ ví dụ có call**: trong k ví dụ, ít nhất k−1 ví dụ có call trừ khi mẫu gần nhất là gold-empty với điểm BM25 cao. Ngưỡng chọn trên **train-heldout**, không chọn trên dev-A;
  3. BM25 cộng 1 ví dụ cố định của E5.

  Cổng gửi lên Kaggle: delta > 0, cận dưới CI95 > −0,5, false-empty không tăng quá 2.
- [ ] **P3. Xác nhận trên Kaggle.** Gom control (BEST mới) và tối đa 3 biến thể vào một notebook, 152 dev-A audio. Giữ theo luật v7. Mỗi biến thể chỉ chạy tối đa 2 lần.
- [ ] **P4. Ứng viên của R** theo thứ tự trong `candidates.json`, đặc biệt **lọc schema theo tập tool dự đoán** (R1 của R). Quy trình: sàng lọc trên Mac (gold, rồi audio), sau đó gom lên Kaggle. Ứng viên nào đổi LLM thì R giao kèm `kaggle_source`.
- [ ] **P5. Submission và pipeline khi BEST đổi.**
  - notebook `notebooks/pipeline-0N/`, chạy public 634 trên Kaggle, chia 3 phần nếu cần;
  - `make_submission` và `validate` phải PASS;
  - báo người dùng ≤ 8 dòng;
  - tối đa 2 bản mỗi ngày.

  Docker: build khi BEST tăng ≥ +2 so với bản Docker gần nhất (pipeline-01, 22,73), **sau P1 là đã đủ điều kiện**. Mac giữ tối đa 1 file tar; tar đã lên Google Drive thì xoá bản local. Người dùng tự nộp.
- [ ] **P6. Kiểm cuối** (khoảng 13–15/11):
  - dev-B khi tăng ≥ +3 cùng nền (đã dùng 2/6);
  - validation tối đa 2 ứng viên;
  - đặt `final_candidate`;
  - build Docker cuối;
  - đo A30 nếu có quyền.

## 2b. Vừa làm vừa research (bắt buộc, chạy song song với các việc ở mục 2)

Người dùng muốn phiên vừa triển khai vừa tiếp tục nghiên cứu cách tối ưu. Quy tắc:

1. **Khi đang chờ** (job Kaggle hoặc Mac đang chạy, chờ khóa, chờ phiên kia), dùng thời gian đó để research. Không ngồi `sleep` suông. Mỗi lần chỉ làm một câu hỏi, giới hạn 45 phút.
2. **Câu hỏi research phải xuất phát từ số đo mới nhất.** Ví dụ: nhóm lỗi còn lớn nhất sau thí nghiệm vừa xong, vì sao một biến thể thua, hay kỹ thuật nào sửa đúng nhóm lỗi đó. Ghi câu hỏi vào `P-NOW.md` trước khi bắt đầu.
3. **Có nguồn thật** (luật chống bịa của v10-L): link, tác giả hoặc tổ chức, năm, trích ngắn. Không có nguồn thì ghi "chưa kiểm chứng". Ghi mọi truy vấn vào `research/lifemate/p-sources.jsonl`. Phát hiện ghi vào `P-FINDINGS.jsonl` với `status: hypothesis`.
4. **Biến research thành thí nghiệm:** mỗi ý tưởng có nguồn và gắn với một nhóm lỗi đã đo thì thêm vào cuối danh sách việc như một mục mới, có control và tiêu chí giữ, rồi chạy theo phân luồng v8.2: thử rẻ trên Mac hoặc CPU trước. Ý tưởng không gắn với lỗi đo được thì chỉ ghi lại, không chạy.
5. **Mỗi ngày lúc khoảng 22:00** (hoặc khi xong một việc lớn), cập nhật `research/lifemate/research-log-v11.md` (≤ 1 trang, P và R mỗi bên một mục): đã học được gì, nguồn, thí nghiệm sinh ra, kết quả, và bước tiếp theo nên là gì. Nhắn người dùng ≤ 6 dòng chỉ khi có kết quả giữ được hoặc một hướng mới đáng đổi kế hoạch.
6. **Không để research chặn việc chính.** Job xong thì quay lại việc ở mục 2 ngay. Research không được tự train full, không đổi BEST nếu chưa có số Kaggle.

## 3. Luật
- Không dùng dev-B, validation hay public để chọn. Không tuning theo public. Mọi lựa chọn ngưỡng và tham số làm trên train hoặc train-heldout.
- Không đưa nhãn lên Kaggle ngoài input + audio + environment. Một ToolEnv mỗi mẫu. LLM < 5B, tổng < 6B: **audit lại số tensor của gói deploy** (D và L đếm theo hai phạm vi khác nhau).
- Watchdog 30 giây.
- Kaggle claim theo v7.2, P giữ tối đa 3 tài khoản. Mọi thứ private, nhắc người dùng share cho group **"Zalo AI Challenge 2026"**.
- Mỗi run một dòng journal.
- Không merge `main`, force-push, chi tiền, nộp portal, dùng helper, subagent hay trình duyệt, ghi đường dẫn tuyệt đối. Trước commit có code: unittest + Ruff.
