# v27.9 lane A operations

Authority: the latest `research/lifemate/codex-v27-single.md` top [v27.9], sections
L/2/T, including the user's model-freeze clarification:18:00 selects the model;
the tar follows at18:30 if prebuilt or21:30 otherwise, hard22:00.
Only the twelve A accounts in `LANES.json` are writable. Public/candidate files and
`LB2A.json` belong to B. Read `LB2A.json` every turn; do not create it when absent.
The existing A heartbeat is active on the current chat; B's heartbeat stays intact.

## Current selected jobs (S2 queue-rescue update)

Mon03:54 current state: both fixed selections have5/5 raw identity checks and all
owned qualification jobs are collected. S3 full producer/checker are **NO-GO**:
580/634 P50,58 unexpected P30 differences,316/317 notebook,5 timeouts50/60 slowT4.
Preserve both `parity-evidence-v278*` directories; never rerun their aggregators.
Selected S3 P50p0 exhausts its lifetime3 worker restarts after4 hard timeouts.
Independent `C/v27C-selected-S3-diagnosis-v279.json` accounts for all54 P50
differences:1 timeout prefix+53 unavailable-model fallbacks. The58 unexpected
P30 cases comprise53 comparisons against failed P50 (43 equal the scored file,
10 are scored-reference deadline prefixes) plus5 deadline prefixes with P50<27s.
Notebook/CLI differs at one hard-timeout boundary (8 versus7 calls, equal state).
This diagnosis grants no retry, source/gate change, parity or image approval.

S2 full producer/checker **GO** at03:51:634/634 P50,0 unexpected P30,317/317
notebook,0 timeouts50/48 slowT4. Parity sha256 begins a994057f; independent receipt
`C/v27C-S2-full-parity-v278.json`. Context sealed03:52; separate seal checker
GO03:53, sealed release56e942e86c65597d7c17524eab9db64bb7ff8adca94e32c7541d6d0a83abe37c.
`build-s2-fallback-v279.py` completed03:59:52, exit0/K1 PASS. Exact image
`sha256:59895c18a4a648bb5285d15b35ada03797b84218e4781e9c9b5a39729d607480`.
Final K5/K5b producer/checker GO04:05 and independent static GO04:11
(5,954,729,216 conservative total parameters,1764 context files).
CPU3 driver session10483 finished04:46:07, exit0; VM restored04:46:24.
Separate CPU3 checker GO05:00 reexecutes9 actual ToolEnv calls across3 samples,
verifies exact image/offline/readonly input and restored live VM. Do not rerun.
Export session77321 exited0 at05:07; gzip/K2/producer K3 PASS on15755159447bytes,
MD5 `374c4b8ef4fe2916f11e34e97844b8cc`. Independent raw tar scan completed05:10:
29 layers,1747/1747 source pins,16/16 model files; no extras/missing/unlisted blobs.
Independent K3/import is active; log `work/v27/checker/s2-k3-import-v279-0510.log`.
Observe exit before content classification of840 raw matches and final C4.
Preserve archive/logs; no C4/ship approval yet. Fixed registries are unchanged.

The following selection and original-job chronology is retained as history;
the checked state above supersedes all earlier running/queued counts.
S3 retains checked P50p1/P30p0 from attempt02. Its selected P50p0/P30p1/notebook
are preregistered attempt03 queue rescues in `qualification-rescue-v279/receipt.json`
(P50p0 and notebook on acc4, P30p1 on acc12). The original three attempt02 jobs
stay untouched and their late outputs are diagnostic only. Read saved push receipts
before any action; never rerun the queue wrapper. The notebook cap is10800s,
matching P50; all three caps are6 physical GPU-hours. Two acc4 sessions require
full physical running caps plus the new cap plus1h in fresh locked admission.

S2 now selects P50p0 attempt02/acc11 and P50p1 attempt02/acc6, two fixed queue
rescues in `outputs/release/v26-s2-pre/qualification-rescue-v279/receipt.json`.
Complete original inventories (91/22 notebooks) confirmed over2h QUEUED without
any observed start. Both original P50 jobs remain diagnostic, untouched. Both
saved pushes have independent GO in `C/v27C-S2-rescue-launches-v279.json`, with
physical quota requirements7h/13h including the reserve; never replay the wrapper.
S2 retains both checked original P30 shards and notebook attempt02 on acc14.
Notebook attempt01 failed after271/317 at5400s; the checked10800s/6GPUh retry was
submitted23:25 and observed RUNNING23:27. Its separate retry registry is preserved.
At Mon01:13 notebook attempt02 completed; collection and independent raw checker
GO at01:14 confirm317 rows and4 unchanged executed cells, wall6018.610s/10800s.
S2 had3/5 selected raw checks at01:13; its selected P50p1 subsequently completed
and passed the01:30 raw checker. Full notebook/CLI equality awaits selected P50p0.
Acc14 is idle with13.175h observed quota; reserve it for a checked swap or diagnosed
repair, preserving all active fixed selections and avoiding duplicate launches.

For both kinds use `collect-qualification-v279.py JOB`, wait for its process exit,
then separately `checker/qualification-v279s.py JOB`. Use
`aggregate-qualification-v279s.py S3` (or `S2`), then separately `--checker`.
These bind the selected registry and independent plan-review hashes. The older
aggregators use superseded job sets. Never overlap two claim-mutating operations.
The S2 P30p0 collector's lock-timeout was recovered from its saved collection,
without another download, by `close-collected-s2-p30-v279.py`.

The S2 context checker now has GO on1745 source files/16 model files. The nested
flags interpretation was corrected in S2 and S3 static/final checkers; receipts
`C/v27C-config-schema-v279.json` and `C/v27C-selected-operations-v279.json`
supersede only the affected operation hashes in earlier preparation receipts.
Use `checker/s3-final-v279r.py --execute` at final C4; it binds the selected rescue
registry. Its missing-evidence guard returned2 with no mutation or image approval.
S3 seal/build/K5/CPU3/export instructions below otherwise remain applicable.
`C/v27C-S2-operations-v279.json` supersedes selected raw/aggregate routing hashes:
ten actual selected-job routes and two aggregate selections passed independently.

Use `.venv/bin/python`. Compile every operation before running it. Add the English
LEARN entry and append its Vietnamese LEARN-NOTES line before a new step. Preserve
all failed attempts, terminal logs, source evidence and scored artifacts.

## Fresh state

Run `work/v27/live-v279-A.py` for A-only claim/quota refresh; it records observations
through `scripts/kaggle_claims.py` and preserves other claims. This is not a complete
launch-admission inventory. The current account table is in V27-NOW. Never replay
an existing push. Collect terminal jobs with `collect-qualification-v279.py JOB`,
wait for completion, then separately `checker/qualification-v279s.py JOB` for
selected qualification jobs. The two old-source attempt01 diagnostics on
acc5/acc6 cannot qualify VK2 and are not listed in the corrected-source checker.
Retain their raw output separately if they finish; never feed them to that checker.
For these two old-source jobs only, use compiled
`checker/old-source-diagnostic-v279.py JOB` after collection. P30p0-01 was collected
at01:43 and separately verified317 rows at01:45, explicitly VK2-ineligible.
Its diagnostic receipt has a distinct `-diagnostic-only.json` suffix. Never replay
an existing checker receipt. Old-source P50p0-01 was collected and independently
verified317 rows at01:58, explicitly VK2-ineligible. Original S3 notebook02 was
collected as ERROR/NO-GO (253/317,wall5319.548s/cap5400s); its selected notebook03
already passed, so no retry is needed. Original S2 P50p1-01 is collected/raw GO
317/317,retained diagnostic only; selected P50p1 stays attempt02. All three claims
were closed through the helper. Current bookkeeping evidence is
`work/v27/heartbeat-results-20261116T021352.json`; no full parity or image approval.
Original S3 P50p0-02 subsequently completed and was collected/checked at02:13:
317 rows,316/317 exact,2 timeout50/53 slowT4. The separate diagnosis receipt
`C/v27C-original-s3-p50p0-02-diagnosis-v279.json` explains its sole mismatch as
a measured watchdog stop after48.5s work, retaining7/8 executed-call prefix with
equal state hash. This remains excluded diagnostic evidence; selected03 is still
RUNNING and unchanged. Do not transfer this explanation to an unobserved selected
result or treat raw identity GO as full parity/ship GO. Original S2 P50p0-01 was
also collected and independently checked at02:28:317/317 exact,0 timeout50 and
47 slowT4. It stays diagnostic; selected S2 P50p0 remains02/acc11. No original
diagnostic job is left running; only the three missing selected jobs remain.

After collection and independent raw checks, run compiled
`record-owned-progress-v279.py work/v27/live-v279-A/<stamp>/summary.json`.
It verifies fixed-registry checker/collection bindings and records dynamic progress
without granting full-parity/image approval. For a refresh that timed out only at
the shared lock, preserve its complete log and apply its retained snapshot with
`apply-owned-snapshot-v279.py` once the lock is free, then collect and record.
The recorder requires an APPLIED receipt for that recovery, updates the latest
snapshot pointer using the actual observation time, and never writes claims.

For each corrected set, aggregate using `aggregate-qualification-v279s.py S3` (or
`S2`), then separately with `--checker`. Full P50/P30/notebook evidence is required.
If an actual difference occurs, diagnose the raw evidence before using the prompt's
allowance for at most three explained P50 differences. No new inference changes.

## S3 finishing order

1. `seal-s3-v279m.py` is read-only readiness. `--execute` is permitted only after
   producer/checker complete raw parity GO and timing within the ship gate.
2. `checker/s3-seal-v278.py` independently re-derives the sealed context.
3. `build-s3-final-v279m.py` builds from the fixed CUDA base; requires95GiB.
4. `run-k5-final-v278.py`, then the separate `--checker` invocation. These must
   reach the sealed production entrypoint and recheck all train-derived ToolEnv
   hashes. Preseal K5/K5b results do not satisfy this step.
5. `s3-smoke-driver-v279m.py` temporarily sets32GiB RAM/8GiB swap, runs real offline
   CPU3 through `/code/predict.sh`, captures raw container metadata, and restores
   settings. It requires an idle Docker VM and the single Mac model lock. Then
   `checker/s3-cpu3-v279.py` independently replays actual ToolEnv calls and validates
   output, exact image, readonly input mount and restored live VM settings.
6. `export-s3-v279m.py`: K2 stream,95GiB pre-export guard, gzip/hash, producer K3.
   Its archive and receipts go into `outputs/release/v27-s3/final-build-v278/`.
7. Run `checker/s3-tar-scan-v279.py --repo <repo> --execute` to independently stream
   all exact archive layers, rehash every source/model file and retain raw candidate
   matches. Without `--execute`, it only reports readiness. Then run
   `checker/s3-k3-import-v279.py --execute`: fresh full hashes, independent K3 and
   docker load, with95GiB before import, bind the archive rootfs/config to the exact
   final K5/K5b image ID. Both scripts preserve earlier evidence; do not retry an
   existing output without diagnosis. Missing-artifact execution probes passed
   at22:20 without mutation. These receipts alone do not grant C4 or ship approval.
8. Run `checker/s3-static-v279.py --execute` on the sealed exact image: independently
   count F16 tensor elements and payload spans, rehash pinned source files, check
   complete context inventory, scan for evaluation payloads/host paths/notebook
   outputs, and verify offline configuration. Its missing-seal execute probe
   exited2 without mutation at22:34; successful static review is still pending.
9. Run `checker/s3-content-v279.py --execute` after the raw scan, independent
   K3/import and static review. It reuses only hash-identical vendor classifications
   from S1b, accounts for exact declared model files, and compares image metadata
   literals to the retained vendor evidence. Any new match produces NO-GO and an
   unresolved list. Preserve that report; inspect each actual new match before a
   new reviewed attempt. See `README-s3-content-v279.md` for the manual-review
   schema and distinct output path. Never use a broad path/category allowlist.
10. Run `checker/s3-final-v279r.py --execute` only when every prerequisite exists
    (pass `--content-review PATH` if step9 produced a later reviewed attempt).
    It rehashes the actual archive, binds the imported image to K1-K5/K5b, verifies
    raw qualification collections and parity, CPU3, content, parameters, eligibility,
    source test logs and the scored G1d-first reference. C4 GO is for S3 fallback;
    it does not select Monday's final model. Then write SUBMIT.md with exact MD5,
    image ID, K3/K5 bindings and limitations before handing the fallback to the user.

The content/C4 scripts compiled and passed a separate preparation checker:
13 synthetic classification boundary checks and2 missing-artifact execution probes
returned the intended refusal without changing the context or creating C4 approval.
Receipt: `C/v27C-S3-C4-operations-prepared.json`. Successful real-archive paths have
not run yet; this preparation GO must never be substituted for actual C4.

Operational checks in `C/v27C-S3-operations-v279-model-freeze.json` establish
preparation only. Earlier v279 receipts remain historical; use the v279m scripts.
The missing-parity negative check returned exit2 and left context bytes unchanged.
Successful final seal/build/CPU3/export paths remain unexecuted; never infer GO.
`readiness-v279-model-freeze.py` rehashes prepared scripts and reports missing receipts without
changing any context. Inference commit remains `f616445c` with2199 tests/48 skips
and Ruff PASS already checked. These new operation scripts change no image source.

## S2 finishing order

After complete selected raw parity (producer plus checker), use
`seal-s2-v279.py --execute`, then separately `checker/s2-seal-v279.py`.
These use the independently checked `context-v279` F4 dossier and recovery-only
cap3 policy. With S3 explicitly rejected, use `build-s2-fallback-v279.py`, already
started03:53:58. Its separate route checker `C/v27C-S2-fallback-route-v279.json`
verifies the exact S3 NO-GO/S2 GO bindings and14 negative cases; all other build
bytes/guards are unchanged. The original `build-s2-final-v279.py` is preserved
for history. Require an idle Docker VM, no Mac model lock,95GiB, and22:00 cutoff.
`run-k5-s2-final-v279.py`, then separately `--checker`, tested the exact final image
and completed with GO04:05. Seal/build/K5 are complete; do not replay them.
Distinct S2 receipts use `seal-v279/` and `final-build-v279/`.

The existing `s2-smoke-driver-v279.py` completed04:46 with VM restored, and its
separate `checker/s2-cpu3-v279.py` passed05:00. Neither is replayable.
`export-s2-v279.py` completed05:07 after fresh95GiB admission; K2,gzip/hash and
producer K3 passed. Do not replay the export wrapper. The raw tar scan below is
also complete; independent K3/import is active and must exit before content/C4.

After export, run these separate checkers in order:
`checker/s2-tar-scan-v279.py --repo <repo> --execute`,
`checker/s2-k3-import-v279.py --execute`,
`checker/s2-content-v279.py --execute`,
then `checker/s2-final-v279.py --execute` (optional `--content-review PATH` for a
later reviewed content attempt). Keep every failed attempt and inspect actual
unresolved content; the S3 manual-review schema applies with S2 receipt names.
The static checker already passed04:11 on the exact sealed image; retain
`C/v27C-S2-static-v279.json` and do not rerun its existing output.

S2 final C4 binds the fixed rescue registry, exact raw plan/notebook hashes, F4
context/dossier and CN4 reference55.62. `C/v27C-S2-scored-reference-v279.json`
rechecks17 retained evidence files and6 wrong-contract cases; it creates no new
public output or measurement. Public files and delivery remain lane B's.

Preparation receipts `C/v27C-S2-operations-v279.json` and
`C/v27C-S2-archive-operations-prepared-v279.json` cover selected routing,8 wrong
config rejections, unchanged content classification logic and5 missing-evidence
refusals, with both contexts unchanged. Real seal/build/K5/static now have their
own successful receipts; CPU3,export and independent raw scan also passed.
Independent K3/import is active; content/C4 remain pending.
Preparation grants no image/archive/C4 approval.
S3 was rejected; S2 now advances as the independently qualified fallback.
Never substitute S3 production evidence for S2 evidence.

## Calendar

S3 seal target Mon04:00, hand after C4 GO by06:00 as fallback. S2-pre builds after
S3 succeeds or is explicitly rejected, seal10:00/hand11:00. Lane B scores through17:30 and may update LB2A
until18:00. A checked LB2A leader qualifies at public>=58.15 and scored timing<=1
timeout50/<=70 slow T4. Build a rolling leader immediately when it improves the
last built leader by>=0.5; target full parity/seal/C4 within about4h. Only one Mac
build at a time; keep at most two sealed leader images besides S3. Delete only
superseded unsealed images; preserve S1b, S3, the current leader and sealed archives.

At Mon18:00 freeze `final_llm`, independently verifying its binding. If its image
is already sealed with parity/C4 GO, recheck K3/K5 against its MD5 and hand by18:30.
Otherwise build immediately from checked pre-exported weights, run complete parity
using A accounts and B accounts after B records the loans in LANES.json, then seal
and hand by21:30. At hard22:00, if the chosen image is still not fully sealed with
parity/C4 GO, hand the last fully sealed leader or S3 and report the fallback.
No rebuild after22:00. A asks B through A2LB to hand the final image's exact P50
file after the final seal. B owns the Sun12/Mon20 public allocation and all public
deliveries. The portal has no container logs; final-image K5/K5b remains mandatory.

Disk at22:02:109.29GiB; reserve95GiB before build/export/load,80GiB at all times.
An S3 archive will reduce this headroom materially. Recheck live before S2-pre;
never delete protected S1/S1b/sealed archives or claim already removed B22 bytes.

Mon00:39 storage review: `C/v27C-storage-outcomes-v279.json` independently confirms
four S1b model paths are byte-identical after sharing canonical S1 hardlinks;
32 model-path checks,16 image IDs and both archives stayed valid. S1b had been
created with `cp -cR`, so physical capacity reclaimed is **zero**, despite11.09GiB
logical duplication. These paths are immutable; never edit through their links.
The separate S2 ASR hardlink plan is **NO-GO**: its two preparations failed before
any plan/model mutation (macOS Python lacks `os.listxattr`; native `xattr` then
found S2's `com.apple.provenance`, absent on S3). All four S2 ASR links/hash were
unchanged at that observation. Preserve both logs; do not rerun this hardlink plan
a third time. Free space was107.36GiB before the successful clone method below.
No capacity, seal, image, archive or C4 approval follows from this storage review.

Mon00:48 storage update: a distinct native `clonefile` + metadata-only `copyfile`
method passed a64KiB pilot and separate checker before its actual application.
It preserves S2's exact mode/mtime/flags/xattrs/ACL on an independent inode while
sharing S3 data blocks. The four S2 ASR paths remain present and byte-identical;
both pre/post checks rehashed80 model paths, verified unchanged S3 canonical,
16 image IDs and2 archives. Receipt `C/v27C-S2-ASR-storage-clone-v279.json` is the
exact independent postcheck. Observed free space increased2.8769GiB to110.10GiB.
Application and temporary-candidate cleanup are complete; never rerun
`clone-s2-asr-v279.py --execute`. All failed hardlink attempts remain retained.
S1b's earlier storage conversion still reclaimed0GiB. Use live95GiB admission
before every build/export/import; this storage check grants no image/C4 approval.

Mon02:07 storage update: the separate S1/S1b ASR clone preparation passed its
independent precheck (80 model paths,16 images,2 archives), but fresh free space
rose externally to130.77GiB before any original replacement. The preparation was
deferred and only its temporary candidate removed. All four original paths and
metadata remain unchanged. `work/v27/s1-asr-clone-v279/deferred.json` records this;
no capacity gain is attributed to lane A. Do not run `clone-s1-asr-v279.py --execute`
against this retired candidate; any future need requires new preparation/review.
No new source, model, image, archive, parity or C4 approval was produced.

Mon04:12 storage update: completed S2 build briefly left80.50GiB. Exact private
build-context cache removal was independently checked; host discard later
recovered about11.125GiB. The obsolete v22 c1178+ASR2 image and its stopped OOM
container were retired under the existing15:13 user-approved supersession;
current16 image tags/IDs and both sealed archives remain checked, with legacy
inspect/log/tombstone retained (`C/v27C-retired-v22-image-cleanup-v279.json`).
A **new** S1/S1b ASR clone plan at `work/v27/s1-asr-clone-v279-fresh-0410/` then
passed independent pre/post checks of80 model paths and all metadata, recovered
2.875GiB, and finished at110.93GiB. Receipt
`C/v27C-S1-ASR-storage-clone-v279f.json`. Do not replay this completed clone or
the retired02:06 plan; never modify model bytes through shared hardlinks.
The old S2 clone remains complete. Keep95GiB before export and independently
again before tar import; current headroom must be remeasured after CPU3 restores
the VM. No further cleanup mutation while the Mac model lock is held.

## Shared-lock recovery

The22:38-22:39 owned snapshot completed all12 provider reads, but its original
claims synchronization timed out while the shared lock was occupied. The full log
is preserved in `live-v279-resume-2240.log`. At22:41,
`apply-owned-snapshot-v279.py` applied that retained snapshot under the normal
helper lock with no provider re-query and no B claim change. It skips observations
older than a current claim and leaves a receipt beside the snapshot. Never remove
another lane's live lock or repeat a saved push to recover a state refresh.

Active `A2B.v27_shipping_plan` now uses the corrected §T times and points to B's
budget file; the old active budget field was removed. Separate receipt
`C/v27C-A2B-active-v279.json` verifies the interfaces and the sole A heartbeat.
The first producer failed before writing because unset selection keys are absent;
the preserved attempt02 uses an unset check and keeps `final_llm` unselected.
