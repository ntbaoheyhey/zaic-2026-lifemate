# Solution #1: C2-c1178 alpha1 + ASR2

Status: verified safety archive, ready for the user to upload. No Drive upload or
portal submission has been performed by Codex. Keep this archive until the final
submission is confirmed; keep the submitted final archive through 24 November.

## File and checksums

- Archive: `/Users/bao/Documents/ChatGPT/zaic/outputs/release/v22-solution1/zac2026_lifemate_solution1.tar.gz`
- Size: 14,248,566,883 bytes (13.270 GiB).
- MD5: `be977c6e0f61919c0e04e7fd256db0cb`
- SHA256: `fb69a95e07d366732e091f2defd9536e50d7499ff5227ece4ad35805a90a1740`
- Image: `lifemate:v22-solution1-c1178-asr2`
- Image ID: `sha256:ca40d2d9f190cf983ad9e6a30744d8d99a2d0c3065df07876cfca16999edee88`
- Platform: linux/amd64. CUDA 13.0.2 runtime, PyTorch 2.11.0+cu130 with sm_120 support.
- Sealed release SHA256: `636ffb5494c1ede21fe23e7d6144fa462c35a89c6e871a7b4155e1697ed4d16f`.

## Upload steps from the official guide

1. Upload the unchanged `.tar.gz` above to Google Drive using your account.
2. The official guide (pages18-19) asks for Drive sharing set to **Anyone with the link**.
3. Copy that file's Drive link and the **MD5** above into the competition solution-submission portal.
4. Select Solution #1 / the first available solution submission and use the description below.
5. Check the portal's upload/submission receipt; record its confirmation time and checksum.

The team has at most **two solution submissions**, and **the last one counts**.
This is the early safety package authorized by v22.2-A. Its model selection is
reassessed on 14 November at 20:00 VN. The safety upload target is Sunday 15 November;
the final freeze is 16 November 2026 at 23:59 GMT+7. The final replacement, if needed,
must be ready by 16 November 14:00; start uploading it by 16:00.

Training resources remain private on Kaggle and are shared with **Zalo AI Challenge
2026**. Access to all 14 required private resources was verified before handoff.
Keep their pinned versions unchanged after the submission deadline.

## Models and measured evidence

| Component | Model | Conservative parameters |
|---|---|---:|
| LLM | Qwen3-4B-Instruct-2507, C2-c1178, merged alpha1 | 4,411,424,256 |
| ASR | ASR2, adapted Qwen3-ASR-0.6B, merged FP16 | 782,426,112 |
| Total | Both models loaded for inference | 5,193,850,368 |

Both models are Apache-2.0 and predate 26 October2026. The exact revisions, release
dates and file hashes are in `release.json`. Context is limited to 16,384 tokens.
The inference image contains only the final inference weights; the training
reproduction folder links the pinned base models and original training inputs.

The same checkpoint/ASR scored **35.50 public**, reported by the user. That public
file used a 50-second watchdog. This official Docker uses a 30-second hard watchdog
and a 27-second internal deadline; 35.50 is not a separately measured Docker score.

The frozen Docker source passed the T4 public20 comparison: 19 exact
predictions and 1 explained deadline prefix, zero other
differences. Both arms used a 30-second watchdog and sample-batched ASR. The full
CPU suite passed 2016 tests (47 skipped) and Ruff passed before qualification/build.

The exact image completed three real public samples on the Mac CPU with
`--network none`, valid tool calls and ToolEnv state hashes, no execution errors
or timeouts. **Only this CPU smoke used a 7200-second watchdog per sample** because
linux/amd64 runs through emulation. It establishes container functionality, not
official GPU timing. Production defaults remain 30 seconds. The archive passed
gzip integrity verification and `docker load` restored the exact image ID.

The official guide specifies one **RTX 5090 32GB**, superseding the older A30 note.
GPU qualification ran on T4; no RTX5090 timing measurement is claimed.

## Re-run on the organisers' NVIDIA host

```sh
docker load --input zac2026_lifemate_solution1.tar.gz
docker run --rm --platform linux/amd64 --gpus '"device=0"' --network none \
  -v /absolute/path/to/test-root:/data:ro -v /absolute/path/to/result:/result \
  lifemate:v22-solution1-c1178-asr2 bash /code/predict.sh
```

The test root contains the supplied public_test or private_test split and its
own zaic_tools. Output is `/result/submission.jsonl`. For the timing notebook,
start `/code/start_jupyter.sh` on port 9777 with token `zac2026`, then run all cells
of `/code/predict_notebook.ipynb`; its output is `/result/jupyter_submission.jsonl`.
Model loading is in a separate cell, outside each sample's timed execution.

## Vietnamese description

Giải pháp sử dụng ASR2 tinh chỉnh từ Qwen3-ASR-0.6B để nhận dạng toàn bộ âm thanh
lịch sử và yêu cầu hiện tại theo batch. Qwen3-4B-Instruct-2507, checkpoint C2-c1178,
được tinh chỉnh LoRA và gộp trọng số FP16 ở alpha1; bộ điều khiển I10 thực hiện
vòng lặp gọi công cụ với cache tiền tố. Mỗi mẫu dùng đúng một ToolEnv, ghi các lời
gọi thực tế và state_hash do môi trường trả về. Giới hạn ngữ cảnh 16.384 token,
watchdog cứng 30 giây và inference hoàn toàn offline. Tổng số tham số theo cách
đếm bảo thủ là 5,193,850,368. Docker có notebook đo thời gian, mã nguồn huấn luyện,
seed và liên kết dữ liệu/mô hình gốc cố định để BTC tái lập.

## English description

ASR2, adapted from Qwen3-ASR-0.6B, transcribes each sample's history and current
audio in one batch. The C2-c1178 Qwen3-4B-Instruct-2507 checkpoint is merged from
LoRA into FP16 at alpha1. The I10 controller performs real tool calls with an exact
prefix cache. Each sample has one supplied ToolEnv; outputs retain its actual
calls and state hash. Inference is offline, with a 16,384-token context limit and
a 30-second hard watchdog. The conservative total is 5,193,850,368 parameters. The
image includes the timing notebook and frozen training source, seeds, pinned
data/model URLs and hashes for reproduction.
