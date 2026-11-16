# S1b Sunday portal test — real /code layout

Status: independently approved for this exact archive (C4 GO). The user uploads and submits it. This is the repaired S1 stack; Monday's final selection remains separate.

## File and identity

- Archive: `outputs/release/v27-s1b/zac2026_lifemate_v27_s1b.tar.gz`
- Size: 15,754,351,961 bytes (14.672 GiB).
- MD5: `b9d29831b71845f6ec568ffef73aa5e5`
- SHA256: `9f445cd9a7b908fce6926382e00c99783a2a98f51e2f41272cd64c177b7cef80`
- Image: `lifemate:v27-s1b-real-code-f5c1646-wplall-e4`
- Image ID: `sha256:b5be4d93125f037c4781fb4684222e27a3cd1bf6fd907e1ba8588855bc12f817`
- Release SHA256: `30bb3112074c1509cda4c302f7ccf7c901e8b0619a2444bbe3c12401af98bd08`
- Inference source: `2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba`
- Layout recipe commit: `17eec84a224f483098595f5c8980c68b47afcb65`
- Independent verdict: `outputs/handoff/v22/C/v27C-S1b-final.json`.

## Upload today, Sunday 15 November

1. Upload the unchanged archive to Google Drive; set sharing to **Anyone with the link**. Start immediately because the archive is approximately 15.75 GB.
2. Submit the Drive link and the MD5 above as Sunday's Docker test before **23:59 VN**. The user confirmed that the failed original S1 test did not consume today's test.
3. Report the portal outcome, any complete error message, and submission time. The portal result is pending; a local C4 GO is not a portal PASS.

Original S1 remains preserved and invalid; never upload it again. Monday's single Docker test remains reserved for the final image. Keep private Kaggle reproduction resources shared with Zalo AI Challenge 2026.

## What changed

Only Dockerfile and release.json differ from reviewed S1. `/code` is now a real directory, with no symlinks below it. The unchanged requirements file is copied to `/code` after the preserved pip installation layer. The independently checked 1,628 other application files, all weights, inference code and configuration are byte-identical.

## Evidence

- K1 real paths, linux/amd64, empty entrypoint and `CMD ["bash", "/code/predict.sh"]`: PASS.
- K2 streamed image filesystem before export: PASS.
- K3 on this exact compressed archive: producer PASS in 65.4 seconds; independent checker PASS in 70.7 seconds. Both bind the MD5 above; C4 freshly rederived MD5 and SHA256.
- K4 image's own entrypoint, network none, read-only data mount: 3/3 real samples and official kit validation PASS. Independent replay of 9 actual ToolEnv calls reproduced every observation and state hash. No timeouts or execution errors under the CPU-only 7200-second watchdog. Docker VM settings were restored and independently checked.
- gzip integrity and docker load: PASS; loaded image identity matches.
- Inherited unchanged-source parity: P50 634/634 identical; P30 595 identical plus 39 verified deadline prefixes, zero unexplained; notebook 317/317 identical. C4 rehashed all 63 referenced parity pins.
- Shipping code validation: 2,188 tests, 48 skipped; regression 5; Ruff PASS.

## Stack and limits

F5-c1646 alpha1 + W-PL all5036 epoch4; unchanged original S1 flags. The exact P50 reference stack has user-reported public score **52.35**. A separately scored production 30-second Docker result has not been measured. No RTX 5090 timing has been measured. CPU smoke does not establish production GPU timing.

Production uses offline inference, the split-supplied ToolEnv, one environment per sample, actual tool calls, a 30-second hard watchdog, a 27-second internal deadline and at most 16,384 context tokens. Conservative model parameters: LLM 4,411,424,256; ASR 1,543,304,960; total 5,954,729,216. Model provenance, licences and training reproduction are pinned in release.json and the included source dossier.

## NVIDIA-host invocation

```sh
docker load --input zac2026_lifemate_v27_s1b.tar.gz
docker run --rm --platform linux/amd64 --gpus '"device=0"' --network none \
  -v /absolute/path/to/test-root:/data:ro \
  -v /absolute/path/to/result:/result \
  lifemate:v27-s1b-real-code-f5c1646-wplall-e4 bash /code/predict.sh
```

Output is `/result/submission.jsonl`. The notebook uses `/code/start_jupyter.sh` on port 9777 and `/code/predict_notebook.ipynb`, with token/password `zac2026` and output `/result/jupyter_submission.jsonl`.
