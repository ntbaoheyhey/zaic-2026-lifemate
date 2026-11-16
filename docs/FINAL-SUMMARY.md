# LifeMate 2026 — final archive and recovery guide

This summary was prepared during the read-only cleanup audit on 17 November 2026 (Vietnam time).
No cleanup deletion or Git push had occurred when this draft was written.
Actual deletion outcomes belong in `docs/cleanup/REPORT.md` after the approved cleanup.

## Selected pipeline

- LLM base: `Qwen/Qwen3-4B-Instruct-2507`; F5-initialized G1d retained checkpoint c720, alpha 1.
- ASR base: `vinai/PhoWhisper-large`; W-PL all5036 epoch4 checkpoint.
- Controller: `453ae9f1f3cafd4485cefbbfa2f75db458786f77`, recovery and date handling, restart cap 3, untranslated fallback disabled.
- Frozen inference source: `f616445c4b17ac671406813d2f2d62c985e3b3f4`.
- Offline inference, one ToolEnv per sample and actual tool calls; 30-second watchdog, 27-second admission, 28.5-second work cutoff, context at most 16,384.
- Release metadata records 5,954,729,216 total model elements; pinned model licences and provenance remain in the release dossier and Drive archive.

## Public scores and selection

| Candidate | Reported public score | Interpretation |
|---|---:|---|
| Historical a035 | 32.65 | Earlier shipped baseline |
| R1 alpha 0.7 | 33.38 | Early ASR robustness result |
| C2 c1178 alpha 1 | 35.50 | Earlier Qwen3-2507 result |
| F5 parent, same later flags | 55.69 | Later comparison parent |
| G1d first | 57.65 | F5-initialized trajectory |
| G1d c720 | 58.33 | Selected final checkpoint |
| G1d c1080 | 57.89 | Later checkpoint, lower public result |
| G1d c1440 | 57.72 | Later checkpoint, lower public result |
| G1d final | 58.14 | Final checkpoint, lower public result |
| s81 | 58.18 | Not selected |
| s82 | 59.02 | Highest recorded score; failed full parity and was not shipped |
| s83 | 58.36 | Not selected |

The final-image P50 prediction file `outputs/public/v28-final/18-c720-final-parity.jsonl` also scored 58.33000.
Its SHA256 is `1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552`.
No separate production 30-second public score, RTX5090 latency measurement, or private ranking was available in the records.
The retained public files and score histories are measurements, not training inputs.

## Selected tar and Drive preservation

- Name: `zac2026_lifemate_v27_c720.tar.gz`.
- Size: 15,758,030,348 bytes.
- MD5: `0e4c5ece0a4a1bda6d18b906c4d00ebb`.
- SHA256: `9b343b8ed9535d9c2958a4c63c0d2743e813b19b41f4d363a09a7cb63cdfe8af`.
- Image: `sha256:232f78b32cbbe364b2dd2dd85988780508d54bdc23c264af80f602209b528b1e`.
- [Preserved Drive archive](https://drive.google.com/file/d/1ySJCFoeZLi_i6mdCg5JTjQ472-KOsTdl/view?usp=drivesdk).
- Drive metadata checked on 17 November: exact filename and byte count match; no remote contents downloaded or changed. The connector did not expose the requested remote checksum fields.
- A fresh complete local read reproduced both hashes above. Do not delete the Drive copy.
- The selected handoff is documented by `outputs/release/v27-g1d-c720/final-build-v279/FINAL-SUBMIT-v281.md` and `research/lifemate/v28-final-summary.md`.
- Selection occurred at 20:16:29 on 16 November. Drive upload exists; actual portal submission/test success remains unreported in the available repository records.

## Validation and limits

P50: 632/634 exact matches and two verified hard-timeout call prefixes. P30: 575 exact and 59 verified deadline prefixes, zero unexplained differences. Notebook: 317/317.
K1–K5/K5b, CPU3 functional smoke, two K3 checks of the same tar and independent C4 passed.
Four P50 timeouts and 66 slow T4 samples did not meet the numeric timing gate; the recorded user exception accepted this c720 timing result.
CPU emulation proves functionality under its longer diagnostic watchdog, not production 30-second GPU performance.

## Recovery and reproduction

1. Clone `ntbaoheyhey/zaic-2026-lifemate` and select `archive/zaic-2026-final`; worktree changes are preserved on the corresponding `archive/wt-*` branches listed in the cleanup manifest.
2. Download the unchanged Drive tar, compare its byte count and both hashes, and use `docker load --input zac2026_lifemate_v27_c720.tar.gz` on the intended NVIDIA host.
3. Run the pinned image offline with `/data` mounted read-only and `/result` writable; the entrypoint is `bash /code/predict.sh` and the output is `/result/submission.jsonl`.
4. For source-level reconstruction, use the frozen source commit, `scripts/v22_asr_train.py`, archived job specifications, model configs and the byte-pinned `release.json` training reproduction graph. Recover exact weights from the preserved Drive archive; no model execution was performed during cleanup.
5. Obtain the original competition kit and dataset again from the organizers if access remains available. Dataset/audio/labels are intentionally absent from the Git archive.
6. Recreate Python environments and caches from the archived dependency manifests. The final archive remains the reproducible binary artifact; intermediate checkpoints may require rerunning their recorded recipes.

## Lessons

- Select checkpoints using the measured audio/public behavior; loss, checkpoint age and development-panel ranking did not reliably predict the public winner.
- Preserve actual-call and state-parity evidence. A higher public score did not repair s82's full-parity failure.
- Separate functional smoke, latency evidence and production score claims.
- Keep one immutable final artifact with source, model, image and checksum bindings; retain rejected attempts as evidence without rerunning them.

## Cleanup disposition

Proposed removals: local model weights/checkpoints, release contexts and superseded tars, original dataset, disposable Python environments, ZAIC worktrees, six ZAIC Docker images and finally the local repository after remote verification.
The final local tar and shared caches require the explicit choices in the cleanup manifest. Kaggle credentials are preserved by default and never committed; copies inside a deleted repository must first be retained privately outside it.
Existing HF/MLX caches without exclusive ZAIC ownership, other projects, unrelated Docker images, cloud copies and Codex history/configuration remain protected.
The detailed plan, exact archive paths and verification procedure are in `docs/cleanup/MANIFEST.md`; consult the later cleanup report for what actually changed.
