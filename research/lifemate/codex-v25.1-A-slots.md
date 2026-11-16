# v25.1 follow-up for lane A: the 10 portal slots (Sat 14/11/2026 21:30 VN)

User-approved slot plan: `research/lifemate/ke-hoach-10-luot-nop.md`. It replaces §4 of `codex-v24-A.md` (already edited there, marked **[v25.1]**). Nothing that is running restarts. Everything not named here stays as it is.

## Why
- One public sample is worth 0.16 points. Two files that differ on half the samples (F4-final vs the 52.35 file: 45.9 % identical) have a standard error of about 2 points on their score difference; files ≈ 70 % identical about 1.5. So a single pair cannot settle Q2 or Q3, and near-duplicate files do not deserve two slots.
- Scores that arrive after Mon 09:00 cannot enter `final_llm`. The old table left the best soup at "Mon ≤ 20:00".

## 1. Do now (first tick)
1. **F5-final public file is on the critical path and has been QUEUED on acc4 since 18:37.** Launch one identical copy (same checkpoint c00004554, same pins, p0+p1) on any eval account that is free now, under the normal claim lock and live quota check. Do not cancel the queued one. Use whichever completes first; cancel and collect the other only after the first file is validated. This is an explicit exception to "no queued/running restart": it is a duplicate, not a restart.
2. If F5-c or F5-S50 is still QUEUED at 22:00, do the same for each (one duplicate on a free account or a verified second session; first to start wins, cancel the other only after the first is confirmed RUNNING).
3. F5syn-final public file: launch within 30 min of collecting the parent, on the first free pair.

## 2. Sunday: 5 slots
**CN-1..CN-4 = the four finals, all unconditional** (2×2: F4 / F5 × no SYNTH / SYNTH):
F4-final (ready), F4syn-final, F5-final, F5syn-final. F4syn-final is no longer conditional on CN-2 > CN-1.

- Upload order = order of readiness. List at **Sat 23:45**: every final that is ready (F4-final and F4syn-final first). Repeat at **Sun 07:30** with the rest. The user uploads at 00:05 only if awake, otherwise on waking (≤ 08:00).
- A final whose file is not ready by **Sun 10:30** loses its slot to the reserve list below.
- soup(F4, F4s) leaves CN-4: it is 71.6 % identical to F4-final, so its score would sit inside F4-final's noise. It moves to the reserve list.

**Read the four scores as two main effects, not as single pairs** (write them to `A-NOW.md` and `PUBLIC.md`):
- line = mean(F4, F4syn) − mean(F5, F5syn)
- SYNTH = mean(F4syn, F5syn) − mean(F4, F5)
- more training = F5-final − 52.35, and how many of the four are above 52.35
With only three scores, use the one complete pair and say so.

| Evidence | Conclusion for W2b (V5) |
|---|---|
| a cell ≥ 52.35 + 3.0 | trusted alone; TOP = that cell; write `A2B.best_llm_now` |
| top cell above 52.35 by < 3.0 **and** its same-line sibling also above 52.35 | trust that line; TOP = top cell |
| top cell above 52.35 by < 3.0, sibling below 52.35 | undecided: W2b runs both lines |
| all four below 52.35 | no more continuation; V5 rows 2–3 apply |
| SYNTH effect ≥ +1.5 | every W2b arm uses SYNTH |
| SYNTH effect ≤ −1.5 | no SYNTH in W2b |
| in between | one arm with, one without |

**CN-5 (aim 10:30–11:30, so it can still steer W2b):**
- top cell > 52.35 → the W2a child of the top cell (make its public file first, as soon as the top cell is known; before that, by V4's default order);
- no final > 52.35 and SYNTH effect > 0 → F5-S50;
- otherwise → soup(F4, F4s) (ready), or soup(F5-c1646, F5-final) if you can make it in time.
W2b still launches at 12:00 from the best scored file if CN-5 is late; CN-5 is then uploaded later that day as a Monday candidate.

**Sunday reserve list** (a cell without a file, or any slot still unused at 21:00): child of the runner-up cell → soup(F4, F4s) → F5-S50 → any other child that passed its pilot → F4-lr-half. At **Sun 21:00** tell the user how many slots are left and what to upload. No slot may expire.

## 3. Monday: 5 slots
Four files on the list at **Mon 00:15 and 07:00**, to be uploaded on waking (≤ 07:30):

| Slot | File |
|---|---|
| T2-1 | best W2b final (TOP continued once more) |
| T2-2 | lane D's `KB` if registered by Mon 00:00 with its gates and C's pass; otherwise the next file in rank |
| T2-3 | **best soup** of the winning line: soup of the two W2b seeds, else soup of the two highest-scored files of one line |
| T2-4 | the most *different* remaining candidate: W2b arm with SYNTH, lane D's R/K2 file (registered by 07:30), or the runner-up line continued. Among eligible files pick the one least identical to T2-1..3 (ask C: `C2A.public_diffs` pairwise matrix) |

When candidates outnumber slots: keep the soup, drop the single file of the same line. A file ≥ 97 % identical to a scored file gets no slot, as before.

**T2-5 is held back**, in this order: (1) before 12:30, a late file that could plausibly reach `final_llm` + 1.0; (2) B's Docker-source file, only if it differs from its scored file on **more than 3 samples**; (3) if still unused at 20:00, the unscored file the user is most curious about (it changes nothing in Docker).

## 4. Final choice (V6), changed lines only
- Tie band **1.0** (was 0.5): files within 1.0 of the highest count as equal. Order inside the band: (1) a line with at least two files above the previous BEST, (2) a soup, (3) trained with SYNTH new-app data, (4) fewer samples > 30 s.
- A tool-cards file (lane D) becomes `final_llm` only if it is **≥ 1.0 above the best no-cards file**: it changes the Docker inference path.
- Never choose an unscored model.
- Unchanged: Mon 09:00 (latest 10:00); S2 only if `final_llm` ≥ 52.85; late challenger ≥ `final_llm` + 1.0 before Mon 12:30.

## 5. Record
Rewrite `PUBLIC.md → "upload next"` and add one `A2D.json → slot_decisions` entry (`policy: "v25.1"`) now. One `[A]` line in Vietnamese to the user: the Sunday list as it stands and the F5 duplicate launch.
