# Rolling leader intake: lane A, v27.9

Authority: codex-v27-single.md top v27.9 and sections L/2/T; MD5
d39bdb954c184ad13b90953651b429c0. This is a source review, not an executable
generic ship procedure or approval of a candidate. LB2A was absent during review.

## Admission and ownership

B publishes the checked candidate in outputs/handoff/v22/LB2A.json. Bind its
candidate_job, public_score, sha256, binding_receipt, timeouts50, t4_slow,
weights_source, export_job and export_status to B's actual evidence. Require
score >=58.15, timeout50 <=1 and T4slow <=70, and the section T improvement over
the last built leader. Keep final_llm unset until18:00. B scores until17:30 and
may update LB2A until18:00. A never writes B's proposal, scores or public files.

Historical public delivery verdicts can encode superseded rules. They are not
current candidate admission: verify the raw identity binding and current B
score/proposal under v27.9. Never revive historical public hold rules.

## Exact export interface

B's retained exports live under .worktrees/lb/work/v27lb/exports/EXPORT_JOB.
Read plan.local.json, preflight.json, source/release.json and the independent
C/v27C-EXPORT_JOB-plan.json. For a completed export also read collected/terminal.json,
collected/release/release.json, merge-result.json, runtime.json, wall-result.json,
release/package/models/llm/merge-receipt.json and
C/v27C-EXPORT_JOB-export-metadata.json. All collected paths are under collected/.
The job/version, plan, raw file pins, exact public hash, checkpoint spec,
base/adapter/ASR pins, alpha1 and merge transform must agree. A soup additionally
binds the second checkpoint, coefficients and training provenance of both parents.

At review, final/c1440/soup(a,b) have remote metadata GO. c720/c1080 have only
plan GO. The table and hashes in the separate intake-review receipt describe
existing evidence only; they do not reapprove these exports or select a model.

Do not invoke B's collect_export.py or retained_export.py from A: they write
B files and claims. Do not invoke collect-s3-weights-r0.py for a new candidate:
it is fixed to acc4/c360 and writes that historical claim. Prepare a new A-owned
candidate-specific downloader only after the actual proposal arrives. It reads
the version-pinned B export, writes a fresh outputs/release candidate directory,
and never modifies B's completed claim. Download only the selected manifest's
listed files. Then a separate checker rehashes actual local tensors and verifies
tensor counts and merge provenance; remote metadata GO is insufficient.

All three completed exports are about11.106GiB including frozen ASR. LLM alone
is about8.228GiB. An independently verified byte-identical ASR can be reused;
do not infer equality from the model name. Measure remaining space after intake:
>=80GiB throughout and >=95GiB before build/export/import. Current free space
does not reserve the later Docker layers and tar. No cleanup is authorized by
this document; use a separately reviewed exact storage plan when needed.

## Source, reproduction and qualification

Keep VK2 source f616445c4b17ac671406813d2f2d62c985e3b3f4 and frozen controller
453ae9f1f3cafd4485cefbbfa2f75db458786f77, W-PL all5036e4 ASR and alpha1.
Use the candidate's scored controller configuration; current G1 candidates use
recovery+date cap3, untranslated_fallback false. The older export source commit
is a merge-tool identity, not the final VK2 inference source.

Adapt prepare-s3-parity-v278.py into a new candidate-specific operation with
new output paths and reference file/spec/export pins. Reuse verified
v26_release_weights.bind_export, source transport overlay/restore and config
validation. Require independent source roundtrip/plan checks before launch.
Do not edit or run historical S3 qualification registries to substitute a model.
Full fresh account inventory/quota and calendar admission follow separately;
bounded heartbeat snapshots do not authorize launches. B accounts require loans.

The G1d c360 reproduction dossier and its checker are also checkpoint-specific.
Bind the new checkpoint's actual training/source/data/resource receipts and
export; for soup, cover both ancestries and the merge. Check the resulting
attachment and leak/content review independently before sealing. Attaching the
dossier must preserve all qualified inference pins. Do not copy its old GO.

Run P50 all634 against the candidate's own scored file, P30 and notebook equality
with actual ToolEnv calls. Separately check raw identities and full parity,
including timing on P50. Preserve all failed and selected outputs. The existing
S3 NO-GO is unchanged; its diagnosis grants no retry or favorable reselection.

## Image and archive sequence

Use the CUDA runtime base and real /code recipe, never FROM an older LifeMate
image. One Mac build/model at a time. New candidate paths, tag, release manifest
and exact evidence pins are required. Do not write through model hardlinks.
Run K1, K5/K5b by producer and checker, offline CPU3, static/content checks,
K2/export/hash and K3 on the final tar, raw layer/source/model scan, independent
K3/import/content review and C4. Every proof binds the same exact image/tar.

The archive_config_v279.py helpers bind actual supplementary image config bytes
and ordered rootfs.diff_ids. The corrected S3 extractor/import/content/final
copies are still S3-specific. Adapt their bindings only for the chosen candidate;
do not reuse raw scan summaries as full image config. Preserve their missing-file
refusals and metadata-content checks. Preparation GO never grants image/C4 GO.

At18:00 choose only under section T with an independently checked binding.
Prebuilt selected image: recheck K3/K5 and hand by18:30. New selected build:
complete parity/C4 and hand by21:30, hard22:00; no rebuild after22:00. Never hand
an unqualified image. S2 is the already-handed C4-approved spare; S3 is rejected.
After the final selected image is sealed, request its P50 public delivery through
A2LB.final_parity_file; B owns delivery. Portal logs are unavailable.

## Source references

- .worktrees/lb/work/v27lb/check_export.py
- .worktrees/lb/work/v27lb/collect_export.py
- .worktrees/lb/work/v27lb/retained_export.py
- .worktrees/ship/scripts/v26_release_weights.py
- work/v27/collect-s3-weights-r0.py
- work/v27/prepare-s3-parity-v278.py
- work/v27/materialize-s3-v278.py
- work/v27/complete-g1d-dossier.py
- work/v27/checker/g1d-dossier-final.py
- work/v27/build-s3-final-v279m.py
- work/v27/checker/archive_config_v279.py
- work/v27/extract-s3-archive-config-v279.py
- work/v27/checker/s3-k3-import-v279r.py
- work/v27/checker/s3-content-v279r.py
- work/v27/checker/s3-final-v279rr.py
