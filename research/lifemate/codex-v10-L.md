# LifeMate v10 — Phiên L: nghiên cứu tài liệu và thiết kế pipeline (có nguồn thật, không bịa)

> Soạn ngày 04/11/2026 lúc 23:25 VN. Dán vào **chat Codex mới mở trong `zaic/.worktrees/train`** (nhánh `codex/lifemate-train`), sau khi R đã dừng. Lưu prompt vào `research/lifemate/codex-v10-L.md`. Chạy song song với **Phiên D** (chẩn đoán, repo chính). Hai phiên trao đổi qua `outputs/handoff/research-v10.json` (ghi atomic).
>
> **Bắt buộc theo `research/lifemate/CHONG-QUEN-CONTEXT.md`:** dùng `L-NOW.md` và `L-FINDINGS.jsonl`; sau khi autocompact phải đọc lại các file này, không làm theo trí nhớ.

## 0. Mục tiêu
- Người dùng muốn trên 90 điểm.
- Hiện tại: public 26,44 (LLM main FT). Riêng dev-A dùng gold transcript cũng chỉ khoảng 32. Nghĩa là phần agent/LLM đang mất phần lớn điểm, không chỉ do ASR.

Nhiệm vụ của L:
1. **Nghiên cứu thật** các kỹ thuật và pipeline đã được chứng minh cho bài toán giọng nói tiếng Việt → tool call.
2. **Đề xuất pipeline mới**, trong đó mỗi khối gắn với một nhóm lỗi mà D đo được.
3. Chạy thử nhỏ những ý tưởng rẻ nhất.

## 1. Luật chống bịa (bắt buộc)
1. Mọi khẳng định về paper, model hay benchmark phải có: **link nguồn, tác giả hoặc tổ chức, năm, và trích nguyên văn ngắn (≤ 2 câu)** chứa con số được dẫn. Đọc nguồn bằng công cụ web hoặc tài liệu có sẵn trong Codex.
2. Không truy cập được nguồn thì ghi **"chưa kiểm chứng"** và không dùng làm căn cứ chính.
3. Không viết tên model, số liệu hay link từ trí nhớ mà không ghi rõ "theo trí nhớ, chưa kiểm".
4. Với mỗi model đề xuất: kiểm **ngày phát hành trước 26/10/2026**, license và số tham số **từ model card thật**. Tổng tham số < 6B.
5. Ghi mọi truy vấn tìm kiếm vào `research/lifemate/l-sources.jsonl` (query, url, ngày truy cập, đã đọc chưa).

## 2. Dừng an toàn và nhớ trạng thái
- Ghi "L tiếp quản 04/11 23:25" vào `INBOX-R.md`.
- Tạo `L-NOW.md` và `L-FINDINGS.jsonl`.
- Tạo đúng một lịch L mỗi giờ (nội dung: đọc `L-NOW.md` và `CHONG-QUEN-CONTEXT.md`, rồi làm Bước kế tiếp theo `codex-v10-L.md`).
- Không huỷ hay sửa job Kaggle nào.

## 3. Các bước

### L1. Hiểu bài toán (song song với D0)
- Đọc đặc tả cuộc thi trong `docs/`, định dạng input, tool và environment, cách chấm.
- Xác định bài này thuộc loại nào trong tài liệu nghiên cứu: spoken task-oriented dialogue, SLU, hay function calling nhiều bước có trạng thái.
- Đối chiếu với τ-bench, BFCL multi-turn, SLURP, STOP, SpokenWOZ. Mỗi so sánh phải có nguồn.

### L2. Khảo sát kỹ thuật (mỗi mục có nguồn)
Ưu tiên những nhóm gắn với lỗi D báo trong `research-v10.json`. Khi D chưa báo thì đi theo thứ tự dưới đây:
1. **Function calling cho model nhỏ**: dữ liệu, template, cách train của các model nhỏ đứng đầu BFCL (ví dụ họ xLAM, Hammer, ToolACE, Qwen tool use). Tìm hiểu vì sao model nhỏ hay trả lời bằng văn bản thay vì gọi tool.
2. **Train theo phần thưởng của scorer**: rejection sampling/RFT/STaR, DPO trên cặp quỹ đạo, RL kiểu GRPO. Ghi chi phí trên T4×2 với quota 30 giờ GPU/tuần/tài khoản.
3. **Constrained/grammar decoding** theo JSON schema (outlines, xgrammar, lm-format-enforcer): có hỗ trợ Qwen3.5 + transformers trên T4 không, độ trễ tăng bao nhiêu.
4. **Few-shot động** theo truy xuất ý định.
5. **Lỗi ASR**: n-best/lattice → LLM, LLM sửa lỗi ASR, hotword biasing, ASR tiếng Việt tốt nhất dưới 1B (WER phải có nguồn).
6. **End-to-end audio-LLM** dưới 6B có hỗ trợ tiếng Việt và tool call. Kiểm license, ngày phát hành, WER tiếng Việt.
7. **Tăng dữ liệu** cho 1.600 mẫu: đổi thực thể, paraphrase, TTS tiếng Việt, sinh quỹ đạo bằng model lớn hơn. **Kiểm luật thi** về việc dùng model ngoài để tạo dữ liệu, trích nguyên văn điều khoản. Không rõ thì coi là "chưa được phép".
8. **Lời giải top** của các cuộc thi tương tự (Zalo AI các năm trước, DSTC speech-aware, các cuộc thi tool calling), chỉ khi có nguồn.

Đầu ra `research/lifemate/l2-literature.md`. Mỗi kỹ thuật ghi: nguồn, mức tăng đã báo cáo, điều kiện áp dụng, có hợp luật không, chi phí, và **nhóm lỗi nào của D nó sửa**.

### L3. Thiết kế pipeline đề xuất
- Đưa ra 2–3 phương án, ví dụ:
  - (a) pipeline hiện tại cộng các chỗ sửa;
  - (b) ASR → few-shot truy xuất → LLM sinh có ràng buộc → kiểm tra/sửa theo environment;
  - (c) audio-LLM end-to-end.
- Với mỗi phương án ghi: các khối, model và tham số (tổng < 6B), ước tính độ trễ trên A30 kèm cách ước, rủi ro, nhóm lỗi nó giải quyết và chiếm bao nhiêu % điểm (theo D2/D3).
- Chọn một phương án chính và một phương án dự phòng, giải thích bằng số.
- Đầu ra: `research/lifemate/l3-pipeline.md`, có sơ đồ.

### L4. Thử nhanh (≤ 1 giờ mỗi việc, có control)
- Few-shot động trên Mac: chạy gold 152, so với control Mac 32,25.
- Smoke constrained decoding.
- **Best-of-N trên train**: sinh N mẫu, chọn bằng scorer, đo trần. Đây là bằng chứng cho hướng RFT.

Dùng khóa Mac chung với D. Ghi kết quả vào `research-v10.json`.

### L5. Báo cáo chung
- L viết phần **pipeline đề xuất** và **kế hoạch kỹ thuật** trong `research/lifemate/deep-research-v10.md`. D viết phần chẩn đoán.
- Xong thì ghi `"L_done": true` vào `research-v10.json`.
- Dừng, chờ người dùng chọn hướng. Không train full.

## 4. Luật
- **Dữ liệu và model:** chỉ dùng data train để train và làm few-shot. Không dùng dev-B, validation hay public. Data và test đều tiếng Việt. Model mới phải phát hành trước 26/10/2026, license phù hợp. LLM < 5B, tổng < 6B.
- **Mac / Kaggle:** theo v8.2. Mac chỉ chạy một job model tại một thời điểm. Kaggle claim theo v7.2, L giữ tối đa 3 tài khoản. Mọi thứ để private, nhắc người dùng share cho group **"Zalo AI Challenge 2026"**.
- **Đĩa:** theo `disk-policy.md`. Không tải model lớn về Mac khi chưa có số đo cần dùng đến nó.
- **Ghi chép:** mỗi run một dòng `research/lifemate/experiments-l.jsonl`.
- **Không làm:** ghi BEST, tạo submission, merge `main`, force-push, chi tiền, nộp portal, dùng helper hoặc subagent, ghi đường dẫn tuyệt đối. Trước mỗi commit có code: chạy unittest + Ruff.
