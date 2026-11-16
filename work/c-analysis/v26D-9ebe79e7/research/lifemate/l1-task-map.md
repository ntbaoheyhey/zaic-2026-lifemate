# L1 — LifeMate thuộc loại bài toán nào?

Ngày đọc: 04/11/2026. Bằng chứng: L-0002/L-0003 trong L-FINDINGS.jsonl.

LifeMate là **spoken, multi-step function calling có trạng thái**, với lịch sử hội thoại cố định và chỉ chấm yêu cầu cuối. ASR/SLU là các khối con; phân loại ý định hoặc sinh JSON đúng chưa đủ. Kit thực có **1.545 mẫu train**, không phải 1.600 chính xác (`data/VERSION`, v3.2.0); split train dùng học/few-shot là partition đã đóng băng, không dùng toàn bộ kit làm train.

```mermaid
flowchart LR
  A[Audio lượt cuối và history] --> B[ASR tiếng Việt]
  B --> C[LLM nhận context và schema tool được phép]
  C --> D[Kiểm schema rồi gọi ToolEnv]
  D -->|kết quả và ID thực| C
  D --> E[Actual calls và state hash]
  E --> F[State khớp rồi tính call F1]
```

`data/README.md` §2–3 quy định history đã áp dụng vào state khởi tạo, agent không đọc file state, chỉ dùng tool; một ToolEnv/mẫu, mọi call đã gọi đều được ghi kể cả bị từ chối. `data/train/zaic_tools/README.md` phân biệt sai schema (`ok:false`) với thực thi không hoàn tất (`ok:true, done:false`). `src/lifemate/evaluate.py` là **proxy**, không phải scorer chính thức: hash đúng là điều kiện cho gold không rỗng; matching một-một, argument exact hoặc fuzzy token-F1 >0,6. D phụ trách xác minh phép đo, L không tự coi proxy đã được BTC chứng thực.

| Nguồn đã đọc, tác giả/năm | Phần giống LifeMate | Khác biệt quyết định | Trích ngắn |
|---|---|---|---|
| [τ-bench](https://arxiv.org/abs/2406.12045), Yao, Shinn, Razavi, Narasimhan, 2024 | Thực thi API, state cuối và độ ổn định | Hội thoại user mô phỏng động, chính sách lĩnh vực; LifeMate có audio Việt và call F1 | “compares the database state at the end of a conversation with the annotated goal state” |
| [BFCL v3](https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html), Mao, Yan, Ji và cộng sự, Berkeley, 2024 | Nhiều bước, thiếu thông tin, phản hồi tool, state | Không đồng nhất benchmark text này với điểm audio Việt/30 giây | “verify the actual state of the API system” |
| [SLURP](https://aclanthology.org/2020.emnlp-main.588/), Bastianelli, Vanzo, Swietojanski, Rieser, 2020 | Giọng nói → ý định/thực thể; tách lỗi ASR/NLU | English SLU, không phải chuỗi write làm biến đổi app | “A new challenging dataset in English spanning 18 domains” |
| [STOP](https://arxiv.org/abs/2207.10643), Tomasello và cộng sự, Meta, 2022 | Audio → semantic parse; thử cascade với end-to-end và TTS | Parse không chứng minh thực thi nhiều bước đúng state | “Initial experimentation show end-to-end SLU models performing slightly worse than their cascaded counterparts” |
| [SpokenWOZ](https://spokenwoz.github.io/), Si, Ma, Gao và cộng sự, 2023 | Spoken TOD, ASR noise, tham chiếu qua lượt | JGA là đúng slot; LifeMate thêm actual calls và state của app | “203k turns, 5.7k dialogues and 249 hours audios” |

**Hệ quả thiết kế:** giữ history, schema runtime, tách quyết định `call / ask / finish`, thực thể lấy qua read hợp lệ, validate trước execute, và học quỹ đạo thay vì chỉ tên tool. Không dùng số BFCL, WER hoặc JGA làm dự báo điểm LifeMate. Không đưa dữ liệu của năm benchmark vào train.

**Đang xác minh:** trang luật BTC trả HTML shell qua HTTP/web reader; chưa đọc được điều khoản cho phép model lớn tạo dữ liệu. Theo prompt L, hướng teacher/TTS bên ngoài hiện là **chưa được phép**, không chạy. Ledger lưu cả lần truy cập thất bại để không biến kết quả search thành bằng chứng đã đọc.
