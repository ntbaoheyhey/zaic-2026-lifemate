# v20.9 follow-up: stabilise the full fit, run arms in parallel, ship the first Qwen3-2507 public (paste into the current chat)

This adds to v20.4–v20.8 and replaces anything in them that conflicts with it. Apply it now:
1. Save it as `research/lifemate/codex-v20.9-on-dinh-g1.md`.
2. Add one line to V20-NOW: "v20.9 active".
3. Commit.
4. Continue without waiting. Everything here is pre-approved by the user (v20.5/v20.6).

## 1. What the reviewer verified (12/11 01:50 VN)

**Good work since v20.8:** 51 commits, no idle stop, every job collected.

**Measured facts:**
- **F1-I10 (Qwen3-2507 fitted on only 100 sources, epoch 6): TF 95.0%, train100 88.67, H50 45.56, 0 errors. The fit gate PASSES.** The model can learn our data, and with 100 sources it already generalises about as well as the old main200 (H150 43.7).
- I10 merge+cache is −16% median latency. I09 has 0 timeouts on train20.
- **F2 (LR 4e-4) is worse than F1 (2e-4).** Higher LR hurts.
- **G1-B02 epoch 1 (3,267 trajectories, LR 2e-4, effectively batch 1, about 3,260 updates, 7 skipped steps) collapsed:** H150 0.67 with 117/150 timeouts. You recorded a loss rise around source 1,400. Timeouts at that scale mean degenerate generation (loops or no stop), which is a **training-stability failure, not a data or recipe-content verdict.**
- A152 audio could not start: an OOM at merge, because ASR2 is allocated before the LoRA merge. Your fix (attach/merge the LLM before ASR) is the right one.
- I13 (LR 5e-5, matched prefix of 1,600 sources) is running on acc16 (ETA about 03:45).
- BEST is unchanged: a035 public 32.65. The G1 verdict for 23:00 was missed.

**Reviewer's diagnosis:** batch size 1 with LR 2e-4 over thousands of updates in fp16 is the most likely cause of the collapse. 100 sources × 6 epochs was stable; 3,260 single-row updates were not. Standard SFT practice uses an effective batch of 16–64 with gradient clipping and a warmup.

## 2. Do now, in parallel (one account each, one GPU each; fresh budgets)

All arms use Qwen3-4B-Instruct-2507, standard JSON, all-turn loss, the I10 inference stack, and the same 3,267-source G1 manifest unless stated otherwise.

**Mandatory inside every long run: the in-run collapse guard.**
- Save a checkpoint every ~800 sources.
- Run a 20-sample H50 probe on it (gold text, I10, 30 s watchdog).
- **Stop the run** if probe timeouts > 4/20, or probe score < 30, or the loss of the last 200 sources rises > 25% over its running minimum.
- Log the probe and the loss in the job output.

This replaces "train 6 h, then find out". A collapsed arm costs ≤ 1.5 h, not 6 h.

| Arm | Recipe | Question it answers | Cap |
|---|---|---|---:|
| **S1** | LR 1e-4, **gradient accumulation 16** (effective batch 16), grad-clip 1.0, warmup 5%, cosine, 2 epochs | Does a standard batch fix the collapse? (the reviewer's main bet) | 12 h |
| **S2** | I13 recipe at full scale: LR 5e-5, bs 1, grad-clip 1.0, 2 epochs. Launch **only if I13 passes its gate**; if I13 fails, launch S2 as LR 5e-5 + accumulation 16 instead | Is a lower LR alone enough? | 12 h |
| **S3** | Same as S1, but **gold only** (1,243 gold + B1/B6 rows, no U2, no masking) | Did the synthetic U2 or the masking cause the collapse? It is also a strong fallback candidate. | 8 h |
| **S4** | Same as S1 with masking reduced to 10% | A masking-share check. Only if a fourth free account has ≥ 12 h of quota. | 12 h |

**Gate per arm (unchanged numbers):**
- **Early continue:** after the first full epoch, H150 gold ≥ 45 and zero A152 execution errors.
- **G1 pass:** H150 gold ≥ 60 and A152 ≥ 34.393463 → public under the promotion rule.

**If an arm stops at the guard,** record why in one line and give its account to the next arm in the list. Do not rerun the same recipe unchanged.

## 3. First public datapoint for Qwen3-2507 (parallel, cheap)

- Finish the audio startup fix (merge the LLM before allocating ASR2): CPU validation, then the ≤ 0.25 h CUDA startup probe.
- Then run **F1-I10 epoch 6** (the 100-source fit) on A152 audio. If A152 ≥ 34.393463 with 0 errors, submit it to public.
- Even if it does not beat BEST, its public number is the **first measurement of how Qwen3-2507 behaves on the 11 unseen apps**. Record it as a diagnostic. It does not promote unless it passes the rule.

## 4. G3 under the real clock

- One epoch of the 6,980-row G3 candidate is about 10 h. There is no room for a from-scratch 2-epoch G3.
- **G3 = warm start from the best passing G1 arm's checkpoint, for 1 epoch over the full G3 set:** all 1,545 train including A152/H150/T100, all accepted G2 incl. I06/I07, and the same recipe and LR as the winning arm (LR halved for the continuation). Use the same in-run collapse guard.
- **G3 acceptance (unchanged):** the source arm passed G1 on clean held-outs, public ≥ 33.25 (replication rule) and zero errors / S2 limits.
- If no G1 arm passes by 13/11 06:00, **skip G3**. Ship the best measured model that passes the promotion rule, or a035.

## 5. Calendar (VN)

| Time | Must be true |
|---|---|
| 12/11 04:30 | S1 and S3 launched; I13 collected; S2 launched by its rule; audio startup probe done |
| 12/11 10:00 | F1-I10 A152 measured (and on public if eligible); first S1/S3 probes logged |
| 12/11 20:00 | First epoch of S1/S2/S3 evaluated (continue or stop); the best checkpoint on public if G1 passes |
| 13/11 02:00 | G3 warm start launched from the winning arm (≤ 12 h incl. eval) |
| 13/11 18:00 | G3 evaluated, public submitted |
| 14/11 12:00 | Freeze; package Solution #2 from the best promoted system (fallback a035 / Solution #1) |

## 6. Unchanged

- The promotion rule, clean held-outs, §8 safety, and no public/private test data in training.
- v20.2 no-stop rules, v20.5 autonomy, v20.6 pre-approved initiatives, v20.8 per-attempt budgets and the dead-end rule.
- Report to the user only gate verdicts, public files, BEST changes and missed dates (≤ 8 Vietnamese lines), then keep working.
