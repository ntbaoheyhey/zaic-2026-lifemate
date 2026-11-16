# Docker LifeMate recheck — 2026-11-07

- Completed 2026-11-07T09:43:11.048536+07:00. Docker was started by the user; this pass did not start or restart it.
- Removed only `lifemate:pipeline-02-main-e5`, ID `sha256:0a32fa680f82e581b8c367e4f346f7080b6bf214f15f23a635f1699006b8d22b`, using `docker image rm` without force.
- Retained and verified exact IDs/layers/config of `lifemate:pipeline-03-main-mmr` and `lifemate-runtime:v7-c-py313-02`; all four unrelated images are unchanged.
- Volume free 298.213 → 374.603 GB; observed delta 76390.052 MB includes substantial unrelated volume changes and is not attributed wholly to this cleanup. The directly measured Docker reduction is 10.679 GB.
- Physical shared Docker.raw allocation 99.576 → 88.897 GB. Repository du 61.799 GB is a separate scope.
- All registered images 57.146 → 37.591 GB in Docker accounting. Pipeline-03 reports 32.702 GB, including the runtime layers; do not add runtime again.
- Build cache remains 64.334 GB, including 19.554 GB from old pipeline-02. Unshared cache rose from 10.989 to 30.543 GB when the image reference was removed.
- Image sizes and cache sizes overlap; their sum is not the physical Docker footprint. No cache prune, container/volume deletion, compaction or unrelated cleanup was performed.
- Restore: all 137 Drive parts still exist, have matching names/sizes, remain downloadable and are unchanged since the full SHA-256 readback on November 5. The retained manifest hash matches the backup receipt.
- Download/reassemble the parts following `outputs/backup/pipeline02-drive-chunks-02/pipeline-02-main-e5.tar.manifest.json`, verify archive SHA-256 `222c1a7808741ee3c8b44aaf3c0293c33e8aa550235c5fef8fd87acfa3088a64`, then `docker load -i outputs/release/pipeline-02/pipeline-02-main-e5.tar`. Exact image ID is in the tombstone.
- Before/after full-data tests: 1,314 PASS, 23 expected skips. BEST ASR hashes, 102,360 active files, active.txt paths and all remaining Git statuses/HEAD/source hashes match. Protected images inspect successfully.
- Initial baseline detected the previous cleanup handoff append; it was recorded as authorized metadata and refreshed before any deletion. No missing active artifact was accepted.
- Receipts: `outputs/cleanup/2026-11-07/docker-01/`; action also appended to parent actions.tsv/tombstones.jsonl. ENG/ARCH remain paused.
