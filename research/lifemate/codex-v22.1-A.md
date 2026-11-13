# v22.1-A: use Friday quota before it expires (addendum to codex-v22-A.md)

Reviewer note, Fri 13/11 09:20 VN. Session A is on track: A0–A5 done ~12 h ahead of the calendar, A7-decision correct, A6 within its 12 GPU-h cap. Keep everything in `codex-v22-A.md`; this addendum changes only the three points below. Save it as `research/lifemate/codex-v22.1-A.md`, add one line to `A-NOW.md` ("v22.1 addendum active"), and read it after §R on every resume.

## Why

1. Kaggle quota resets **Sat 14/11 07:00 VN**. At 06:08 today A-side accounts still had about **54 GPU-h** (acc12 11.8, acc14 11.7, acc15 15.5, acc16 14.9) and only A6 is running. Hours not used before 07:00 Saturday are lost. The "≤ 25 GPU-h on Friday" limit in §0.2 was written assuming quota was short; it is lifted for accounts that B is not using.
2. Public is flat while A152 rises: C2 c480 → c720 → c960 = **34.70 → 34.90 → 34.86** public while A152@30 went 40.3 → 40.2 → 45.0. A152 does not predict public well, so public numbers must drive the ranking wherever they exist.
3. C2-c1178 is the init of every wave-1 arm and has **no public score**.

## Changes

**C1. Public file for C2-c1178 α1 now** (highest priority, two eval accounts, p0+p1 shards, 50 s watchdog, ASR = `asr_for_eval`). Hand it to the user under §3.2 as soon as it validates.

**C2. Start the most important wave-1 arms today as an extra segment.** Read live quota on every account not claimed by V22B. In this order, push while quota allows (segment cap = remaining quota − 0.7 h, max 11 h, must end before Sat 06:30):
  1. **F4** (ship candidate), 2. **D4** (its dev twin), 3. **F3**, 4. **D3**.
  Same arm table, init, data and LR as §4 A7 (NOISY_* with the Zipformer source; do not wait for cross-fit). These arms keep their account; on Saturday after the reset they continue with exact resume as their next segment, so they end with one more segment than planned (more epochs, which §2.2.3 says is still under-fit). Cosine schedule: plan it over the total segments the arm will now get. Every other arm still launches Sat 07:05 as written.
  Do not let these pushes delay C1, and do not take accounts B is using or reserving (B keeps its 4 claims).

**C3. Rank by public where it exists.** In A8/A9, when choosing which F arms get Sunday public files and wave 2, use the F arm's own public score if it has one; use the D twin's A152@50 only for arms without a public score. The final choice rule in A9.4 (highest public) is unchanged.

Everything else unchanged: A6 keeps running to its drop rule, no new gates, no new pilots, messages to the user in Vietnamese ≤ 8 lines with prefix `[A]`.
