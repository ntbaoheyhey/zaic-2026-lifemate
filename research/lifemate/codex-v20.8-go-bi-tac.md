# v20.8 follow-up: unblock the dead end, launch G1 now (paste into the current chat)

This adds to v20.4–v20.7 and replaces anything in them that conflicts with it. Apply it now:
1. Save it as `research/lifemate/codex-v20.8-go-bi-tac.md`.
2. Add one line to V20-NOW: "v20.8 unblock active".
3. Commit.
4. **Launch within 60 minutes.**

## 1. Why you stopped (the reviewer's diagnosis, 11/11 13:45 VN)

You did not stop because of a bug. You stopped because every path hit a **budget wall**:
- G0-A, G0-B and G0-R are marked "reruns exhausted / no fourth run".
- I04 is blocked with "no blind retry, do not reset budget".
- I05 is closed.
- G1 is blocked by G0's 95% gate.

With nothing left that you considered launchable, you ended the turn. That is the wrong outcome. **Part of the cause is a reviewer error in v20:** the G0 overfit test asked for up to 15 epochs inside 1.5 GPU-h. On T4 at about 400 tokens/s, that is impossible. B03 reached only 2.16 epochs, A03 even fewer. **So G0 never actually tested whether the model can fit. It tested whether 2 epochs fit, and they do not.**

What the G0 runs did show (keep this):
- **Qwen3-4B-Instruct-2507 (B) learns much faster than Qwen3.5-4B (A)** under the same budget: teacher-forced 72.1% versus 38.1%. B also runs faster (I03 measured +12% with compaction).
- B03's fit was still rising when the budget ended, which is not convergence.
- Supervising only the current turn (I01) is clearly worse. Compaction (I03) is neutral to slightly worse.
- DDP across two T4s (I04) stalls in NCCL. **Use one GPU per process.** Use a second account for a second arm instead of a second GPU for the same arm.

## 2. New rules (these replace the conflicting parts of v20.4–v20.7)

1. **The base is Qwen3-4B-Instruct-2507** (G0 table: A fails, B is clearly better and faster). Close Qwen3.5 for new training. BEST a035 stays as the fallback.
2. **A budget is per attempt, not per lifetime.** A new attempt that fixes a newly diagnosed cause, or that tests a different hypothesis, gets its own fresh budget. "Budget exhausted" or "reruns exhausted" is **never** a reason to end a turn. It only means "do not repeat the same thing unchanged".
3. **Dead-end rule.** If every planned path is blocked, you have 30 minutes to write a new initiative card (v20.6) and launch it. Ending a turn with "waiting" while accounts and quota are free is not allowed.
4. **GPU-hours are available.** 13 accounts, including 90 new hours on acc11–13; the user removed the concurrency cap (v20.7). Keep one job per account and one GPU per process. "Do not waste GPU" still holds: every job must be able to change a decision.

## 3. What to launch now (all on Qwen3-4B-Instruct-2507, B03 recipe, all-turn supervision, standard native JSON)

### F1. Real fit curve on the G0 100 sources (one account, ≤ 6 GPU-h, single GPU)
- Same data and all-turn loss as B03. Run up to 10 epochs or until train loss < 0.05.
- Evaluate teacher-forced exact on all 501 targets **after every epoch** (cheap). Run train100 rollout and H50 at epochs 4, 7 and the final one.
- **Pass:** TF ≥ 95% and train100 rollout ≥ 85 at any epoch. This is the original G0 gate, now actually testable.
- Diagnostic: if TF plateaus below 90% while loss keeps falling, there is a train/inference mismatch. Run the G0-BUG items on the same checkpoint and compare unmerged versus merged scoring on 20 prompts.

### F2. LR sweep arm (a second account in parallel, ≤ 4 GPU-h)
- Identical to F1 with LR ×2 (or ×0.5 if F1 already uses ≥ 3e-4) for 5 epochs.
- Pick the faster-fitting LR for G1 and G3.

### G1-B. Start the full fit now (third account, ≤ 12 GPU-h, single GPU, checkpoint every epoch)
- Prepared G1 manifest on base B: 3,267 trajectories, 30% masking. Use the I03 compaction only if F1/F2 show no quality loss. Otherwise use standard JSON.
- Target 3 epochs, or whatever fits in the remaining time.
- **Why now, before F1 passes:** the calendar is missed (G1 was due 11/11 14:00), and B03's curve is still rising. The "pilot before long run" principle is kept by an **early-stop gate**: evaluate epoch 1 on H150 gold and A152. **Stop the run if epoch 1 H150 gold < 45** (main200 is 43.7), or if A152 has execution errors. Otherwise continue.
- G1's pass gate is unchanged: H150 gold ≥ 60 and A152 ≥ 34.393463. Then public under the promotion rule.
- If F1 later reveals a bug, stop G1-B, fix the bug and relaunch with a fresh budget.

### G1-B2 (optional, fourth account)
The same as G1-B with the faster LR from F2, launched as soon as F2's 3-epoch result exists. Keep whichever is better on H150.

## 4. Revised calendar (VN time)

| Time | Must be true |
|---|---|
| 11/11 15:00 | F1, F2 and G1-B launched |
| 11/11 23:00 | F1 verdict; G1-B epoch 1 evaluated (continue or stop) |
| 12/11 18:00 | G1-B finished and evaluated; best checkpoint/α on public if it passes |
| 12/11 22:00 | G3 manifest frozen (6,980-row candidate 04 + accepted I06/I07 rows) |
| 13/11 00:00 | G3 launched on the winning recipe (≤ 12 GPU-h); a parallel twin with the other LR if useful |
| 13/11 20:00 | G3 evaluated and submitted to public |
| 14/11 12:00 | Freeze, then package Solution #2 |

## 5. Unchanged

- The promotion rule: public ≥ 33.25, A152 ≥ 34.393463, zero execution errors, S2 limits, replication rule.
- Clean held-outs, the safety rules of §8, the freeze date.
- No public or private test data in training.
- v20.6 pre-approval of your own initiatives.
- v20.2 no-stop rules.
- Report to the user in ≤ 8 Vietnamese lines only for gate verdicts, public files, BEST changes and missed dates, then keep working.
