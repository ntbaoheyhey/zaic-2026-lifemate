# W4b continuation commands

Use `.venv/bin/python` from the repository root. All paths below are under
`work/v27/v281/`. Never replay a completed checker or score recorder.

- Public s81 uses `measurements-s81-account-r03/v27b-s81-public-01` (acc19).
  Its acc21 and acc6 preparations are preserved, unpushed history.
- Other public candidates use `measurements/<job>`.
- Exports use `exports/<job>`; s81 was reassigned before any push fromacc15 toacc4.
- `watch_launches.py` is status-only. At actual terminal, run
  `collect_public.py JOB`, then `measure.py KEY`, then separately
  `measure.py KEY --checker`. User handoff requires deliveryGO and current
  scored-file identity <98percent,634validated rows and bindingGO.
- At export terminal, run `collect_merge.py metadata JOB`, then
  `collect_merge.py produce JOB`, then separately `collect_merge.py check JOB`.
  Metadata-only; never download model bodies here.
- Once both public binding and export metadata are GO, `prepare_parity.py KEY`
  binds unchanged VK2 source to that exact public hash and export model manifest.
  Its output is source/templates ONLY. Account/cap finalization, separate checker,
  private input sharing/access and actual fresh admission are still required.
  `parity-registry.json` preregisters five first attempts, no score prerequisite.
- Download model weights and build context only for one candidate after its exact
  user-reported public score reaches58.83, with timing/binding accepted.
- Last score17:30; model freeze18:00. c720 remains the prepared fallback, never
  recheck/repack it. One portal Docker test only for the selected final image.

## Checked continuation added15:38

- Parity host r02 GO/7tests. P50p1/P30p1 use7200s/4physical GPUh;
  P50p0/P30p0/notebook use9000s/5physical GPUh. Latest start17:30,
  finish20:00. Do not shorten again. Reserve existing full physical caps plus
  new cap plus1h, under the claim lock. Unknown/foreign/legacy-mixed claims refuse.
- `parity-account-proposal.json` is quota-based planning ONLY, never admission.
  Same-account pairs are consecutive to retain quota headroom. Exclude14/15/21.
- Per candidate: `prepare_parity.py KEY`, separately `check_parity_source.py KEY`.
  Per actual chosen account: `finalize_parity.py KEY JOB ACCOUNT`, separately
  `check_parity_plan.py KEY JOB`. Before actual assignment use fresh inventory.
- Optional private access diagnosis: `parity_private_grants.py plan KEY JOB`;
  then `apply KEY JOB`; separately `check KEY JOB`. Only saved actual403 grants
  are applied, one attempt per resource. Never replay a partial attempt.
  Preparation5tests/checkerGO. Then original `parity_access.py KEY JOB`,
  separately `--checker`; `launch_parity.py KEY JOB`, then
  `check_parity_launch.py KEY JOB`. Launch serially, no score wait.
- At terminal: `collect_parity.py KEY JOB`, then `check_parity_result.py KEY JOB`.
  Allfive: `aggregate_parity.py KEY`, separately `--checker`.
  Numeric timing is candidate-specific; no c720 exception is inherited.
- Public handoff: `public_handoff.py KEY`, separately `--checker`. Scores:
  `record_score.py KEY EXACT_TEXT`, immediately separately `--checker`.
  Debit only actual user reports. Neither has run for any W4b output yet.
- Allthree14-stage source dossiers complete, separate checkerGO/attachmentPASS:
  `dossiers/KEY/checked`; C receipt `v27C-KEY-dossier-v281.json`.
  Retained training sources exact, actual soup export and every parent included.
- Conditional local route: `swap_policy.py KEY`, separately `--checker` admits
  one currently best reported>=58.83 eligible candidate only. No actual intake,
  weights, context or image exists. Review all available scores before choosing.
  Planning reserves (LLM+22GiB image+15.5GiB tar) and80/95GiB floors stay fixed.
- Host copies: `swap-tools/KEY/` (download/materialize/seal/build/K/CPU3/export),
  checker subdirectory for raw/static/context/archive/C4. Each has19checked host
  scripts and9real missing-prerequisite refusals; C4 checker is
  `checker/KEY-final-v281.py`, with separate final-preparationGO and6tests.
  C4 replaces only score/registry/timing references; never uses c720 approval.
- At18:00: `model_choice.py`, separately `--checker`, recomputes all score gates.
  If c720: original `work/v27/freeze-c720-v28.py`, separately `--checker`.
  If swap: `model_choice.py --freeze-swap`, separately adding `--checker`;
  then chosen route. Build refuses before18:00. C4/handoff still mandatory.
- Old early-final prose is preserved in `candidate-document-history`; a checked
  v28.1 notice now heads both c720 SUBMIT copies and v28-final-summary.
  Archive/image/context unchanged. Do not rerun old document producers.

## Continuation inventory15:49

- Existing public watcher PID53704/session62299 remains active; it logs only
  status changes and stops after one candidate is collected/prepared. Never
  manually duplicate its collection while it is active.
- Quota-only refresh: acc2 9.203h,acc4 12.879h,acc6 11.459h; the proposed
  pairs still fit their fixed full physical caps plus1h. All other proposed
  single-job accounts also fit their respective4/5h cap plus1h at this snapshot.
- Complete read-only inventories onacc2/4/6 found no running GPU sessions;
  only old unsaved notebooks from13November were retained. This is planning
  evidence, not launch admission. Launch still refreshes under the claim lock.
- Refresh logs:capacity-resume-1551.log andacc{2,4,6}-resume-1551.log (filenames
  are labels; exact timestamps are in their inventory/capacity JSON records).

## Planning correction16:03

- Prefer parity-account-proposal-r02.json. Full inventories discovered unmatched
  running GPU sessions onacc11/12; exclude them as well as14/15/21. No foreign
  job was touched. Quota-only planning does not establish usable capacity.
- The15-job plan is conditional onacc18 having>=9physicalGPUh after public.
  If that condition fails, report the gap; never reduce caps or seize an account.
  Prepare both pair jobs through private-access checker before launching either.
- acc1-planning-1600.log is a retained429read failure; one serial retry writes
  acc1-planning-1603-r02.log, which also failed429. No third planning read;
  actual launch must pass the existing bounded-backoff admission. No claim or
  GPU launch exists from these reads, andacc1 has no fresh idle verdict.
