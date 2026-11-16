V28 DISK OVERRIDE 2026-11-16T11:58:50.767273+07:00: build3781 terminal canceled exit130 for disk. No image. See V27-NOW and disk-cancellation-v28.json. Explicit2image cleanup approval pending; no blind retry. One diagnosed cached continuation only after space restored, archiving old failed build directory first.
V28 OVERRIDE 2026-11-16T11:49:37.252326+07:00: all5primary jobs collected/rawGO; v28 parityGO632exact+2prefixes/P30zero unexplained/notebook317. Explicit user timing acceptance4/66. Use seal-c720-v28.py, checker/c720-seal-v28.py and checker/c720-final-v28.py; v28 full parity receipt. Other build/finish commands below unchanged. Rescue skipped11:30; buses frozen; only M session/oneheartbeat. Never run old seal or old final checker.

# c720 rolling-leader operations

This file supersedes old active commands in README-v279-A-next.md. Authority is
codex-v27-single.md top v27.9/L/2/T, MD5 d39bdb954c184ad13b90953651b429c0.
Read NOW, LANES and LB2A each start; inspect actual receipts and sessions first.
Every new step requires English LEARN plus Vietnamese LEARN-NOTES appended with >>.
Use .venv/bin/python and compile changed scripts. No automatic replay after failure.

Current verified result09:15: local transfer24311 completed exit0 at09:13;
local tensor checker33470 GO09:14:29; materializer25405 completed exit0;
context checker81613 GO09:15:17. All four sessions are closed.16 model files,
11924776957 bytes independently rehashed; context release
cb396f3b4c8bacfcc11e0283dc40988469d30e070ec9279ce2e5995795374212,
2979 source files,14 stages,16 nested references. Native model clones have their
own inodes and link count1. Do not repeat download/materialization/checkers.
Fresh owned refresh71489 completed09:14:44: all five c720 jobs RUNNING,
seven other A accounts idle/reserved; no job is terminal. Mac lock released,
free119.99GiB at09:15:51. No c720 seal/build/archive/C4 yet.

## Verified preparation

Candidate v27lb-g1d-c720-public-01, public58.33, reference
outputs/public/v27.9-mon/15-g1d-c720.jsonl,
SHA256599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a.
Remote export v27lb-g1d-c720-merge-01/version1, manifest3ac25655af76fe5e609c5e30da6f90e217547fba53a555575b3ec0986a2087ce.
VK2 sourcef616445c4b17ac671406813d2f2d62c985e3b3f4; controller453ae9f1,
G1 recovery+date cap3, untranslated_fallback false; alpha1, frozen W-PL all5036e4.
Complete dossier GO14 stages/2395 source files. Attachment fixture GO2496 training
files plus483 unchanged inference files. Independent preparation receipts under
C/v27C-c720-{completion,build,finishing}-preparation-v279.json bind the scripts.
C/v27C-c720-scored-reference-v279.json rebinds12 retained B evidence files.
These are preparation approvals, not GPU parity/image/C4 approvals.

The user-approved deletion of exactly two failed S1/S1b tars is complete. Tombstones,
17 image preservation proof and S2 preservation proof remain. User closed Claude;
actual space128.48GiB at08:51 admitted the one transfer. No further deletion is authorized.
Do not repeat trim/prune or the cleanup plan. Keep80GiB throughout,95GiB before
build/export/import; actual free space must be measured at each operation.

## Local transfer and context

Downloader started08:51, exec session24311, work/v27/download-c720-v279.log.
Never run download-c720-v279.py again. Inspect session, log, collection.json and
mac-model.lockdir before continuing. At terminal success only, run separately:

1. checker/c720-local-weights-v279.py → C/v27C-c720-local-weights-v279.json GO.
2. materialize-c720-v279.py --execute → new context-v279 with native APFS clones.
3. checker/c720-context-v279.py → exact independent context GO.

All scripts above are under work/v27. Each preserves an existing attempt. Context
does not load a model or authorize a build. Never mutate weights through hardlinks.
Use actual receipts to skip already completed steps.

## Fixed GPU selection

Exactly five version1 jobs were launched once, all separately launch GO:

| Job | Account |
|---|---|
| v27b-c720-p50-p0-01 | acc4 |
| v27b-c720-p50-p1-01 | acc12 |
| v27b-c720-p30-p0-01 | acc6 |
| v27b-c720-p30-p1-01 | acc19 |
| v27b-c720-notebook-p0-01 | acc14 |

Each cap10800s/6physicalGPUh, finish_by12:30. Do not change the fixed registry or
launch replacements without full failure diagnosis and separate checked authorization.
Refresh using live-v279-A.py. At each terminal job run collect-c720-v279.py JOB,
then checker/c720-qualification-v279.py JOB. Preserve full terminal logs and every
raw NO-GO. Claims close only through kaggle_claims under its lock; no B claims.

Once all five raw checkers are GO, run aggregate-c720-v279.py, then separately
aggregate-c720-v279.py --checker. These reconstruct raw P50/P30/notebook files,
runtime bindings, kit validation and timing. Never reuse old c360 aggregators.
Both full reviews and timing must pass before sealing. No output reselection.

## Seal, build and qualify exact image

Run each only after its actual preceding GO, sequentially on the Mac:

1. seal-c720-v279.py --execute; checker/c720-seal-v279.py.
2. build-c720-v279.py --execute. Uses CUDA runtime base57026284, unique tag
   lifemate:v27-g1d-c720-vk2-final, Mac lock,95GiB,22:00 deadline; K1 recorded.
3. run-k5-c720-v279.py; separately run-k5-c720-v279.py --checker.
4. checker/c720-static-v279.py --execute.
5. c720-smoke-driver-v279.py; then checker/c720-cpu3-v279.py. The driver temporarily
   sizes the idle VM, runs actual offline3-sample CPU inference and restores it.
   Never run a VM change with another model/build/container active. Preserve any
   partial smoke and diagnose; never restart a model just because a session yielded.
6. export-c720-v279.py --execute. Requires CPU3/K5 GO,95GiB,80GiB throughout,
   global Mac lock; produces K2, compressed tar, hash/gzip receipt and producer K3.

CPU3 is emulated functional evidence; it is not RTX5090/30-second timing evidence.

## Exact archive and final C4

1. checker/c720-tar-scan-v279.py --repo <repository-root> --execute.
2. extract-c720-archive-config-v279.py --execute. It retains the actual config
   member bound by its raw hash, not the scanner's config-summary object.
3. checker/c720-k3-import-v279.py --execute. Independent K3 and exact docker load;
  95GiB required. The corrected bound_config/verify_loaded_config path is mandatory.
4. checker/c720-content-v279.py --execute. Prior S1b vendor classifications apply
   only to exact fingerprints. Any novel unresolved finding needs its own review;
   keep NO-GO and use an explicit new output for any diagnosed continuation.
5. checker/c720-final-v279.py --execute (or --content-review PATH for an explicitly
   reviewed continuation). Requires actual c720 parity,14-stage context,58.33 scored
   reference, CPU3/K1-K5/K5b, two K3 runs, exact archive hashes and zero unresolved
   content. Never create a synthetic receipt to satisfy a missing prerequisite.

No c720 archive can be handed without C4. S2 spare was already handed05:29–05:30,
MD5 374c4b8ef4fe2916f11e34e97844b8cc; do not hand it again. S3 stays NO-GO.

## State and schedule

reconcile-c720-v279.py is safe only before seal; it deliberately refuses a changed
post-seal context hash. After seal, record the actual new stage explicitly, preserving
historical proofs. Do not run old S2/S3 state recorders that restore stale prose.
One ACTIVE15minute A heartbeat; never alter B's. B owns public files/budget/score
and LB2A; A owns Docker. Final selection remains Mon18:00, scores through17:30.
After selection and sealed-image proof, send final P50 request/file binding through
A2LB to B. Target tar18:30 if prebuilt, otherwise21:30, hard22:00; no rebuild later.
