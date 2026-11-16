# s82 actual continuation

19:32 completed qualification: all five s82 raws are collected and separately GO
for provenance; unchanged full aggregate producer and separate checker both NO-GO.
P50 578/634 exact+3permitted prefixes+53nonpermitted; P30 66unexpected;
notebook317/317;5timeouts@50/57slow. s82 W2 producer/checker complete:634P30samples,
0hard kills/0worker restarts/0model_unavailable. Preserve all receipts and weights;
do not replay any s82 stage or start context/build under the failed existing gates.
Eleven of fifteen jobs are reviewed; wait for remaining s81P50p0/P30p0 and
s83P30p0/P50p1 before final choice/freeze. The preparation route below is historical
and remains conditional on qualification; no model has been selected.

Latest user instruction17:41 overrides an automatic18:00choice: wait for all fifteen
already launched parity submission jobs to become terminal, collected and independently
raw-reviewed. The real registry has20 entries; optional s84's five unlaunched jobs are
excluded. Guard preparation r02 GO/8tests, receipt v27C-v281-wait-submissions-preparation-r02.json.
No terminal watcher remains active as of18:08. Session70674 exited on
RemoteDisconnected; its one diagnosed restart99041 subsequently exited on TLS EOF.
Both logs are retained (parity-watch-r02/r03.log); no terminal collection occurred.
Do not loop-restart the watcher. HTTPS reachability recovered; the proven one-pass
watch_launches.py with fresh clients succeeded18:07 (11RUNNING/4QUEUED; all5s82RUNNING).
Use that status-only route on the existing15minute heartbeat, then manually execute
the already checked terminal collection/raw-check steps. See current-operations.json.

Authority: `research/lifemate/codex-v28-single.md` [v28.1].
18:28 update: s82 P50p0 raw binding GO but262/317 exact; four hard kills exhausted
three restarts, followed by56model_unavailable samples(53of55mismatches in this tail).
See s82-p50p0-diagnosis.json. Context is deferred pending full qualification; no
timing-only exception can authorize these identity failures. Continue all15jobs.
Final choice now also requires the existing independent full-parity GO for any
score-eligible challenger.19tests/separate qualified-choice-preparationGO; original
scripts preserved. Do not rerun earlier preparation checkers against revised code.
Exact public score59.02000, public SHA2569214fe1010ce01308aab1f06b3e055ec9d1fa1b04a0a182c6bf5876ba8174d8c.
Intake producer/checker GO. Scores for all three candidates already recorded and checked;
Monday13/20 remains. Never replay any score recorder or completed stage/checker.

All fifteen soup parity first attempts launched before17:30 with separate launchGO.
See current `status-*.json` and claims for status; a queued status is not execution.
s82 five jobs: P50/P30p1 onacc18; P50/P30p0 onacc6; notebookp0 onacc3.
Keep full fixed caps, first-attempt selection and20:00 finish deadline.

## Local transfer completed; context waits for disk

The exact approved S1 cleanup is DONE, separate preservation checkerGO, actual32.36GiB
recovered. No additional deletion is authorized. Evidence: `s1-space/`.
Downloader's first attempt session17796 failed before model-byte transfer because the
candidate release parent did not exist. Full log retained as `s82-download.log`.
Only that empty parent was created; the checked downloader is unchanged.
One diagnosed retry: session7391, `s82-download-r02.log`, exited0 at18:16.
Collection receipt at18:15:42 records11,924,777,077 model bytes.
Separate local-weights checker GO at18:16; do not rerun it or the downloader.
The transfer released the Mac lock. Free space fell to90.29GiB during unrelated
machine activity; user confirmed Claude/large tasks stopped and Claude exited,
but free space was only91.17GiB at18:20. No context/materialization attempted.
Wait for full qualification and at least95GiB before materialization. No additional deletion is authorized.

Use repository `.venv/bin/python`. Scripts below are under `swap-tools/s82/` unless
explicitly named otherwise. Run each only once after the preceding actual receipt.

1. DONE/GO: `checker/s82-local-weights-v279.py`.
2. `materialize-s82-v279.py --execute`, then separately `checker/s82-context-v279.py`.
3. Local context is qualification-only; do not seal until full raw parity GO.

## Terminal parity and18:00 selection

For each exact terminal job: host `collect_parity.py s82 JOB`, immediately followed
by separate `check_parity_result.py s82 JOB`. Preserve raw failure reports/logs.
When both P30 raws are checked, host `w2_s82.py`, separately `w2_s82.py --checker`,
records candidate-specific worker-loss counts without changing production source.
Allfive raws GO: host `aggregate_parity.py s82`, then separately `--checker`.
Timing exception for c720 does not transfer. Numeric gate is ≤1timeout@50 and
≤70T4samples>27.5seconds. Any s82 exception needs a new actual user decision and
separate implementation/receipts before using it; current scripts require numericGO.

NEW user instruction17:41: wait for all fifteen existing parity submission jobs to
finish and be collected/raw-reviewed before choosing. The checked submission_wait.py
guard blocks choice and freeze while any remain pending.18:00 is only the earliest
allowed time, never an automatic freeze. Then host `model_choice.py`, then `model_choice.py --checker`.
For selected s82: host `model_choice.py --freeze-swap`, then separately
`model_choice.py --freeze-swap --checker`. This freezes model binding, not C4 readiness.
Never modify frozen LB2A/A2LB/V27B-NOW. The targeted final fields live in A2B.json.

## Seal and exact image

1. `seal-s82-v28.py --execute`, then `checker/s82-seal-v28.py`.
2. `build-s82-v279.py --execute`: requires selected18:00 binding, sealGO, idle Docker
   and ≥95GiB. K1 is part of this build. Keep80GiB throughout all stages.
3. `run-k5-s82-v279.py`, then separately `run-k5-s82-v279.py --checker`.
4. `checker/s82-static-v279.py --execute`.
5. `s82-smoke-driver-v279.py`, then `checker/s82-cpu3-v279.py`.
6. `export-s82-v279.py --execute` (≥95GiB; actual archive, hashes, producerK3).
7. `checker/s82-tar-scan-v279.py --repo <repository-root> --execute`.
8. `extract-s82-archive-config-v279.py --execute`.
9. `checker/s82-k3-import-v279.py --execute` (≥95GiB; independent load/K3).
10. `checker/s82-content-v279.py --execute`.
11. `checker/s82-final-v281.py --execute`: exact s82 C4, no inherited c720 acceptance.

All logs/partials remain after any error. Diagnose the complete log before one retry;
never restart a build/model just because its exec session yielded.
Build tag `lifemate:v28-s82-vk2-final`; release root `outputs/release/v28-s82`.
Frozen sourcef616445c; controller453ae9f1 recovery+date cap3, untranslated fallbackfalse;
W-PLall5036e4/alpha1. The already completed source full-suite/Ruff receipts remain pinned.

## Final handoff

Only after actual freeze and C4: host `final_handoff.py`, then separately `--checker`.
It writes archive-folder FINAL-SUBMIT-v281.md and the final summary. Hand exact archive
path/bytes/MD5/SHA256 and measured parity, plus K3/K5 verdicts. No RTX5090 timing claim.
Target21:30; hard22:00. If selected swap lacks on-time C4 at22:00, host `hard_fallback.py`
and separate checker choose the preserved c720 archive. No repack/recheck of c720.
One portal Docker test today, selected final only; the user uploads/submits.
Keep this chat's15minute heartbeat active until portal result or23:59.
