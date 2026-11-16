# v25.1 follow-up for lane C: pairwise diffs for slot choice (Sat 14/11/2026 21:30 VN)

User-approved slot plan: `research/lifemate/ke-hoach-10-luot-nop.md`. The matching lines of `codex-v24-C.md` are edited, marked **[v25.1]**.

Only 10 portal slots are left and two files ≈ 70 % identical score within noise of each other (≈ 1.5 points), so A now avoids near-duplicates and, on Monday, picks the candidate least similar to the others. For that, extend the label-free diff you already write to `C2A.json → public_diffs`:

1. For every new kit-valid file, besides the comparison with BEST and with its parent: the share of identical call lists **against every other unscored candidate file** and against every scored file (you already do the scored ones). Keep one symmetric table `C2A.json → public_pairwise` (file sha256 × file sha256 → identical %), refreshed within 20 min of each new file.
2. Per file, the transition counts versus BEST: act→ask, ask→act, empty→act, empty→ask, act→empty, split by "new apps" / "old apps only".
3. Flag `near_duplicate_of` when a file is ≥ 80 % identical to another unscored candidate, or ≥ 97 % to a scored one.
4. Deadlines that matter: tables current at **Sun 07:15**, **Sun 10:15**, **Mon 00:00** and **Mon 06:45** (A sends upload lists right after).
No score is ever inferred from these numbers. Everything else in your prompt is unchanged.
