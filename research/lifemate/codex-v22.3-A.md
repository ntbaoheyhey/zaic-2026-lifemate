# v22.3-A: no idle time until Sat 07:05 (addendum to codex-v22-A.md, v22.1, v22.2)

Reviewer note, Fri 13/11 15:40 VN. Save as `research/lifemate/codex-v22.3-A.md`, one line in `A-NOW.md`, read after §R, v22.1, v22.2 on every resume. Everything not changed here stays as written.

## Facts (do not re-derive)
- Best public: C2-c1178 α1 **35.50**. Solution #1 (c1178 + ASR2) is packaged by B.
- A6 is closed correctly. Root cause: the teacher ran at about 57 s per request (728 of 10,824 attempted in 11.6 GPU-h) and nobody checked throughput after the first 30 minutes. Do not reopen A6.
- Quota resets **Sat 07:00 VN**; every hour unused before then is lost. At 09:26 `acc13` had **30.0 h** and has run nothing all day; `acc21` (new) has **24.5 h**. acc15/acc16 will have about 3.5–4 h left after their Friday segment.
- "Waiting until Saturday" is not a valid state while any account has ≥ 3 h and a §4 job is runnable.

## Do now, in this order (each item: write intent in A-NOW, then push)
1. **Live quota for all 21 accounts** (Kaggle API, not old files) → `outputs/handoff/v22/quota-fri-1540.json`. Use the accounts B releases in `B2A.json` → `released_to_A` too. If the old V20 `error` claim on acc13 blocks the selector, mark it `released` (it is from 11/11, not running) and note it.
2. **Start two more ship arms now as Friday segment 1** (same exact-resume path as F4/F3, cap = remaining quota − 0.7 h, max 11 h, end before Sat 06:30): **F5 on acc13**, **F4s on acc21**. Cherry-pick B's selector commit `759e9318` first if acc21 is not selectable. Saturday 07:05 they continue on the same account as their segment 2.
3. **Public files from tonight's checkpoints (A8 moved earlier).** When F4 seg1 (ETA 20:34) and F3 seg1 (ETA 20:44) finish: collect, record in-notebook H20/A152/H150 lines, then run the **public p0+p1** for F4-seg1 end checkpoint on the leftover quota of acc15 + acc16 (≈ 3.5 h each), and for F3-seg1 on any two accounts B released (or on 07:05 eval-pool accounts if none). 50 s watchdog, ASR per `B2A.json`. Hand each validated file to the user (§3.2). These give the first public reading of the noisy+replay recipe on Saturday morning.
4. When D4 (20:34) and D3 (21:47) finish: collect and score; no public files for D arms.
5. Before 06:30 Sat: the 07:05 batch is ready to push in this order: segment 2 of F4, D4, F3, D3, F5, F4s; then fresh D1, D2, D5, D4i; 2 eval-pool accounts; B keeps 3. After the reset there are >500 GPU-h, so if accounts remain after this list, add **F4-lr-half** (F4 recipe, LR 1.25e-5, init C2-c1178), the only extra arm allowed.

## Rules for the night
- Poll every 15 minutes; collect within 30 minutes; no sleeping while an item above is runnable.
- No new pilots, no gates, no A6, no α sweeps. Message the user only for: public file ready, new best, blocker. Vietnamese, ≤ 8 lines, prefix `[A]`.
