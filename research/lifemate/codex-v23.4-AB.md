# v23.4 (A and B): pilot first, then long run; use tonight's quota now (addendum; paste into A and B)

Reviewer note, Sat 14/11/2026 00:10 VN. User rule (approved now): **every NEW arm or experiment runs a cheap 1–2 GPU-h pilot first with a go/no-go criterion measured inside the pilot. Long runs only after the pilot passes; a failed pilot = one line in A-NOW/B-NOW + account released.** Pilots run in parallel. Save as `research/lifemate/codex-v23.4-AB.md`, one line in A-NOW and B-NOW, read after §R. Everything else in v23-A/B, v23.1, v23.2 (and v23.3-C) stays. **No packaging.**

## Quota tonight
The user says: quota left before the Sat 07:00 reset is **free to spend**. Use it **now** for pilots; no account with ≥ 1.5 GPU-h may sit idle tonight (acc13 still excluded). Pilots must end (or be collected) by **06:45** so their verdicts shape the 07:05 batch.

## Not affected
Running work keeps going without a pilot: wave-1 segment 2 of F4, D4, F3, D3, F5, F4s; public-file runs; B's W-PL public run; B1/B4 as planned (B4 = the proven W-PM recipe on all clips).

## Pilot recipe (both lanes)
- ≤ 2 GPU-h, same code path as the long run, exact-resume state saved so a passing pilot **continues as the long run** (no restart, no wasted steps).
- Write the criterion in A-NOW/B-NOW **before** launch; record the verdict as a RESULTS line `metric: "pilot_verdict"` (`pass`/`fail` + numbers).
- Measurement noise: H20 is 20 samples (one sample ≈ 5 points), so it is an alarm, never the only pass signal.

## A: pilots tonight (each vs a control at the same number of training sources)
| Pilot | Init / data | Pass criterion (all must hold) |
|---|---|---|
| **P-F4w** | F4-seg1 end checkpoint, F4 data with **W-PM noisy pools** (READY), 1.5 h | A152@50 (ASR = `asr_final`) ≥ control − 0.5, empties ≤ control + 2, H20@50 ≥ control − 10 |
| **P-CTL** (control, one account) | F4-seg1 end checkpoint, F4 data unchanged (Zipformer/ASR2 noise), same steps | none; it is the reference for P-F4w and P-F4syn |
| **P-F4syn** | F4-seg1 end checkpoint + SYNTH from C's first accepted rows (pilot rows ≥ 300 are enough; launch the moment `C2A.json → synth_batches` has an entry), SYNTH ≤ 30 %, 1.5 h | SYNTH_HOLD gold-text score ≥ control + 10, A152@50 ≥ control − 1.0, empties ≤ control + 2 |
| **P-D1, P-D2, P-D5, P-D4i, P-F4-lr-half** (the fresh Saturday arms) | their prepared recipes, 1.5 h each, as many in parallel as accounts allow | H20@50 at the matched checkpoint ≥ the F4/D4 seg1 value at the same sources − 10, and A152@50 at pilot end ≥ C2-c1178 baseline (48.32) − 1.0 with empties ≤ 65 + 3 |
At 07:05 launch as long runs **only the pilots that passed** (continuing from their pilot state); the freed accounts go to the eval pool, extra public files, or C's requests. F4syn long run = AS.2 of v23.2-A, only if P-F4syn passed (otherwise retry once with the next SYNTH batch, same criterion).

## B: pilots
| Pilot | What | Pass criterion |
|---|---|---|
| **Augmented W-PM** (running on acc19) | its next epoch end is the pilot verdict | dev CER ≤ 7.0 % at epoch 2 (from 8.00 % at epoch 1) and falling, empties on ASR_DEV not above W-PM e6; else stop it and free acc19. Public file only at dev CER ≤ 6.02 % (v23.2 B7) |
| **W-PL all clips** (B8) | only after the W-PL public file is adopted; 1 h smoke on all clips | finite loss, speed fits an ETA ≤ Sun 12:00 for the planned epochs, 20 train clips decode non-empty; then long run |
| **TTS vocabulary** (B9), **tonight** on an idle account | sentences from the program tasks already on disk (`outputs/handoff/v20/g2-accepted-assembly-04`, new-app rows; no test data) or C's synth rows; TTS model with a clear licence and release date < 26/10/2026; 300 clips, then ≤ 1 h continuation of W-PM e6 on train + TTS (TTS ≤ 20 %) | TTS ≥ 600 clips/h; dev CER ≤ e6 + 0.1; CER on 50 held-out TTS clips of new-app words drops ≥ 20 % relative vs e6; else close B9 |
| any new B idea | same rule: ≤ 1 epoch or ≤ 2 GPU-h | dev CER < best W-PM dev CER and no rise in empties |

## Messages
One `[A]`/`[B]` line per verdict batch (e.g. "[A] pilot: 4/7 đạt (F4w, D4i, …), 3 đóng"). Then keep working.
