# LifeMate v16.1 — Keep working while jobs run; do not stop with work unfinished

Follow-up to `research/lifemate/codex-v16.md` (written 07/11/2026 ~22:45 VN, after commit `ab81651`). v16 still governs: same goal, same tracks (S1/S2/S3, L1/L2/L3), same decision rule (section 5), same safety rules (section 8). This file changes **how you use waiting time and when you may end a turn**. Save it verbatim as `research/lifemate/codex-v16.1.md`, commit it, and add one line at the top of `V16-NOW.md`: "v16 + v16.1 govern".

The user's instruction for this follow-up: **keep doing useful work while waiting for Kaggle, and do not stop while work is unfinished.** The v16 rule still holds: **do not trade quality for speed** — same scorer, same panels, same gates, same leakage checks, little paperwork.

---

## 1. Do not end the turn while work remains

A turn may end **only** when one of these is true:
- (a) every item in BOARD is terminal (done / failed with the number recorded / waiting only on the user), **and** the work queue in section 3 is empty; or
- (b) the only remaining step needs the user (upload, portal submission, a decision) and you have told them in Vietnamese; or
- (c) the context is close to full — then write `V16-NOW.md` and let the hourly schedule continue.

"All GPU jobs are running" is **not** a reason to end the turn. Use this loop instead:

```
loop:
  1. Re-read V16-NOW.md, BOARD.md, kaggle-claims.json (never act from memory).
  2. Any claim past next_status_after? → check it (check_job.py). Terminal → collect (collect_inference.py), score, decide by v16 §5, record one RESULTS line + one commit.
  3. Any free account (acc8 now; later acc3/acc4/acc6 as they finish) and a runnable item? → launch it (claim lock, ≤3 accounts/job, private + group Editor verified).
  4. Otherwise take the highest item from the work queue (section 3), finish it to a tested state.
  5. Nothing in the queue and no claim due within 10 min? → wait in-turn: `sleep` in chunks of ≤ 9 min (under the tool timeout) until the earliest next_status_after, then go to 1.
```

- Keep exactly the one hourly v16 schedule as a safety net. Do not add schedules, do not use the schedule as a reason to stop early.
- Respect `next_status_after` and the ≥ 20 min check interval for training jobs; waiting is fine, polling faster is not.
- Update `V16-NOW.md` (≤ 20 lines) when a work item or job changes state, not on every loop. Commit only real results or code (v16 §6).

---

## 2. Things found in the current state that must be handled (priority order)

### 2.1 S1 container exits with code 1 — treat as a ship blocker, not a footnote
`cpu-container-01/container.log` ends with:
`RuntimeError: Worker did not exit after SIGKILL; stop this run` raised from `submission_runtime.py:142` (`guard.close()`), container `ExitCode: 1`.
The graders run the container; a non-zero exit or a worker that cannot be killed is a real risk even if predictions were written.
1. Reproduce on CPU with the **production entrypoint** (not only `diagnostic.py`), 2 samples, watchdog raised as before and recorded.
2. Find the cause (e.g. zombie not reaped because the entrypoint is PID 1 with no init, worker blocked in an uninterruptible read, wrong wait/poll after SIGKILL). Check `ps` state inside the container while it hangs.
3. Fix it in the image/runtime so it works **without** extra `docker run` flags the graders may not use (e.g. add a tiny init such as tini as the entrypoint, or reap correctly in `close()`), keep the 30 s watchdog behaviour unchanged, and make sure predictions are flushed before cleanup.
4. Add one test for the fix, run full tests + Ruff, rebuild the image, re-run the CPU container check (expect exit 0), re-export the tar, new sha256. If the package sha256 changes, the running S1 GPU job (acc3, built on `cd468f2d`) still validates the Python code path; record in SUBMIT.md which parts changed and why a GPU re-run is or is not needed (re-run if anything inside the inference path changed).
S1 is **not READY** until the container exits 0.

### 2.2 L2 repair changed 0 of 602 recorded calls
`l2-census/repair-summary.json`: T100 0/185, H150 0/417 changed; census found 18 visible mismatches on H150 (10 on T100). On gold transcripts this may be expected (errors are model errors, not misspellings), but it also means the H150 job on acc6 may show exactly zero change.
- While acc6 runs: on CPU, explain each of the 18 + 10 visible mismatches (why the rule abstained: >1 edit, >20 %, several candidates, wrong entity type, value inside a nested field). Write the counts in `RESEARCH.md` (one short table).
- **Do not retune thresholds on dev-A or on H150 results.** If the analysis shows a clear rule defect (e.g. a field type never checked), fix it using **train sources only**, add a unit test, and fix the new thresholds before any A152 run.
- To estimate whether the L2 A152 job is worth a GPU, you may count (read-only) how many calls the fixed rule would change on the recorded BEST A152 audio traces. This is a description, not a selection: you may not change thresholds based on it. If the count is 0, say so in BOARD and do not spend a GPU on that exact config.

### 2.3 B1/B2 are continuations, not epoch-1 results yet
B1 parent 145/357 updates, B2 204/357. Compute from the saved logs the update rate and the expected number of further continuations to finish epoch 1, and the date epoch 2 could end. If epoch 1 + epoch 2 for one arm cannot finish and be scored on A152 before 13/11, write that in BOARD now and plan epoch 2 for the better arm only. Last training launch stays **12/11 12:00 VN**.

---

## 3. Work queue while waiting (take the top item that is not blocked)

1. **S1 exit-code fix** (2.1).
2. **S2-1 one-command launch:** run `build_public_jobs.py` now, check the two shard notebooks/datasets (634 ids, order, exact pipeline package hash, mount layouts) as a dry run, so that the moment S1 GPU passes you only push. Do not push before the S1 A152 gate passes (v16 §3 S2).
3. **acc8 is idle:** use it for an item whose prerequisites are already met and whose result will be needed anyway. In order:
   - L3 **ASR-only** dev-A measurement (CER + name-slot recall + added ASR time per sample on T4) if the running L3 A152 job does not already produce it;
   - L2 A152 with BEST agent **only if** 2.2 shows the fixed rule changes some calls (the H150 and A152 gates are both still required for promotion; running them in parallel saves time without lowering the bar);
   - otherwise keep acc8 free for S2-1 shards.
4. **Prepare next launches so they start the minute a gate passes:** epoch-1 scoring job (T100/H150 with `scripts/v15_panel.py`) for B1/B2 checkpoints; epoch-2 continuation package for both arms (launch only on T100 > 50.24); combined L2+L3 A152 builder (launch only if both pass). Each builder: CPU test + the four mount layouts check that caught the retry-01 failures.
5. **S1 paperwork that guards the submission (allowed):** `outputs/release/pipeline-03/SUBMIT.md` draft — file name, size, sha256, BTC fields, solution description EN + VI; A30 risk note (BF16 vs FP16, FLA kernels, memory, startup log of dtype/GPU). Fill numbers when gates finish.
6. **B3 preparation (only CPU, no launch):** leakage check script for R3 (549) and R4 entity-swap (3,092) against H150, dev-A, dev-B, validation, public (exact + near-duplicate). Launch stays conditional on v16 L1 step 5.
7. **Research, only for the next lever to be built**, same depth standard as v15 (≥ 3 primary sources incl. one code source, counter-evidence, fit check < 5B / < 6B / 30 s / A30). Likely topics: robust tool-argument normalisation for Vietnamese names; ASR contextual biasing for Qwen3-ASR. Record in `RESEARCH.md` only what changes a decision.

Not allowed as "waiting work": new receipt verifiers, synthetic acceptance tests or runbooks that do not guard a submission file or a promotion; status-only commits; re-running a failed gate hoping for noise.

---

## 4. Quality rules (unchanged, repeated so they are not lost)

- Same scorer, panels and paired bootstrap as v15 §2; promotion only by v16 §5.
- Never select on dev-B, validation or public; public is confirmation only.
- No labels, gold transcripts, final states or hidden env in agent inputs; ASR context = sample's own visible context only.
- Every job: exact package/config/data/checkpoint hashes recorded; a gap > 1.5 points from 29.68 on the package public run is a bug to fix before S1 is READY.
- Tests + Ruff before any commit that changes production code. Mac: one model job at a time, disk ≥ 60 GiB free.
- Never touch acc5 or acc7 T053; never upload to Drive or submit on the portal — the user does that.

---

## 5. Reporting (Vietnamese, ≤ 8 lines, only when it matters)

Report to the user only when: S1 is READY (tar + SUBMIT.md path + sha256), a public file is ready (path), a lever is scored on A152, BEST changes, the S1 exit-code issue needs a decision, or a v16 calendar date will slip. Otherwise keep working and keep `V16-NOW.md` current.
