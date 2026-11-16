# v20.5 follow-up: full autonomy, B03 approved (paste into the current chat)

This is an addition to v20.4 (`research/lifemate/codex-v20.md`). Apply it now:
1. Save it as `research/lifemate/codex-v20.5-full-quyen.md`.
2. Add one line to V20-NOW: "v20.5 full autonomy active".
3. Commit.
4. **Launch B03 immediately.**

## 1. B03 is approved by the user (11/11 08:30 VN)

- Run the extra B03 attempt now: **one run, ≤ 1.35 GPU-h**, with the fix you already diagnosed.
- This is the user's explicit approval for the exception you asked about. Record it in BOARD as "USER-APPROVED v20.5".
- G1 then proceeds as soon as its own gate inputs are ready. Do not wait for anything else.

## 2. From now on: you decide; the user does not need to approve operational choices

The user gives you **full decision authority inside v20**. Replace §9 rule 5 (one retry only) and §9 rule 4 with this:

**You decide alone, record it in BOARD with a one-line reason, and act. Never stop to ask.** This covers:
- retries and re-runs after a diagnosed cause: up to **3 attempts per job**, each fixing a different diagnosed cause;
- exceptions to your own sub-gates, process rules or checks that you created yourself (not the v20 gate numbers);
- changes to recipes, data mix, batches, accounts, ordering, the teacher, ASR screens and research pilots that you justify with evidence;
- launching pilots and runs, preparing public files, merging, collecting.

The only limits are these:

| Limit | Value |
|---|---|
| Promotion gate (unchanged) | public ≥ 33.25 (BEST + 0.6, replication rule for +0.6..+1.2), A152 ≥ 34.393463, zero execution errors, S2 disaster limits |
| G-gates (unchanged) | G0 pass rule, G1 H150 gold ≥ 60, G3 acceptance rule |
| GPU | User update 11 November 2026: no global or per-session job-count cap; one per account with live idle/quota checks under the shared claim lock; pilots ≤ 4 GPU-h; a long run ≤ 12 GPU-h only after a passed pilot; total retries for one job ≤ its original GPU cap |
| Calendar | §4 dates; freeze 14/11 12:00 VN |
| Safety (§8) | private Kaggle resources, no test data or labels in training, LLM < 5B and total < 6B, 30 s watchdog, disk ≥ 60 GiB, no spending, no portal submission, no force-push or merge to main, no deleting user data |

**Ask the user only if** an action breaks one of those limits, or is a competition-rule or legality question. In every other case:
1. decide;
2. write one BOARD line, "DECIDED v20.5: what + why + evidence";
3. continue.

If you are unsure between two reasonable options, pick the one that produces a measured result sooner and costs less GPU. A wrong cheap decision you can measure beats a correct question that waits for hours.

## 3. Reminder

- Report to the user only gate verdicts, public-ready files, BEST changes, missed calendar lines, or a true limit breach (Vietnamese, ≤ 8 lines).
- After reporting, **keep working** (§9).
- The Direction memo (§10 R-1) is still owed if it is not done yet.
