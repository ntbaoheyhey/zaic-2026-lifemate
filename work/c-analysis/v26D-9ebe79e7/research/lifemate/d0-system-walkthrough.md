# D0 — Hệ thống thực sự làm gì

Đối tượng: BEST C1+L3+E5+L5+ASR2 và main checkpoint-000200; đọc code hiện hành và đối chiếu trace đã chạy. Không dùng prediction public. Các số dưới đây là bằng chứng D-002–D-006 trong `D-FINDINGS.jsonl`.

```mermaid
flowchart LR
 A[Audio yêu cầu và history] --> B[ASR2: từng đoạn tiếng Việt]
 B --> C[Context + history + yêu cầu cuối]
 G[Gold transcript: chỉ chẩn đoán] --> C
 C --> D[System + schema tool được cài + E5]
 D --> E[Qwen3.5-4B: tối đa 256 token/lượt]
 E --> F[Parse XML và kiểm schema, ID, call lặp]
 F --> H[Một ToolEnv: thực thi và ghi actual calls]
 H -->|Kết quả tool| D
 E -->|Văn bản không có call| I[Dừng]
 H --> I
 I --> J[tool_calls thực tế + state_hash]
```

**Nghe.** ASR2 là Qwen3-ASR-0.6B đã fine-tune, checkpoint-792. Mac dùng MLX 8-bit, Kaggle dùng FP16. CUDA đọc WAV mono PCM16 16 kHz, chia số nguyên cho 32768; processor tạo prompt audio, gắn `language Vietnamese<asr_text>`, greedy, tối đa 256 token. History của người dùng cũng được ASR; không thay bằng transcript gold khi lỗi. BEST không bật context lấy từ environment, hotword hay hậu xử lý. Nguồn: `src/lifemate/asr.py`, `pipeline.py`, `outputs/BEST.json`.

**Nhìn thấy gì.** Agent nhận thời gian, múi giờ, location/profile, danh sách app/tool được cài, hội thoại trước và transcript yêu cầu cuối. Không nhận label/final_state. Với đường BEST/main đang đo, toàn bộ dữ liệu app không được đưa thẳng vào prompt: phải gọi read tool để biết. History được đánh dấu “đã áp dụng”; các action cũ không chạy lại. Các cờ dùng `get_state()` để bổ sung ASR context hoặc sửa argument đều tắt. Nguồn: `data.make_input`, `native_agent.build_messages`, `pipeline.run_sample`.

**Prompt.** System yêu cầu giữ đúng số, ngày, phủ định; dùng ID có căn cứ; hỏi thông tin bắt buộc còn thiếu; không thêm optional argument. Schema gồm description, parameters và returns của tool được phép, cộng `sys.ask_missing_info`. Template gốc Qwen xuất `<tool_call><function=...><parameter=...>`. Thinking tắt, greedy, context 16.384 token. Main FT dùng cùng controller/template; chỉ đổi checkpoint, và nhánh FS0 bỏ E5.

**E5 không phải “5 ví dụ gần nghĩa”.** Bank bị khóa vào partition train; chọn tối đa 3 ví dụ theo app giao nhau, số app thừa, độ dài và ID, không tìm theo nghĩa yêu cầu. Phải có ít nhất 2 ví dụ vừa ngân sách 2.048 token tăng thêm, nếu không thì không chèn ví dụ nào. Việc vừa context được kiểm lại mỗi lượt. Nguồn: `src/lifemate/fewshot.py: candidates/complete`.

**Điều khiển C1/L3/L5.** Mỗi mẫu tối đa 10 lượt sinh và 10 call. Một lần sinh có thể chứa nhiều write độc lập. Read, lỗi hoặc `done=false` tạo điểm dừng để model đọc kết quả trước khi tiếp tục. Call phải qua parse, schema, tool được cài và kiểm nguồn ID. L3 chặn call trùng tên và JSON argument đã thực thi. L5 không mở lượt sinh mới khi còn dưới 3 giây; đây không phải hard timeout 27 giây. `sys.ask_missing_info` dừng ngay ở cấu hình hiện tại. Văn bản hoàn chỉnh không chứa tool-call được xem là kết thúc, dù yêu cầu chưa làm; chỉ văn bản bị cắt vì hết token mới bị từ chối. Nguồn: `src/lifemate/native_agent.py`.

**Kết quả và thời gian.** Output lấy từ `env.get_tool_calls()` và `env.get_state_hash()`, không lấy nguyên proposal của model. Kaggle dùng watchdog 30 giây, lưu actual calls/state khi worker bị ngắt. Control Mac chẩn đoán dùng 60 giây và deadline hợp tác; không phải phép đo latency grader A30. Model load tách khỏi từng mẫu. Nguồn: `scripts/submission_runtime.py`, `submission_entrypoint.py`.

**Ba trace đầy đủ.** `outputs/v10-d/d0-full-traces.json` chứa ASR, gold transcript để đối chiếu, prompt render đủ, token từng lượt, output model, parsed calls, kết quả tool, actual output, điểm và timing gốc cho `train_1730` (đúng), `train_0087` (sai argument), `train_0677` (false-empty). Đây là tái tạo prompt bằng generation đã ghi, không giả là một lần inference mới; tất cả token/call/hash đã kiểm khớp. Dữ liệu chi tiết giữ local, không commit.

Tái tạo: `.venv-full/bin/python scripts/diagnostic_trace_v10.py --root "$LIFEMATE_DATA_ROOT" --output outputs/v10-d/d0-traces-recheck.json`. Không dùng các mô tả baseline JSON cũ thay cho đường native XML thực tế.
