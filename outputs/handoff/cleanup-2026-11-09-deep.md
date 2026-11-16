# Retired LifeMate pipeline cleanup — 2026-11-09

The user explicitly confirmed that the old Docker pipeline is abandoned and is not the official submission pipeline. It is no longer protected as a shipping artifact.

Data-volume free space: **110.21 → 227.37 GiB**. The observed net increase is **117.16 GiB**, including concurrent system activity.
Docker.raw physical allocation: **95.60 → 9.39 GiB**, a directly measured **86.21 GiB** reduction. Image/cache logical sizes overlap and must not be added to this number.

| Removed or deduplicated | Scope |
|---|---|
| Old LifeMate Docker | 3 images, 2 exited containers and 24 specifically identified build-cache records |
| Retired pipeline tar | 12.789 GiB; exact source snapshots and metadata retained |
| Duplicate packaging weights | 53 obsolete paths removed; 2 current C19 paths retain identical bytes through APFS copy-on-write clones |
| Retired build archives | 7 archives, 0.589 GiB; every member verified against retained sources |
| Old staging audio duplicates | 13,653 WAVs, 2.027 GiB; every SHA256 matches the protected original dataset |
| Closed PhoASR environment | 40 unused native libraries, 0.253 GiB; requirements and small source files retained |

Preserved: canonical main200 and ASR2 models, base/reference models needed for optimization, every retained checkpoint and optimizer state, raw data, submissions, predictions, traces, all current Kaggle job folders, C19 package, W1/T1 inputs and the Solution 2 skeleton.
Verification PASS: 51 protected hashes, 27,878 active file paths, 3 Git checkouts unchanged before the cleanup handoff, all 5 unrelated Docker images preserved. Full unittest before and after: 1,536 tests, 25 unchanged optional skips. Ruff PASS.
The first baseline test invocation omitted PYTHONPATH and failed four imports; the corrected complete baseline and final run both passed. No code change was needed.
The initial active-file audit flagged the intentionally annotated skeleton README; the final audit records that documentation exception explicitly. No missing protected file was accepted.
No model training, Docker rebuild, remote cancellation, Drive upload, portal submission, unrelated project deletion or volume deletion occurred.

Nine existing Kaggle jobs were RUNNING at 22:16 VN. The a035 A152 job on acc1 is COMPLETE and uncollected; its local files remain. Acc1 has 2.42 GPU hours, below the prepared S1v2 estimate of 3h and below the next A152 launcher's 3.2h budget including reserve. No runnable job fits a free eligible account.

Recovery: start with `outputs/cleanup/2026-11-09-deep/tombstones.jsonl`, `local-delete-plan.json`, `archive-delete-plan.json` and `duplicate-audio-plan.json`. Canonical duplicate weights and audio recover exactly by SHA256. Retired Docker images/tar and gzip archives can be rebuilt from retained inputs; exact historical image/archive bytes are not promised. No obsolete tar backup was created.
Old pipeline directories now have RETIRED.md. The Solution 2 README documents rebuilding the pinned runtime before any future final package. The skeleton remains unbuilt and is not an official submission artifact.

Cleanup lock released. Retirement policy, resource handoff and current state are committed as `7fb5b59`. Existing unrelated working changes remain unstaged.
