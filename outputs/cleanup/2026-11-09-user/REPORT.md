# Project cleanup — 9 November 2026

Removed 22 obsolete heavy files: 7.953687 GiB of logical bytes and 7.953960 GiB of observed free-space gain at deletion time.
Free space immediately around deletion: 149.866577 → 157.820538 GiB. Background activity can change later readings.

| Group | Files | Removed GiB |
|---|---:|---:|
| Closed PhoWhisper/PhoASR weights | 3 | 6.592 |
| Completed Kaggle upload archives | 19 | 1.362 |

Every deletion has a SHA-256 tombstone and recovery instructions in tombstones.jsonl.
Pinned Hugging Face files were checked against the current upstream revision and LFS hash. PhoWhisper conversion is reproducible with the retained restore script.
All 19 Kaggle jobs were remotely COMPLETE, collected locally, and their source datasets remained accessible. Original payload directories remain locally; restored archive compression bytes may differ.

Both full-suite validation runs passed: 1531 tests with 24 optional skips. Ruff passed.
Hashes match for all 1552 protected files, including BEST ASR FP16/8-bit, LLM, checkpoints, current release and submission artifacts.
All 3013 tracked or preexisting untracked files across main/train/sub matched before adding this handoff. Existing user changes remain intact.
No source code, evaluation data, predictions, audio, secrets, environment, worktree or file outside this repository was deleted.
The main BEST models and models/ckpt are retained. The current pipeline-03 tar is retained. Docker is unavailable; no Docker cleanup was attempted.
Most old release weights are hardlinks shared with the protected release; removing their names would not reclaim the underlying weight bytes, so they were retained.

At 14:26 VN, S1 main200 acc7, low-alpha acc8, high-alpha acc6 and soup acc3 remain RUNNING.
W1 public shard0 acc4 and S1 T1 acc5 report ERROR. Their outputs remain protected; causes require collection before retry.
No remote mutation or new compute launch occurred. All existing gates still apply; there is no runnable downstream queue before S1 results and failure diagnosis.
