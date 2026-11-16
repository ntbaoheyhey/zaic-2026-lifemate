# S2 fallback — independently approved exact archive

Ready at 2026-11-16T05:22:42.844612+07:00. C4-S2 GO at 2026-11-16T05:20:31.118095+07:00. This is the F4 + CN4 spare;
Monday final_llm selection remains at18:00 VN. The user uploads and submits.

## File and identity

- Archive: `outputs/release/v26-s2-pre/final-build-v279/zac2026_lifemate_v27_s2pre.tar.gz`
- Size: 15,755,159,447 bytes (14.673 GiB).
- MD5: `374c4b8ef4fe2916f11e34e97844b8cc`
- SHA256: `944dc00c82256c406fc0b35331df48a6c3acd1174a1628347b705d4225bba75c`
- Image ID: `sha256:59895c18a4a648bb5285d15b35ada03797b84218e4781e9c9b5a39729d607480`
- Release SHA256: `56e942e86c65597d7c17524eab9db64bb7ff8adca94e32c7541d6d0a83abe37c`
- Inference source: `f616445c4b17ac671406813d2f2d62c985e3b3f4`
- Independent C4: `outputs/handoff/v22/C/v27C-S2-final-v279.json`

## User handoff

You may upload this unchanged spare to Google Drive now with Anyone with the link.
Do not use Monday's single portal submission for this spare before the18:00 final
selection. The final tar target is18:30 if prebuilt, otherwise21:30, hard22:00.
S3 did not pass full parity/timing; this S2 archive passed its own complete gates.
Keep Kaggle reproduction resources private and share them with Zalo AI Challenge2026.
The portal provides no container logs; local final-image K5/K5b evidence is retained.

## Evidence

- K1 real /code,linux/amd64,empty entrypoint,CMD bash /code/predict.sh: PASS.
- K2 streaming layer layout: PASS98.4s.
- K3 exact tar: producer PASS42.4s and independent PASS39.6s; both bind the MD5 above.
- gzip and actual docker load: PASS;29 ordered layers and complete runtime config match the exact image.1747 source pins/16 model files match, with no extra or missing application payload.
- K4 CPU3:3/3 real samples,9 ToolEnv calls independently replayed; every observation/state hash matched, no timeout/execution error. Offline network,read-only data and restored VM verified.
- Final-image K5/K5b: producer and separate checker PASS. Actual train-derived ToolEnv hashes3/3; complete regular output and private split priority verified.
- P50:634/634 identical to scored reference. P30:587 identical plus47 verified deadline prefixes,zero unexplained. Notebook:317/317 identical.
- Timeouts@50:0;T4 samples>27.5s:48. All840 archive content matches resolved without manual exceptions.
- Frozen source:2199 tests,48 skipped; Ruff PASS. Conservative total model parameters:5,954,729,216,below6B;LLM below5B.

The first import checker stopped after successful K3/load because its raw-report
schema assumption was wrong. Its original script/log remain preserved. Exact
config blobs were then independently bound and15 adverse/actual checks passed;
one post-load continuation rehashed the tar and verified the existing successful
load. No image,source,model or archive bytes changed; load was not repeated.

## Stack and measured limits

F4-final alpha1 + W-PL all5036 epoch4; frozen controller453ae9f1 with
recover_empty_search=true,date_table=false,untranslated_fallback=false and
max_recovery_calls=3. Exact-stack P50 reference public score:55.62.
Production remains offline,one ToolEnv per sample,actual calls,30s watchdog,
27s internal deadline and context at most16384. Source/model provenance and
licences are pinned in release.json and the included reproduction dossier.
No RTX5090 run or latency measurement exists. CPU7200s smoke proves execution,
not production30s timing. The production30s output has no separate public score.

## NVIDIA-host invocation

```sh
docker load --input zac2026_lifemate_v27_s2pre.tar.gz
docker run --rm --platform linux/amd64 --gpus '"device=0"' --network none \
  -v /absolute/path/to/test-root:/data:ro \
  -v /absolute/path/to/result:/result \
  sha256:59895c18a4a648bb5285d15b35ada03797b84218e4781e9c9b5a39729d607480 bash /code/predict.sh
```

Output:/result/submission.jsonl. Notebook:/code/predict_notebook.ipynb;
/code/start_jupyter.sh uses port9777 and token/password zac2026.
