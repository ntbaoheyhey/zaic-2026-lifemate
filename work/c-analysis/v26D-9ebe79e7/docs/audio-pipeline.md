# Chạy LifeMate từ audio đến kết quả

Pipeline v0.2 có ASR local, agent dùng schema động và evaluator trên train. Lượt inference audio **không dùng transcript gold**, kể cả trên train; đọc mọi lượt user trong history trước khi xử lý yêu cầu cuối. Các lệnh dưới đây chạy trên branch `codex/lifemate-baseline` của PR #5.

## Chuẩn bị trên Mac

Trên máy Bảo đã tạo `.venv-full` để giữ nguyên môi trường baseline cũ `.venv`. Trên máy mới:

```bash
python3.11 -m venv .venv-full
.venv-full/bin/python -m pip install -r requirements/mac-audio-tested.txt
.venv-full/bin/python -m pip install -e .
export LIFEMATE_DATA_ROOT="/absolute/path/to/train+public_test"
.venv-full/bin/lifemate split --output outputs/splits.json
.venv-full/bin/python scripts/download_mac_model.py --model qwen3.5-4b
.venv-full/bin/python scripts/download_mac_model.py --model qwen3-asr
```

Model revisions nằm trong `configs/models.json`; mỗi thư mục model có `download-manifest.json`. Mạng chỉ cần cho cài đặt/tải model. `infer` và `transcribe` dùng checkpoint local với Hugging Face offline.

Tổng tham số khai báo bảo thủ của Qwen3.5-4B + Qwen3-ASR-0.6B là **5.597.873.664**, dưới 6B; LLM dưới 5B. CLI kiểm tra các số khai báo khi manifest có mặt. Đây không thay thế kiểm đếm tensor/adapter trong artifact cuối cùng.

## Chạy audio thật trên 50 dev

```bash
.venv-full/bin/lifemate infer \
  --manifest outputs/splits.json --partition dev --limit 50 \
  --backend mlx --model models/qwen3.5-4b-4bit \
  --asr-backend mlx --asr-model models/qwen3-asr-0.6b-8bit \
  --output outputs/my-audio50.jsonl --timeout 30

.venv-full/bin/lifemate evaluate \
  --manifest outputs/splits.json --partition dev --limit 50 \
  --predictions outputs/my-audio50.jsonl \
  --traces outputs/my-audio50.traces.jsonl \
  --output outputs/my-audio50.metrics.json
```

Đổi tên output mỗi lần chạy. Không tự động ghi đè hoặc reset môi trường để thử lại trong cùng mẫu.

Tạo các artifact local:

- `.jsonl`: submission gồm ID, toàn bộ tool calls và state hash.
- `.traces.jsonl`: ASR từng audio, thời gian ASR/agent/tổng, tool results, lỗi và lý do dừng.
- `.asr.json`: transcript dự đoán, cùng định dạng mapping đã dùng ở v0.1.
- `.run.json`: checkpoint manifests, tham số, dataset checksum, code hashes và thời gian load.
- `.metrics.json`: điểm proxy, điểm có tính timeout/execution error, state match, call F1 và chi tiết từng mẫu.

Trace và transcript có nội dung dữ liệu thi, được `.gitignore` giữ local. Các báo cáo commit lên repo chỉ chứa thống kê tổng hợp.

## Tách lỗi ASR khỏi lỗi agent

Chạy lại cùng model/agent và cùng 50 dev **không có `--asr-model`** để dùng transcript gold. Chế độ này chỉ cho phép trên train, dùng cho chẩn đoán; public/private bắt buộc ASR hoặc transcript dự đoán.

```bash
.venv-full/bin/lifemate infer \
  --manifest outputs/splits.json --partition dev --limit 50 \
  --backend mlx --model models/qwen3.5-4b-4bit \
  --output outputs/my-gold50.jsonl

.venv-full/bin/lifemate evaluate \
  --manifest outputs/splits.json --partition dev --limit 50 \
  --predictions outputs/my-gold50.jsonl --traces outputs/my-gold50.traces.jsonl \
  --output outputs/my-gold50.metrics.json

.venv-full/bin/python scripts/summarize_runs.py \
  outputs/my-gold50.metrics.json outputs/my-audio50.metrics.json \
  --output outputs/my-comparison.json
```

Script so sánh kiểm tra hai tập ID giống nhau và chỉ xuất thống kê. Khi so timing, gold chỉ gồm agent, còn live audio gồm cả ASR history + agent. Không gọi chênh lệch này là riêng tốc độ LLM.

## Đánh giá ASR riêng

Nếu mapping `.asr.json` đầy đủ, chấm trực tiếp bằng `asr-evaluate`. Nếu cần nghiên cứu ASR không phụ thuộc deadline agent, chạy:

```bash
.venv-full/bin/lifemate transcribe \
  --manifest outputs/splits.json --partition dev --limit 50 \
  --asr-model models/qwen3-asr-0.6b-8bit --output outputs/asr-only50.json

.venv-full/bin/lifemate asr-evaluate \
  --manifest outputs/splits.json --partition dev --limit 50 \
  --transcripts outputs/asr-only50.json --output outputs/asr-only50.metrics.json
```

WER/CER chuẩn hóa NFC, lowercase và bỏ dấu câu; giữ dấu tiếng Việt. Chưa chuẩn hóa số viết bằng chữ thành chữ số, nên đây là lỗi bề mặt transcript, không phải độ chính xác ngữ nghĩa của slot. History cũng được tính. Thiếu transcript được báo lỗi, không tự lấy gold để điền vào.

## Chọn controller

Mặc định `--controller baseline` giữ controller cũ, đạt 6,67/100 proxy audio trên 50 dev. Hai bản batch vẫn là thử nghiệm: `--controller batch-reference` (v3, 6,00/100 audio) và `--controller batch-turns` (v4, 2,00/100 audio). V3 đạt 16,67/100 khi dùng transcript gold; mức tăng này chưa chuyển thành điểm audio tốt hơn. Xem [đối chứng đầy đủ](controller-benchmark-2026-11-01.md).

Các lệnh ở trên không chỉ định controller nên dùng baseline. Muốn so một biến thể, thêm lựa chọn controller vào lệnh `infer` và đổi tên output. Config và trace ghi controller đã dùng. Baseline giữ history theo lượt và chỉ nhận một call mỗi lượt; module được giữ nguyên từ control để không đổi prompt/hành vi trong phép so sánh.

## Hành vi batch thử nghiệm

- `batch-reference` đặt history trong một khối JSON tham khảo và đặt yêu cầu cuối ở cuối lượt user. `batch-turns` giữ từng role user/assistant như control. Cả hai nhắc rõ hành động lịch sử đã được áp dụng.
- Các tham số `x-ref` phải có bằng chứng từ input/history hoặc tool result; không đọc hidden state để kiểm tra.
- Chấp nhận một hoặc nhiều đề xuất hoàn chỉnh trong JSON liên tiếp, mảng, `tool_calls`, code fence hoặc `<tool_call>`; hỗ trợ `arguments` và `parameters`. Phải parse toàn bộ phản hồi trước khi chạy call đầu tiên; không trích call từ đoạn văn hoặc history mà model chép lại.
- Chạy lần lượt các write đã có đủ tham số hợp lệ. Dừng batch sau read, kết quả thất bại/no-op hoặc đề xuất không hợp lệ để model lập bước tiếp theo từ kết quả thật. Chỉ call đã thực thi được ghi thành hành động assistant; đề xuất chưa chạy không được xem là đã hoàn tất.
- `--max-steps` giới hạn cả số lượt sinh lẫn tổng số tool call. Kiểm deadline trước từng call trong batch; giữ mọi call đã chạy, kể cả khi phần còn lại lỗi hoặc hết thời gian.
- Sau `sys.ask_missing_info`, kết thúc lượt để chờ thông tin.
- Chấp nhận phản hồi văn bản không bị cắt dở như tín hiệu kết thúc, cả khi không có call. Đây là một heuristic, có thể kết thúc quá sớm; vẫn đánh giá bằng state và call F1. Phản hồi có dấu mở JSON/wrapper nhưng sai định dạng phải được sửa.
- Giữ snapshot context trước generation header để tái sử dụng cache cho cả Qwen3 và Qwen3.5; không rollback hay tạo lại ToolEnv.

## NVIDIA/Kaggle

Có backend ASR native Transformers cho `Qwen/Qwen3-ASR-0.6B-hf` và backend LLM cho Qwen3/Qwen3.5. Phần CUDA được đối chiếu API nhưng **chưa chạy trên NVIDIA/A30 trong môi trường này**. Không dùng checkpoint MLX cho Transformers.

```bash
python -m pip install -e '.[cuda]'
python scripts/download_cuda_models.py --model qwen3.5-4b
python scripts/download_cuda_models.py --model qwen3-asr

lifemate infer --root "$LIFEMATE_DATA_ROOT" \
  --manifest outputs/splits.json --partition dev --limit 50 \
  --backend transformers --model models/hf-qwen3.5-4b \
  --asr-backend transformers --asr-model models/hf-qwen3-asr \
  --output outputs/cuda-audio50.jsonl --timeout 30
```

Native HF ASR và MLX conversion là artifact khác nhau; manifests ghi riêng revision và số tham số. Lưu dependency snapshot của môi trường CUDA đã kiểm thử trước khi đóng gói.

## Giới hạn còn lại

Đây chưa phải Docker nộp BTC. Cần xác nhận Docker guideline, kiểm thử CUDA/A30 và scorer chính thức. Deadline hiện hợp tác theo bước/token/chunk, có thể vượt 30 giây trong GPU kernel/ASR call; mọi vượt hạn hoặc execution error được ghi riêng và tính 0 ở điểm vận hành. Thời gian load model được báo riêng, chưa kết luận BTC tính phần đó thế nào.

Tất cả phép thử phát triển dùng dev từ train; 232 mẫu validation và public/private test không dùng để chỉnh prompt/model trong lượt phát triển này.
