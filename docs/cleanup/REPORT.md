# ZAIC / LifeMate cleanup report — 17 November 2026

Completed the approved A/B cleanup; all C resources were retained. No unresolved removal failure or remaining approved deletion root.
Observed at 2026-11-17T01:25:31.549389+07:00. Logs and retained files: `~/zaic-cleanup-2026-11-17/`.
Phase 0 free: **137.399 GiB → 319.586 GiB**; observed net increase **182.188 GiB**.
Approved-manifest free: 136.035 GiB. Immediately before removal: 132.646 GiB; removal-period net increase: 186.941 GiB.
These are df observations, affected by concurrent disk activity, APFS sharing/snapshots and open handles. Group figures below are audited allocations, not independently measured physical gains.

| Removed group | Audited allocation / result |
|---|---:|
| repo/outputs | 119.412 GiB |
| repo/.git | 18.441 GiB |
| repo/work | 17.644 GiB |
| repo/kaggle | 11.295 GiB |
| repo/models | 4.844 GiB |
| Remaining B filesystem: internal/external worktrees, dataset, venvs, caches, documents | 4.551 GiB |
| Docker | 6 approved ZAIC image IDs removed; shared layers/cache retained |

Archived 712 formerly unpublished commits on 8 original branches, plus 9 archive commits on 7 archive branches before this report.
Phase 3: all 15 local branches matched remote SHA, zero unpublished commits; 7 clean independent clones checked all 18,477 file SHA256 values (329,148,306 bytes) and all 30 planned index deletions.
[Main archive](https://github.com/ntbaoheyhey/zaic-2026-lifemate/tree/archive/zaic-2026-final); worktree archives: `archive/wt-{c-asr,lifemate-v25-d,v26d,lb,ship,train}`.
Final fetch/reachability check passed again immediately before deleting the main repo last. Visibility stayed PRIVATE; no force push, PR, merge, remote deletion or tag change.
Mandatory staged safety checks omitted 59 selected entries; verified SHA256-only false positives were narrowly excluded from Gitleaks. Current exact choices: `push-list.txt`, `manifest.tsv`, `archive-safety-adjustments.json`.
Read-only test fixtures blocked the first repo-removal pass; restoring owner write access on 45 owned directories completed removal without sudo.
Verification receipts: `push-verify.txt`, `phase3-verification.json`, `phase4-final-refs.json`; every action is recorded in `actions.tsv`.

Final local tar retained at `~/zaic-cleanup-2026-11-17/retained-artifacts/zac2026_lifemate_v27_c720.tar.gz`; 15,758,030,348 bytes.
MD5: `0e4c5ece0a4a1bda6d18b906c4d00ebb`; SHA256: `9b343b8ed9535d9c2958a4c63c0d2743e813b19b41f4d363a09a7cb63cdfe8af`. Both matched after moving; SHA256 checked again before repo deletion.
[Unchanged Drive tar](https://drive.google.com/file/d/1ySJCFoeZLi_i6mdCg5JTjQ472-KOsTdl/view?usp=drivesdk): filename/size verified previously; remote checksum unavailable. Portal submission/test success remains unconfirmed.
Retained 22 private paths outside deletion roots (0600 files/0700 directories and one reconstructed pointer), including credentials, opaque API responses and two flagged source/evidence files; hashes verified.
Kept all 22 home Kaggle credential directories, pip/uv caches, shared Docker build cache and Python base, 16.573 GiB observed HF cache, other projects, app/system data, Codex history/config/auth, and cloud files.
Docker retained 7 other/C image IDs; no container, volume or build-cache prune was performed. Docker.raw was never edited directly; initial allocated size was 83.833 GiB; allocated size now 22.259 GiB.
3 local macOS update snapshots remain. No snapshots or processes were killed/removed. Apple virtualization read-only descriptors can delay some physical reclamation.
Do not discard the cleanup directory as a whole: it contains the retained final tar and private files. Earlier verification/report clones were removed after their checks; the final report publication and independent verification clones are retained under the user's no-further-deletion instruction.

| Top 10 removed files (unique audited inodes, relative to the former repo) | GiB |
|---|---:|
| `outputs/release/v26-s2-pre/final-build-v279/zac2026_lifemate_v27_s2pre.tar.gz` | 14.673 |
| `outputs/release/v24-solution1-c21-013-staging-01/context/package/models/llm/model-00002-of-00003.safetensors` | 3.716 |
| `outputs/release/v28-s82/local-export-v279/release/package/models/llm/model-00002-of-00003.safetensors` | 3.716 |
| `outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4/context/package/models/llm/model-00002-of-00003.safetensors` | 3.716 |
| `outputs/release/v27-s3/weights-export-context/package/models/llm/model-00002-of-00003.safetensors` | 3.716 |
| `outputs/release/v27-g1d-c720/local-export-v279/release/package/models/llm/model-00002-of-00003.safetensors` | 3.716 |
| `outputs/release/v27-g1d-c720/context-v279/package/models/llm/model-00002-of-00003.safetensors` | 3.716 |
| `outputs/release/v24-solution1-c21-013-staging-01/context/package/models/llm/model-00001-of-00003.safetensors` | 3.705 |
| `outputs/release/v28-s82/local-export-v279/release/package/models/llm/model-00001-of-00003.safetensors` | 3.705 |
| `outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4/context/package/models/llm/model-00001-of-00003.safetensors` | 3.705 |

| Outside project — Phase 1 measurements; protected contents retained (overlap; do not sum) | GiB |
|---|---:|
| `~/Documents/ChatGPT/sc203` | 97.004 |
| `~/taskbar-hero` | 49.408 |
| `~/taskbar-hero-cardrpg-a6` | 42.759 |
| `~/taskbar-hero-chain` | 39.440 |
| `~/taskbar-hero-cardrpg-look` | 28.851 |
| `~/.codex/worktrees/cardrpg-b-puppet-preview` | 27.704 |
| `/Applications` | 26.125 |
| `~/Library/Application Support` | 25.655 |
| `~/taskbar-hero-cardrpg-b2` | 23.935 |
| `/System/Library/AssetsV2` | 20.528 |
| `~/.cache/huggingface` | 16.573 |
| `~/art` | 13.667 |
| `~/taskbar-hero-cardrpg-big2` | 12.138 |
| `~/.codex/sessions` | 9.902 |
| `~/Documents/Codex` | 9.841 |

Only six explicitly approved ZAIC child directories were removed from `~/Documents/Codex`; unrelated contents were retained.
No follow-up is needed for the approved targets. If disk space remains held, review Docker Desktop or close the relevant app when convenient; preserve other Docker images/shared C cache and let macOS manage snapshots.
