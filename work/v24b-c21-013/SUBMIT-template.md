# Solution S1: F5-c1646 alpha1 + W-PL all5036 epoch4

Status: preparation template only. No v24 archive is ready for upload. Replace
the pending values below from verified receipts after all required checks pass.
The user uploads to Drive and submits to the portal.

## File and checksums

- Archive: `outputs/release/v24-solution1-c21-013/zac2026_lifemate_v24_s1.tar.gz`
- Bytes / GiB: pending `archive-receipt.json`.
- MD5 / SHA256: pending `archive-receipt.json` and `CHECKSUMS.txt`.
- Image tag: `lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix`.
- Image ID / release SHA256 / source commit: pending verified build and seal.
- Platform: linux/amd64. Runtime CUDA version and sm_120 support must be
  confirmed from the built image, not inferred from the base tag.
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

## Evidence to populate before handoff

The selected research stack scored **52.35**, reported by the user for the exact
reference file with SHA256
`d0ea865071547f5da3501e29685c621901bc7247038d451107d3004a8ebcd2cc`.
That run used a 50-second watchdog. This score is not a separately measured
30-second Docker score.

- Full 634-sample P50: pending frozen Docker source versus the scored reference.
- Full 634-sample P30: pending; report exact matches, verified deadline prefixes
  and every other difference. A prefix needs actual deadline and ToolEnv state
  evidence, with the corresponding P50 sample exceeding 27 seconds on T4.
- Notebook: pending actual execution of one complete 317-row shard. IDs, order,
  tool calls and state hashes must match the corresponding CLI run. Each run's
  `time` field is independently measured in milliseconds, as the user confirmed.
- T4 latency: report P50 and P30 measurements separately from `parity.json` and
  the bound traces. **No RTX 5090 timing has been measured.**
- Network-disabled CPU smoke: pending three real public samples from the exact
  image, original kit validation and each output time checked against its trace.
  The planned CPU-only watchdog override is 7200 seconds under amd64 emulation;
  it does not establish production GPU timing.
- Archive: pending `gzip -t`, `docker load` restoring the exact image ID, MD5
  and SHA256.
- Training reproduction: pending complete F5/WPL dossier and executed merge
  provenance. A partial draft must not be described as complete.

Production uses the supplied split's own zaic_tools, one ToolEnv per sample,
actual tool calls, a 30-second hard watchdog and 27-second internal deadline.
Both CLI and notebook output the four required fields. Model loading is measured
separately, before each sample's audio processing and timed inference.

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
training reproduction material once the evidence above is verified.
