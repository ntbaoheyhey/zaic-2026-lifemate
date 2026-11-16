# ZAIC / LifeMate cleanup manifest — 17 November 2026

Status: APPROVED; archive in progress. Staged safety omissions: 24 entries; see REPORT.md for final outcomes. No project deletion yet.
A bare ĐỒNG Ý approves A/B after remote verification; ALL C items remain KEEP unless named explicitly (C1=DELETE, etc.).
$R = ~/Documents/ChatGPT/zaic; $CL = ~/zaic-cleanup-2026-11-17. All Phase 1 writes are confined to $CL.
Free now: **136.035 GiB**; B filesystem estimate: **+176.187 GiB**, giving **312.222 GiB**.
If C1+C2+C3 are explicitly deleted: +15.262 GiB more, giving **327.485 GiB**. Docker is excluded from these estimates.
Allocation counted once by device/inode; no surviving outside hardlinks found. APFS clones/snapshots can reduce or delay actual free space.

## Storage groups (GiB; non-overlapping B filesystem rows)

| Group | B estimate / observed | Decision |
|---|---:|---|
| Repo outputs, excluding final tar | 119.412 | B after archiving small evidence |
| Repo .git | 18.441 | B after every branch/ref is verified remotely |
| Repo work | 17.644 | B after archiving source/evidence |
| Repo kaggle | 11.295 | B; credentials excluded and preserved first |
| Repo models | 4.844 | B; model manifests archived |
| Internal worktrees | 1.774 | B after branch-specific archives |
| Remaining repo, including venvs/caches | 1.264 | B after preservation |
| Three external worktrees | 0.389 | B; common Git directory verified; ship alias unlinked only |
| Original Downloads/train+public_test | 1.072 | B; never push |
| External Kaggle venv | 0.041 | B; 69 ZAIC references, no other-project reference |
| ZAIC Python/CLI cache + external documents | 0.012 | B; 3 valuable external files archived first |
| Docker: six ZAIC images, no containers/volumes | ~55 GiB layer union; host return unknown | B images; shared build cache C4 |
| HF/MLX shared/unproven cache | 16.573 | NGOÀI; KEEP all; no exclusive ZAIC model proved |
| Other Downloads/tmp/Trash | No further proven deletable target | KEEP unproven items; Trash permission denied |

## Top 20 B files by allocated bytes (unique inodes; hardlink aliases counted once)

| GiB | Path relative to $R |
|---:|---|
| 14.673 | outputs/release/v26-s2-pre/final-build-v279/zac2026_lifemate_v27_s2pre.tar.gz |
| 3.716 | outputs/release/v24-solution1-c21-013-staging-01/context/package/models/llm/model-00002-of-00003.safetensors |
| 3.716 | outputs/release/v28-s82/local-export-v279/release/package/models/llm/model-00002-of-00003.safetensors |
| 3.716 | outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4/context/package/models/llm/model-00002-of-00003.safetensors |
| 3.716 | outputs/release/v27-s3/weights-export-context/package/models/llm/model-00002-of-00003.safetensors |
| 3.716 | outputs/release/v27-g1d-c720/local-export-v279/release/package/models/llm/model-00002-of-00003.safetensors |
| 3.716 | outputs/release/v27-g1d-c720/context-v279/package/models/llm/model-00002-of-00003.safetensors |
| 3.705 | outputs/release/v24-solution1-c21-013-staging-01/context/package/models/llm/model-00001-of-00003.safetensors |
| 3.705 | outputs/release/v28-s82/local-export-v279/release/package/models/llm/model-00001-of-00003.safetensors |
| 3.705 | outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4/context/package/models/llm/model-00001-of-00003.safetensors |
| 3.705 | outputs/release/v27-s3/weights-export-context/package/models/llm/model-00001-of-00003.safetensors |
| 3.705 | outputs/release/v27-g1d-c720/local-export-v279/release/package/models/llm/model-00001-of-00003.safetensors |
| 3.705 | outputs/release/v27-g1d-c720/context-v279/package/models/llm/model-00001-of-00003.safetensors |
| 2.875 | outputs/release/v24-solution1-c21-013-staging-01/context/package/models/asr/model.safetensors |
| 2.875 | outputs/release/v28-s82/local-export-v279/release/package/models/asr/model.safetensors |
| 2.875 | outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4/context/package/models/asr/model.safetensors |
| 2.875 | outputs/release/v27-s3/weights-export-context/package/models/asr/model.safetensors |
| 2.875 | outputs/release/v27-g1d-c720/local-export-v279/release/package/models/asr/model.safetensors |
| 2.875 | outputs/release/v27-g1d-c720/context-v279/package/models/asr/model.safetensors |
| 1.747 | models/hf-qwen3-asr-original/model.safetensors |

## Git archive plan

PRIVATE remote verified; **712 distinct unpublished commits**, 8 original branches (7 need updates), 0 tags, 0 stashes; 7 new archive branches.
Archive: **18,512 file writes + 30 existing tracked deletions = 18,542 entries**; 341,550,280 bytes of file content, below 500 MB including 103,765,257 bytes of audited outgoing historical blobs.

| Archive branch | Entries |
|---|---:|
| archive/zaic-2026-final | 14,803 |
| archive/wt-c-asr | 2,370 |
| archive/wt-lifemate-v25-d | 25 |
| archive/wt-v26d | 16 |
| archive/wt-lb | 562 |
| archive/wt-ship | 515 |
| archive/wt-train | 251 |
Exact paths, sources, hashes, batch IDs and original-branch destinations are in push-list.txt / push-final.json / branch-plan.json in $CL.
Use prepared notebook copies; 256 notebooks have stripped outputs. Preserve the 30 tracked removals with index-only actions under symlinked outputs.
Each commit batch is at most 200,000,000 bytes. Verify clean clones of ALL seven archive branches, not only the main archive.
Omissions: 305,233 records in exclusions-effective.jsonl; duplicate snapshots, dependencies, dataset/trace content, payload notebooks, secret matches and lower-priority generated evidence. Zero unclassified dirty paths.

## Final artifact and recovery

Selected: zac2026_lifemate_v27_c720.tar.gz; 15,758,030,348 bytes; c720 public 58.33 (s82 59.02 failed parity and was not shipped).
MD5: 0e4c5ece0a4a1bda6d18b906c4d00ebb; SHA256: 9b343b8ed9535d9c2958a4c63c0d2743e813b19b41f4d363a09a7cb63cdfe8af.
[Drive copy](https://drive.google.com/file/d/1ySJCFoeZLi_i6mdCg5JTjQ472-KOsTdl/view?usp=drivesdk) exists with matching filename/size; remote checksum unavailable. Local hashes verified; portal submission/test success is unconfirmed.
Drive stays untouched. Default C1 retains the local tar in $CL/retained-artifacts before repo deletion. FINAL-SUMMARY documents Git+Drive recovery and dataset/venv rebuilding.

## Group C — explicit choices; all default KEEP

| ID / item | Observed size | Optional command after approval and Phase 3 |
|---|---:|---|
| C1 final local tar (propose DELETE) | 14.676 GiB | rm -f -- "$R/outputs/release/v27-g1d-c720/final-build-v279/zac2026_lifemate_v27_c720.tar.gz" |
| C2 shared pip cache (propose DELETE) | 0.447 GiB | rm -rf -- "$HOME/Library/Caches/pip" |
| C3 shared uv cache (propose DELETE) | 0.139 GiB | rm -rf -- "$HOME/.cache/uv" |
| C4 shared Docker build cache | 38.53 GB decimal; overlaps image layers | docker builder prune -af |
| C5 shared Python base | 188.4 MB decimal | docker image rm sha256:c8271b1f627d0068857dce5b53e14a9558603b527e46f1f901722f935b786a39 |
| C6 Kaggle credentials | 110,592 allocated bytes; 22 home dirs + 5 regular files + 1 pointer | Exact optional removal and private preservation commands: $CL/COMMANDS.txt, C6 |
COMMANDS.txt contains all literal B image IDs/paths, C commands and default KEEP moves/copies; it is a text plan, not an executed script.
C6 KEEP preserves the five regular files privately (0600) and reconstructs the sixth pointer before removing any parent. No credential content is archived.

## Outside project — measure only, KEEP (top 15; do not sum overlapping parents)

| Path | GiB |
|---|---:|
| ~/Documents/ChatGPT/sc203 | 97.004 |
| ~/taskbar-hero | 49.408 |
| ~/taskbar-hero-cardrpg-a6 | 42.759 |
| ~/taskbar-hero-chain | 39.440 |
| ~/taskbar-hero-cardrpg-look | 28.851 |
| ~/.codex/worktrees/cardrpg-b-puppet-preview | 27.704 |
| /Applications | 26.125 |
| ~/Library/Application Support | 25.655 |
| ~/taskbar-hero-cardrpg-b2 | 23.935 |
| /System/Library/AssetsV2 | 20.528 |
| ~/.cache/huggingface | 16.573 |
| ~/art | 13.667 |
| ~/taskbar-hero-cardrpg-big2 | 12.138 |
| ~/.codex/sessions | 9.902 |
| ~/Documents/Codex | 9.841 |

## Coverage and limits

Reused all 115 original log/source files (464,520,198 bytes); no full-disk scan or large-file hashing repeated. 275 Git repositories checked previously; 8 ZAIC checkouts. All 8 HEAD/status snapshots still match.
Original scan reached at least 4.75 million files; scan-summary.json describes only its resumed tail. Use du maps and reclaim-audit.json for totals. 88 large paths / 59 inodes were hashed successfully.
909 scan exception lines: 631 permission/operation-denied, 273 access-denied, 4 pseudo-filesystem skips, 1 autofs timeout at /System/Volumes/Data/home. Inaccessible areas remain unverified and are not deletion targets.
Two HF cache warnings remain; HF is retained. Three macOS update snapshots remain. Docker.raw (83.833 GiB allocated) is never deleted directly; removing image references may not shrink it immediately.
Protected: all other projects, Developer, Taskbar Hero, SC203, CS252, mlx-benchmark, .kandev, Codex history/config/auth, app/system data, cloud files, unrelated Docker images. Claude history and unrelated audit notes stay.
Before deletion: stage/secret gates per commit, verify all refs and all branch-specific archive paths/hashes, reconcile exclusions/C retention, and recheck processes/lsof. Any failed gate stops cleanup.
