# v28.1 — pre-built candidate, selection at18:00

The c720 archive is a pre-built candidate. Model selection is scheduled for16November2026at18:00VN.
Optional advance Drive upload is allowed. Wait for the selected final archive before portal submission or today's sole Docker test.
The report below was generated before the14:05 v28.1 correction. Its early-final wording is historical and superseded by this notice.
Archive/image/source bytes and all technical measurements are unchanged.

---

# Final c720 submission — C4 approved

Ready at 2026-11-16T13:56:56.830561+07:00; independent C4 GO at 2026-11-16T13:56:56.774456+07:00. This is the final c720 tar.
Upload immediately; the18:00 A2B model-freeze record is a separate bookkeeping step.

## Exact archive

- File: `outputs/release/v27-g1d-c720/final-build-v279/zac2026_lifemate_v27_c720.tar.gz`
- Bytes: 15,758,030,348 (14.676 GiB).
- MD5: `0e4c5ece0a4a1bda6d18b906c4d00ebb`
- SHA256: `9b343b8ed9535d9c2958a4c63c0d2743e813b19b41f4d363a09a7cb63cdfe8af`
- Image ID: `sha256:232f78b32cbbe364b2dd2dd85988780508d54bdc23c264af80f602209b528b1e`
- Sealed release SHA256: `f7cae88c038108b4d7fc8dccb78aace882f8f90743eede9852dd9b836536f46c`
- Frozen source: `f616445c4b17ac671406813d2f2d62c985e3b3f4`
- C4 receipt: `outputs/handoff/v22/C/v27C-c720-final-v279.json`.

## Upload and portal

Upload this unchanged tar to Google Drive, set Anyone with the link, then submit
the link and MD5 on the portal before16November2026 23:59 VN. Today's one Docker
solution test is reserved for this final image. The user uploads and submits.
Keep Kaggle reproduction resources private and share with Zalo AI Challenge2026.
Portal upload/test/result: not yet reported.

## What ships

G1d retained c720, F5 initializer, alpha1; frozen W-PL all5036 epoch4 ASR.
Controller453ae9f1f3cafd4485cefbbfa2f75db458786f77: recovery+date, cap3,
untranslated_fallback=false. Inference is offline, one ToolEnv per sample with
actual calls,30-second watchdog,27-second soft admission,28.5-second work cutoff
and1.5-second cleanup reserve; context at most16384. LLM below5B; conservative
total model elements 5,954,729,216, below6B.
Model licences, release dates and full reproduction sources are pinned in the release.

## Exact evidence and measurement limits

- Reference public score58.33 belongs to `15-g1d-c720.jsonl`, SHA256 `599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a`.
- P50:632/634 identical plus2 verified strict hard-timeout call prefixes. All prefix states were reexecuted.
- P30:575 identical plus59 verified deadline prefixes;0 unexplained.
- Notebook:317/317 identical to CLI.
- Timing:4 timeouts@50;66 T4 samples above27.5seconds. Numeric timing gate FAILED; the user explicitly approved continuing c720 under v28 W1.6. Source unchanged.
- K1 real /code and linux/amd64 config:PASS. K2 streamed layer layout:PASS.
- K3 same exact MD5:producer PASS (58.6s), independent checker PASS (46.7s); actual docker load and config binding PASS.
- K4:real offline CPU3 smoke and independent ToolEnv replay PASS; VM restored.
- K5/K5b:producer and separate checker PASS on this exact sealed image; complete regular output and private-split priority verified.
- Archive source/model/content checks and C4:GO,0 unresolved content findings.
- Frozen-source validation:2199 tests,48 skips; Ruff PASS.

No RTX5090 execution or latency was measured. T4 timing is not RTX5090 timing.
CPU7200s emulation smoke proves functionality, not30-second performance.
The final-image P50 parity file18 now also has user-reported public58.33000,
independently bound to SHA256 1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552; its score equals the earlier reference.
Production30-second output has no separate public score; private ranking is unknown.

## Known restart risk

Initial startup plus3 restarts is permitted. A fourth worker loss can exhaust the
cap and cause model_unavailable fallback lines. W2 audited8 P30 runs containing
2536 sample executions (repeated panels, not2536 unique examples):0 hard kills,
0 worker restarts,0 model_unavailable. The c720 subset contains634 executions.
This observed zero does not prove zero risk for future private input.

## NVIDIA-host command

```sh
docker load --input zac2026_lifemate_v27_c720.tar.gz
docker run --rm --platform linux/amd64 --gpus '"device=0"' --network none \
  -v /absolute/path/to/test-root:/data:ro \
  -v /absolute/path/to/result:/result \
  sha256:232f78b32cbbe364b2dd2dd85988780508d54bdc23c264af80f602209b528b1e bash /code/predict.sh
```

Output:/result/submission.jsonl. Notebook:/code/predict_notebook.ipynb;
/code/start_jupyter.sh uses port9777 and token/password zac2026.
