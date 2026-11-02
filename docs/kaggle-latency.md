# LifeMate — CUDA latency và parity trên Kaggle private

Cấu hình được khuyến nghị hiện tại là **C1+L3/native**, `--block-repeated-calls`,
Qwen3.5-4B, không adapter; L4 tắt. CLI mặc định native nhưng flag tùy chọn vẫn tắt.
C1 được giữ theo luật v4; quyết định G1 v3 trượt latency vẫn còn trong journal.
Chưa có số CUDA thật; không suy tốc độ CUDA từ M3 hoặc test CPU.

Job acc1: `kaggle/jobs/t9-latency-c1l3/README.md`.
Bundle mới: `outputs/kaggle/t9-latency-c1l3/dataset-02`.
Các bundle C1 cũ được giữ nguyên để tra cứu, không đại diện cho best hiện tại.

Bundle chỉ gồm 152 dev-A gold, 10 prediction MLX đầu để kiểm parity trong cùng run,
source và initial state chỉ ToolEnv đọc. Không có dev-B/validation, supervision
labels, final_state, audio, weights hoặc credential. Argument và kết quả tool
đã quan sát có thể có trường tên `label`; đó không phải supervision label.
Mọi dataset, notebook và output phải private. Model chỉ tải đúng allowlist/revision.

1. Chọn acc1, kiểm quota miễn phí và GPU được cấp; upload bundle private, import notebook của job.
2. Chạy setup có Internet, tải checkpoint đã pin và lưu package list, GPU, dtype.
3. Tắt Internet trước inference. Chạy đủ 152 ID một lần; parity 10 dùng chính run đó.
4. Tải artifacts về `outputs/kaggle/t9-latency-c1l3/results/`, gồm summary, run, predictions,
   traces, toàn bộ watchdog và package list. Dừng session GPU khi xong.

Lệnh tương đương, chạy trong thư mục bundle đã copy vào working của notebook:

```sh
python -m pip install -e '.[cuda]'
python -m pip freeze > ../requirements-measured.txt
python scripts/cuda_latency.py download --bundle . --model ../hf-model
# Tắt Internet trước lệnh tiếp theo.
CUDA_VISIBLE_DEVICES=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
python scripts/cuda_latency.py run --bundle . --model ../hf-model \
  --output ../cuda-dev-a-01.jsonl --resume
```

The submission runtime (`scripts/submission_runtime.py`) uses a spawned process
and **SIGKILL at a 30 s per-sample deadline**, independent of Python/CUDA stopping
criteria. Model startup/reload is measured separately; ToolEnv construction,
generation, tools, state hashing and CUDA synchronization are inside the deadline.
Actual elapsed time includes dispatch, result transfer and termination overhead;
it is never clipped to 30 s. A killed process is reloaded only for the **next ID**.
All calls appended by the supplied ToolEnv, including rejected or interrupted
calls, survive in durable progress before dispatch. If killed inside a tool, its
invocation stays in the prediction and private trace, with unknown completion
and state (`null`); never claim exact parity or a valid final state for it. The
observer requires the pinned runtime’s Session.calls contract and fails closed
if that contract changes; it never opens a second ToolEnv.

Resume only the final cell with unchanged bundle/checkpoint/GPU provenance and
all original artifacts present. Durable outcomes are reused, including timeouts.
An unresolved attempt after a notebook/parent crash **blocks without replay**;
retain the files for inspection, never delete them to retry that ID.

G5 still needs measured CUDA P95 <=25 s, timeouts <=2%, final audio/ASR latency,
MLX/CUDA parity review, final combined tensor counts, and quality gates. Gold
latency excludes ASR. CPU watchdog tests prove process enforcement only; they
prove no model quality, CUDA speed or A30 performance.

Rebuild khi best đổi; luôn chọn output mới:

```sh
.venv-full/bin/python scripts/prepare_cuda_latency.py \
  --root "$LIFEMATE_DATA_ROOT" \
  --reference outputs/l3-v4-dev-a-gold-01.jsonl \
  --output-dir outputs/cuda-latency-c1l3-NEXT
```

Builder đối chiếu flag của state.best với run reference, kể cả L3 và ngưỡng L4,
pin source/model/data và không ghi đè bundle cũ. Adapter và ASR chưa nằm trong
job gold này; T11 cần job audio hoàn chỉnh và số CUDA thật trước khi coi là xong.
