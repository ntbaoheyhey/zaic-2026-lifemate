# Ngày đầu tiên: chạy baseline và đọc lỗi

Mục tiêu là có một vòng **input → agent → tool → prediction → đánh giá** hoạt động. Đây là baseline phát triển trên train, chưa phải Docker hoàn chỉnh nộp BTC.

## Đã có trong code

- `lifemate split`: chia train/dev/validation cố định, giữ các transcript cuối trùng nhau trong cùng partition.
- `lifemate infer`: agent dùng context/history/schema động; mỗi mẫu đúng một ToolEnv; không đọc state trực tiếp.
- Backend MLX cho Mac và Transformers cho CUDA.
- `lifemate evaluate`: replay prediction trên train, kiểm hash/state và chấm **proxy** tool F1.
- Trace từng bước, config chạy, deadline, lỗi schema và output ghi tăng dần.
- Unit tests dùng dữ liệu tự tạo; GitHub Actions không cần bộ dữ liệu thi/GPU.

Hướng dẫn này dành cho baseline transcript v0.1. Bản v0.2 đã bổ sung [ASR tích hợp](audio-pipeline.md). Chưa có training/LoRA, official scorer, Docker nộp bài và benchmark A30. Transcript gold chỉ dùng cho train diagnostic; CUDA chưa được xác minh trên GPU NVIDIA trong lượt phát triển này.

Code trên branch có các controller thử nghiệm xử lý history và nhiều đề xuất tool call. Mặc định vẫn là baseline vì các bản mới chưa tăng điểm audio. Xem [cách chọn controller](audio-pipeline.md#chọn-controller); các báo cáo smoke/v0.2 giữ nguyên để đối chiếu lịch sử.

[Kết quả smoke run đầu tiên](baseline-smoke-2026-11-01.md) ghi cả thành công vận hành lẫn điểm số còn thấp; không dùng việc tests qua hoặc model trả `done` thay cho chất lượng giải nhiệm vụ.

## 1. Cài trên Mac

Trong thư mục repository, dùng Python 3.11. Trên máy Bảo đã có `.venv`; không cần tạo lại.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements/mac-tested.txt
.venv/bin/python -m pip install -e .
export LIFEMATE_DATA_ROOT="/absolute/path/to/train+public_test"
```

Thay đường dẫn bằng thư mục dữ liệu trên máy bạn. Các phiên bản trong `mac-tested.txt` được kiểm tra trên Apple Silicon với Python 3.11; MLX còn yêu cầu macOS phù hợp với wheel hiện hành. Nếu dùng máy khác, `pip install -e '.[mac]'` cài bộ dependency Mac cơ bản, nhưng cần ghi lại phiên bản thực tế.

## 2. Tạo split một lần

```bash
.venv/bin/lifemate split --output outputs/splits.json
```

Với dataset v3.2.0 và seed mặc định 2026: **1.081 train / 232 dev / 232 validation**. Manifest lưu SHA256 của file train; CLI từ chối dùng manifest nếu dữ liệu đổi. Đây là split phân tầng theo loại câu/history/số call, **chưa phải** holdout app hoặc speaker độc lập.

Dùng train để SFT/few-shot, dev để tìm lỗi và chọn cấu hình. Giữ validation cho lần kiểm tra sau khi chốt thiết kế. Không đọc kết quả validation rồi tiếp tục gọi đó là đánh giá độc lập.

## 3. Tải model một lần

```bash
.venv/bin/python scripts/download_mac_model.py
```

Tải checkpoint Qwen3-4B-Instruct-2507 MLX 4-bit với revision cố định; cần mạng ở bước tải. Weights nằm trong `models/` đã được ignore. Model được load một lần cho mỗi lần chạy nhiều mẫu.

Lệnh `infer` yêu cầu checkpoint local và bật chế độ offline của Hub/Transformers. MLX tái sử dụng KV cache của đúng token prefix giữa các bước trong cùng mẫu; cache được xóa khi bắt đầu mẫu mới. Đây là cache model, không phải tạo lại hoặc rollback ToolEnv.

## 4. Chạy 10 mẫu dev với transcript gold

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/lifemate infer \
  --manifest outputs/splits.json --partition dev --limit 10 \
  --backend mlx --model models/qwen3-4b-instruct-2507-mlx-4bit \
  --output outputs/dev-smoke-v1.jsonl
```

CLI từ chối ghi đè output cũ. Đổi `v1` thành `v2` cho một lần chạy mới. Không xóa lỗi khỏi output để báo cáo điểm đẹp hơn.

Tạo ba file local:

- `dev-smoke-v1.jsonl`: đúng ba trường submission `id`, `tool_calls`, `state_hash`.
- `dev-smoke-v1.traces.jsonl`: các phản hồi model, kiểm schema và tool results; giữ local.
- `dev-smoke-v1.run.json`: config, nguồn dữ liệu, thời gian load model và provenance code.

`--timeout` mặc định 30 giây/mẫu. Hiện là deadline hợp tác theo bước/token: prefill hoặc GPU kernel có thể vượt thời gian trước khi trả điều khiển. Agent không execute write phát sinh sau deadline, nhưng **chưa có hard watchdog**, nên chưa chứng minh đáp ứng runtime thi. Thời gian này chỉ đo agent từ transcript, chưa bao gồm ASR; model load được ghi riêng.

## 5. Đánh giá đúng cùng tập đã chạy

```bash
.venv/bin/lifemate evaluate \
  --manifest outputs/splits.json --partition dev --limit 10 \
  --predictions outputs/dev-smoke-v1.jsonl \
  --traces outputs/dev-smoke-v1.traces.jsonl \
  --output outputs/dev-smoke-v1.metrics.json
```

Các ID chưa có prediction trong tập được chọn nhận 0; ID ngoài tập bị từ chối. `score` là proxy ngữ nghĩa, `score_with_recorded_timeouts` tính 0 cho các mẫu được runner ghi timeout. Không trộn giới hạn 60 giây ở một lần chạy với kết quả 30 giây ở lần khác.

Proxy dùng whitespace tokenization sau NFC/lowercase cho fuzzy, exact argument keys/JSON values và ghép call một-một tối đa. Các chi tiết này cần so với evaluator BTC. Đúng state nhưng thiếu/thừa call vẫn có thể bị trừ F1; hash giả/mismatched bị chặn qua replay.

## 6. Đọc một lỗi

Từ `metrics.json`, chọn một ID có điểm thấp. Trong trace của ID đó, kiểm theo thứ tự:

1. Request/history được hiểu đúng chưa? Có lặp hành động cũ không?
2. Có chọn đúng tool và lấy đúng ID từ tool result không?
3. Có nhầm ngày/giờ, con số, thiếu thông tin hay ngoài phạm vi không?
4. Có call sai schema, read thừa hoặc write thừa không?
5. Có context overflow/timeout không?

Ghi một nguyên nhân chính vào Issue, sửa một giả thuyết rồi so lại trên cùng dev. Trace có nội dung dữ liệu thi: không commit hoặc dán nguyên văn lên dịch vụ khác.

## 7. Khi ASR sẵn sàng

Adapter đầu vào nhận một JSON object mapping **đường dẫn audio tương đối trong split → transcript dự đoán**, ví dụ tự tạo:

```json
{
  "audio/example/example.wav": "Bật đèn phòng khách",
  "audio/example/example_u1.wav": "Tôi đang ở nhà"
}
```

Truyền `--transcripts outputs/train-asr.json` cho `infer`. Phải có cả audio user trong history; thiếu bất kỳ transcript nào thì CLI dừng trước khi mở môi trường. Khi có mapping, không fallback sang gold transcript dù split là train. Public/private luôn yêu cầu mapping, không có chế độ gold.

Mapping là cách chẩn đoán agent từ transcript đã dự đoán. Để đo cả thời gian ASR, dùng [chế độ live audio](audio-pipeline.md). Cần kiểm thử lại trên A30. Không dùng model/dịch vụ ngoài luật để gán nhãn test nhằm tune.

## CUDA/Kaggle

Trong một checkout private của repo và môi trường GPU đã được phép dùng dữ liệu:

```bash
python -m pip install -e '.[cuda]'
lifemate infer --root "$LIFEMATE_DATA_ROOT" \
  --manifest outputs/splits.json --partition dev --limit 10 \
  --backend transformers --model /absolute/path/to/pinned-Qwen3-4B-Instruct-2507 \
  --output outputs/cuda-dev-v1.jsonl
```

Dùng checkpoint Transformers của model gốc, không dùng weights MLX cho CUDA. Khóa revision, dependency và hardware trong báo cáo. Bản này không phải lệnh nộp Docker.

## Chạy tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Tests không chứa dữ liệu thi. GPU tests và score thực tế là các bước riêng, không được suy ra từ unit tests.
