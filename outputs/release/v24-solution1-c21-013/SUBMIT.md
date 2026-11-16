# Solution S1: F5-c1646 alpha1 + W-PL all5036 epoch4

Status: sealed and locally verified; awaiting C independent GO for this exact tar.
Do not upload until that verdict identifies the checksum below.
The user uploads to Drive and submits to the portal.

## File and checksums

- Archive: `outputs/release/v24-solution1-c21-013/zac2026_lifemate_v24_s1.tar.gz`
- Bytes / GiB: 15,754,351,656 / 14.672.
- MD5: `d9be8e28d740fe2d6fcf4d453f9353b1`. SHA256: `f361d255cace1e2d87a03b041c6eafd4045d06c3e922248e1f7cb79a0400097f`.
- Image tag: `lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix`.
- Image ID: `sha256:1e27c92631eecb347e286231973064621c15fab9a630959b3516bc541ab2c95e`. Release SHA256: `cccec67603e45e56661a3d8818f60d7d8204e1eef847c7691e5725cd65fe313b`. Source commit: `2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba`.
- Platform: linux/amd64. Final image runtime: CUDA 13.0, PyTorch 2.11.0+cu130; sm_120 is compiled. This is a CPU import/metadata check, not an RTX 5090 execution measurement.
- C's independent verdict: pending `C2B.json -> tar_verdict`.

## Upload steps

1. Confirm C's GO identifies this exact archive, checksum, image and source.
2. Use Sunday's single solution test for S1 as soon as it is sealed, fully
   verified and C gives GO. Monday has exactly one test for the final image;
   upload only after sealing, full-634 P50 verification and C GO. Otherwise
   retain Sunday's S1 as the final solution.
3. Upload the unchanged archive to Google Drive. The official guide requires
   sharing as **Anyone with the link**.
4. Paste the Drive link and the archive's **MD5** into the solution portal.
5. Save the portal receipt and report the test outcome, checksum and submission
   time to lane B for B2A.s1_portal_test. Any failure on the organisers' machine
   takes priority over every other packaging task.

The user confirmed one solution test per day on 14 November 2026 at 21:14 GMT+7.
Under the current v26 plan, the portal closes Monday 16 November 2026 at 23:59
GMT+7. No rebuild starts after 20:30 that day. The verified final tar must be
handed to the user by 21:00, and the user starts uploading before 23:00. A ready
fallback is due by Monday 12:00. Keep S1 and the selected final archive until
the user confirms the portal receipt.

For the Monday final image, more than 3 unexplained P50 differences remaining
by 18:00 require A to evaluate the Docker output through T2-4/T2-5. A lower
Docker score selects the verified S2-pre fallback; if that is unavailable, keep
S1. This S1 report has zero P50 differences and needs no such slot. ASR remains
W-PL all5036 epoch4 in every stack; no ASR file receives a public slot.

## Models

| Component | Selection | Conservative parameters | Base licence | Base release |
|---|---|---:|---|---|
| LLM | Qwen3-4B-Instruct-2507, F5-c1646, alpha1 merged FP16 | 4,411,424,256 | Apache-2.0 | 2025-08-05 |
| ASR | PhoWhisper-large, all5036 epoch4, FP16 | 1,543,304,960 | BSD-3-Clause | 2023-12-19 |
| Total | Both inference models | 5,954,729,216 | | |

The LLM is below 5B and the total is below 6B. Context is at most 16,384 tokens.
Exact base revisions, final inference file hashes and byte sizes are pinned in
`release.json`. Base weights and test data must be absent from the image. The
training folder provides frozen source, seeds and immutable data/model URLs.
Private Kaggle resources must remain shared with Zalo AI Challenge 2026.

## Measured evidence

The reference research file scored **52.35** with a 50-second watchdog. A separately scored production 30-second Docker result has not been measured.

- P50: **634/634** ordered tool-call and state-hash matches against the exact scored file.
- P30: **595/634** identical; **39** verified deadline prefixes; zero unexplained differences. Full per-sample evidence remains outside the image in parity.json.
- Executed notebook: **317/317** ordered prediction matches. Both paths measure their own milliseconds.
- P50 T4 timing: `{"max_seconds": 41.544, "over_27": 41, "over_30": 23, "p50_seconds": 13.423, "p95_seconds": 28.458, "samples": 634}`.
- P30 T4 timing: `{"max_seconds": 27.365, "over_27": 41, "over_30": 0, "p50_seconds": 13.523499999999999, "p95_seconds": 27.045, "samples": 634}`.
- **No RTX 5090 timing has been measured.**
- Exact final-image CPU smoke: three real public samples, network none, original kit validation PASS; 7200-second CPU-only watchdog under amd64 emulation. This does not establish production GPU latency.
- Archive: gzip integrity PASS; docker load restored the same image ID; MD5 and SHA256 recorded.
- Complete byte-pinned training source and the executed F5/WPL merge provenance are bound by release.json.

Production uses the split-supplied zaic_tools and one ToolEnv per sample, actual tool calls, a 30-second hard watchdog and a 27-second internal deadline. Both entrypoints emit the four required fields. Model loading is timed separately; each sample timer starts before audio is read.

## Re-run on an NVIDIA host

```sh
docker load --input zac2026_lifemate_v24_s1.tar.gz
docker run --rm --platform linux/amd64 --gpus '"device=0"' --network none \
  -v /absolute/path/to/test-root:/data:ro \
  -v /absolute/path/to/result:/result \
  lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix bash /code/predict.sh
```

The mounted root contains `public_test` or `private_test` and its own zaic_tools.
Output is `/result/submission.jsonl`. The organisers pass no inference options.
For the notebook, publish port 9777 and run `/code/start_jupyter.sh`; both token
and password are `zac2026`. Execute `/code/predict_notebook.ipynb` to write
`/result/jupyter_submission.jsonl`.

## Solution description

PhoWhisper-large, fine-tuned on 5,036 training clips, transcribes each sample's
history and current audio in one batch. Qwen3-4B-Instruct-2507, checkpoint
F5-c1646, uses LoRA merged into FP16 at alpha1 and the I10 tool-calling controller
with an exact prefix cache. Each sample uses one organiser-supplied ToolEnv and
retains its executed calls and state hash. Inference is offline, with a
16,384-token context limit and 30-second hard watchdog. The conservative total
is 5,954,729,216 parameters. The image includes a timing notebook and complete
training reproduction material bound by the verified release manifest.
