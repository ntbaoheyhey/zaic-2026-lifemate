# v22.2-A: A6 top-up and Saturday 07:05 (addendum to codex-v22-A.md and v22.1-A)

Reviewer note, Fri 13/11 13:00 VN. State accepted: C2-c1178 α1 public **35.50** (best, +0.60); F4/D4/F3/D3 running since Friday; A6 collected at 11.63 of 12 GPU-h but `RATIONALE_DEV` below the 90 % rule. Idling until Saturday is correct: Friday A-side quota is used up. Save as `research/lifemate/codex-v22.2-A.md`, one line in `A-NOW.md`, read after §R and v22.1.

## 1. Now (CPU only)
- Record 35.50 in PUBLIC.md, RESULTS.jsonl and A2-table. Set `A2B.json` → `solution1_llm` = C2-c1178 α1 now (B may package it early); A8 still updates it at Sat 20:00 if a better public appears.
- Write A6 coverage to `A-NOW.md`: sources complete / total for `RATIONALE_DEV` and `RATIONALE_ALL`, and the failure reasons (filter rejects vs. not generated).

## 2. A6 decision (one rule, no more work after it)
- Coverage of `RATIONALE_DEV` **≥ 60 %**: at Sat 07:05, after the wave-1 arms, push **one** top-up teacher job only for the missing sources (one account, ≤ 4.5 h, must end by 11:45). Build R6 at 12:00 if ≥ 90 %, otherwise write `A6.dropped`.
- Coverage **< 60 %**: write `A6.dropped` now and do not spend Saturday quota on it.
- The top-up never delays a wave-1 arm or the eval pool.

## 3. Saturday 07:05 order
1. Second segments of F4, D4, F3, D3 (same accounts, exact resume).
2. The remaining wave-1 arms D1, D2, D5, D4i, F5, F4s, as in §4 A7.
3. 2 eval-pool accounts free; B keeps 3.
4. A6 top-up only if §2 allows and an account is left.

Everything else unchanged.
