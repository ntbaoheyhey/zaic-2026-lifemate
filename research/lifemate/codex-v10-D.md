# LifeMate v10 — Phiên D: chẩn đoán có bằng chứng (vì sao điểm thấp, hệ thống đang thật sự làm gì)

> Soạn ngày 04/11/2026 lúc 23:25 VN. Dán vào **chat Codex mới ở repo chính `zaic`**, sau khi P, R và S đã dừng. Lưu vào `research/lifemate/codex-v10-D.md`. Chạy song song với **Phiên L** (nghiên cứu tài liệu và pipeline, `codex-v10-L.md`). Hai phiên trao đổi qua `outputs/handoff/research-v10.json`, ghi atomic. D đo, L tìm kỹ thuật từ nguồn thật.
>
> **Bắt buộc theo `research/lifemate/CHONG-QUEN-CONTEXT.md`:** dùng `D-NOW.md` và `D-FINDINGS.jsonl`; sau autocompact phải đọc lại file, không làm theo trí nhớ.

## 0. Bối cảnh và luật chứng minh

| Cấu hình | Điểm |
|---|---|
| public pipeline-01 (LLM gốc) | 22,59 |
| public LLM main FT (E5) | **26,44** (9 timeout, 85/634 zero-call) |
| dev-A Kaggle BEST (audio) | 22,73 |
| dev-A Mac **gold transcript** | **32,25** |

**Ngay cả khi ASR hoàn hảo, agent hiện tại cũng chỉ đạt khoảng 32.** Đây là giả thuyết số 1, chưa phải sự thật. Người dùng muốn trên 90.

Luật chứng minh:
1. Mỗi kết luận phải có số liệu, file nguồn (đường dẫn tương đối) và lệnh tái tạo. Thiếu thì ghi là "giả thuyết".
2. Mỗi nguyên nhân phải có **thí nghiệm phản chứng**: sửa đúng nguyên nhân đó (bằng oracle hoặc bằng tay trên các mẫu bị ảnh hưởng), đo điểm tăng. Mức tăng đó là trần lợi ích.
3. Cùng tập, cùng scorer. Chẩn đoán trên dev-A (gold và audio, 152 mẫu) và train-heldout. Không dùng dev-B, validation hay public. Không đọc prediction public.
4. Báo cáo cả kết quả phủ định.

## 1. Dừng an toàn và nhớ trạng thái
1. Ghi "D/L tiếp quản 04/11 23:25" vào `INBOX-P.md` và `INBOX-R.md`. Tắt lịch A và R nếu còn bật. Tạo đúng một lịch D mỗi giờ, nội dung: "đọc `research/lifemate/D-NOW.md` và `CHONG-QUEN-CONTEXT.md`, rồi làm Bước kế tiếp theo `codex-v10-D.md`".
2. **Không huỷ job Kaggle.** Job P V2 `v9-p-main-pair-a152-03` trên acc2 (main E5 so với few-shot 0 trên 152 audio) là dữ liệu quan trọng: theo dõi tới khi xong, tải output nhẹ, chấm bằng `scripts/score_paired_main_audio.py`. Các claim `unknown` trên acc5/7/8: kiểm status, job đã kết thúc thì đổi sang `done`.
3. Tạo `D-NOW.md` và `D-FINDINGS.jsonl`.

## 2. Các bước

### D0. Hệ thống đang THẬT SỰ làm gì (đọc code và trace, không suy đoán)
1. Đọc code thật của đường BEST và đường main FT, từ input đến `submission.jsonl`:
   - ASR: model, tiền xử lý, decode;
   - xây prompt: system, tool schema, few-shot E5, cách hiện environment;
   - controller C1: vòng lặp, max_steps, max_tokens, parse tool call, L3, L5;
   - ToolEnv, state hash, watchdog.
2. In **trace đầy đủ** của 3 mẫu dev-A: một mẫu đúng, một mẫu sai argument, một mẫu empty sai. Mỗi trace gồm transcript ASR, prompt thật (đếm token), từng lượt sinh, call đã parse, kết quả tool, output, điểm.
3. Viết `research/lifemate/d0-system-walkthrough.md` (≤ 2 trang, có sơ đồ), tiếng Việt, dễ hiểu cho người không đọc code. Chỉ ra những chỗ code khác với các prompt cũ mô tả.

### D1. Kiểm tính đúng của phép đo
- So `src/lifemate/evaluate.py` với mô tả chấm chính thức (tài liệu BTC trong `docs/`) theo từng điều kiện. Mỗi điều kiện có test.
- **Replay gold** trên toàn bộ train và dev-A: phải đạt 100 điểm và state hash khớp. Liệt kê mọi mẫu không khớp kèm nguyên nhân.
- Đối chiếu dev-A Kaggle với public cho cùng cấu hình: BEST 22,73 so với 22,59; main E5 lấy từ V2, so với 26,44.
- Đầu ra: `d1-measurement.md`.

### D2. Thang trần (oracle ladder), 152 dev-A, mỗi bậc đổi một yếu tố

| Bậc | Đầu vào | LLM |
|---|---|---|
| 1 | audio | BEST |
| 2 | gold | BEST |
| 3 | audio | main FT (V2) |
| 4 | gold | main FT |
| 5 | gold | oracle tên tool |
| 6 | gold | oracle thứ tự + tên call, LLM điền argument |
| 7 | gold | oracle argument |
| 8 | gold | oracle dừng đúng lúc |

Oracle chỉ dùng để chẩn đoán, không đưa vào pipeline. Đầu ra: `d2-oracle-ladder.md`, gồm thác nước điểm mất do ASR, chọn tool, argument, số bước hoặc điểm dừng, timeout, empty.

### D3. Phân loại lỗi, gán nhãn từng mẫu sai
1. Trên dev-A gold (bậc 2 và bậc 4) và 150 train-heldout, mỗi mẫu sai gán **một** nhóm chính, có trích call dự đoán và call gold. Các nhóm:
   - empty sai;
   - thừa call;
   - sai tên tool;
   - thiếu call đọc;
   - sai argument (thực thể, số, đơn vị, thời gian, enum, chuẩn hoá);
   - sai thứ tự hoặc state;
   - hiểu sai ý định;
   - cần hỏi lại;
   - lỗi env hoặc scorer.
2. Viết luật tự động nếu có thể. Kiểm tay 30 mẫu ngẫu nhiên để ước độ chính xác của luật.
3. **3 nhóm lớn nhất**: làm thí nghiệm phản chứng, ghi mức điểm tăng.
4. **Mẫu empty.** Main cho 85/634 mẫu zero-call trên public. Trên train-heldout, E5 có 46 mẫu empty (44 false-empty), few-shot 0 có 56 (52 false-empty). Tìm vì sao model trả lời bằng văn bản thay vì gọi tool: do prompt, template, stop token hay dữ liệu train. Chứng minh bằng ablation.
5. Đầu ra: `d3-error-taxonomy.md` và `d3-labels.jsonl`. Ghi tóm tắt 3 nhóm lỗi lớn nhất vào `research-v10.json` để L tìm kỹ thuật đúng chỗ.

### D4. Dữ liệu và độ khó
- Thống kê train/dev: phân bố tool, số call mỗi mẫu, tỉ lệ gold rỗng, độ dài, loại thực thể, % mẫu dev-A trùng template ý định với train.
- **Baseline không cần LLM:** truy xuất mẫu train gần nhất (BM25/embedding trên transcript), chuyển call của mẫu đó sang argument của mẫu mới, chấm trên dev-A gold.
- Đọc đặc tả tool và environment, tìm các quy ước ngầm: ngày, tiền, đơn vị, tên.
- Đầu ra: `d4-data.md`.

### D5. Thí nghiệm xác nhận
Chọn tối đa 4 giả thuyết có trần lợi ích lớn nhất từ D2–D3, cộng các kỹ thuật L đề xuất có gắn với nhóm lỗi đã đo. Mỗi giả thuyết một thí nghiệm nhỏ có control, theo v8.2: Mac MLX để sàng lọc, Kaggle để xác nhận. Chạy 152 gold rồi audio, so cặp có CI95. Kết luận một trong ba: giữ / loại / chưa đủ bằng chứng.

### D6. Báo cáo chung với L
Viết `research/lifemate/deep-research-v10.md` (≤ 5 trang). D viết phần chẩn đoán, L viết phần kỹ thuật và pipeline. Nội dung:
1. Hệ thống đang thật sự làm gì (tóm tắt D0, có sơ đồ).
2. 10 dòng tóm tắt các lỗi chính, kèm bằng chứng.
3. Thác nước điểm, 5 nhóm lỗi lớn nhất với % mẫu và trần lợi ích của từng nhóm.
4. Những gì đã bác bỏ.
5. Pipeline đề xuất (từ L), mỗi khối gắn với nhóm lỗi nó sửa và có nguồn.
6. Kế hoạch đến 16/11: mỗi bước gồm thí nghiệm, tiêu chí giữ, GPU-giờ, ngày. Xếp theo (điểm tăng × độ chắc) / chi phí.
7. Đánh giá thẳng thắn mục tiêu 90 dựa trên trần đo được.

Nhắn người dùng ≤ 12 dòng kèm đường dẫn. **Sau đó dừng, chờ người dùng chọn hướng.** Không train full, không đổi BEST.

## 3. Luật
- **Dữ liệu và model:** train và few-shot chỉ lấy từ partition train. Không đưa nhãn lên Kaggle ngoài input + audio + environment. Một ToolEnv mỗi mẫu. LLM < 5B, tổng < 6B.
- **Mac / Kaggle:** theo v8.2. Mac chạy một job model tại một thời điểm, khóa `outputs/handoff/mac-model.lockdir` dùng chung với L. Kaggle claim theo v7.2, D giữ tối đa 4 tài khoản. Mọi thứ private, nhắc người dùng share cho group **"Zalo AI Challenge 2026"**.
- **Đĩa:** theo `research/lifemate/disk-policy.md`.
- **Ghi chép:** mỗi run một dòng `research/lifemate/experiments-d.jsonl`.
- **Không làm:** merge `main`, force-push, chi tiền, nộp portal, dùng helper, subagent hay trình duyệt, ghi đường dẫn tuyệt đối. Trước commit có code: unittest + Ruff.
