# v23.3-C: C generates synthetic data for the 11 new apps itself, on the Mac CPU, now (addendum to v23.2-C)

Reviewer note, Sat 14/11/2026 ~00:00 VN. The user: "A and B are still running, why did C stop?" C must not wait for the teammate. Save as `research/lifemate/codex-v23.3-C.md`, one line in `C/C-NOW.md` ("v23.3-C active"). v23.2-C stays; this file changes the **order** and adds step C13. Messages to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[C]`.

## New order
1. **C7 pack v1** (finish fast, ≤ 45 min; the teammate needs it). The C9 confusions may follow as the add-on.
2. **C13 (below): your own synthetic batch `c01` ≥ 1,000 accepted rows before Sat 06:30** for A's F4syn. Top priority after the pack.
3. **C10 intake**: check `outputs/handoff/v22/synth/incoming/` **every 15 minutes** (one schedule in this chat: "read C/C-NOW.md and research/lifemate/codex-v23.3-C.md, then continue"); a teammate batch is validated within 30 minutes even while C13 runs.
4. C11 (empties analysis) only when C13 batch c01 is delivered.

## C13. C's own synthetic data (CPU) → markers `C/DONE-C13-c01`, `-c02`, …
**Do not start from zero:** extend the existing program generator `scripts/v19_program_tasks.py` (U2: fixtures + exact solvers for the 11 apps, already replayed on ToolEnv). What it lacks is natural speech and behaviour variety; add exactly that.
1. **Wording banks** (you write them, as data files in your worktree `work/c-synth/banks/<app>.yaml`): for each of the 34 new-app tools and each family, ≥ 20 natural spoken Vietnamese phrasings with slots (fillers "ờ, à, nha, nhé, giùm, dùm", regional words "hổng, nghen, mô, rứa", numbers as words and digits, relative dates). Do not copy train sentences.
2. **Families and shares** as in the teammate prompt §5.3 (single 20 %, lookup→act 20 %, conditions/exclusions 15 %, multi-item 8 %, date/time 8 %, history + corrections 12 %, mixed old+new 7 %, ask 6 %, empty 4 %), with contrast pairs (slot present vs missing → act vs `sys.ask_missing_info`; id known in history vs unknown → no read vs read). The calls always come from the solver, never from wording.
3. **ASR-noisy view** on ~40 % of rows from the real W-PM confusions (C9, train clips only); label unchanged; clean and noisy as separate rows, like A's `NOISY_*` pools.
4. **Validate** with your own `validate_synth.py` (C8): ToolEnv replay, args/enums, minimality, effect check, no `public_`/`private_`, dedupe against train, REPLAY (`outputs/handoff/v20/g2-accepted-assembly-04`) and earlier batches. Read 20 random accepted rows yourself: ≥ 18/20 fully right, else fix and regenerate.
5. **Throughput check after 10 minutes of generation:** project accepted rows/hour; if the projection does not reach 1,000 accepted by 06:30, cut the slow parts (fewer families in c01: single, lookup→act, conditions, ask/empty first) rather than miss the time.
6. **Deliver** exactly like an intake batch (C10 step 3–4): `outputs/handoff/v22/synth/accepted/synth-c01-accepted.jsonl` in the trainer format + 100-row hold-out + receipt; `C2A.json → synth_batches[]` entry with `source: "C"`; one `[C]` line to the user (rows per app, clean/noisy, audit). Then continue: **c02 ≥ 2,000 more by Sat 13:00**, c03 by Sat 21:00 (A's wave 2 takes everything delivered by Sun 06:00), stop Sun 06:00.

**No overlap with the teammate:** ids `syn-c-c<NN>-<6 digits>`, random seeds from 1,000,000 up (teammate uses `syn-s1-…`, small seeds); C's banks are C's own. When a teammate batch arrives, dedupe it against all C batches (normalised text, and identical label + initial state) and keep the first delivered. Record `source` (`C` or `S1`) per row in the receipt so A can count each.

**Optional small LLM paraphraser on the Mac:** only a model **already on disk** (no download), one process, `nice -n 10`, rewriting wording only with locked slot strings (keep a rewrite only if every slot survives exactly). Measure for 10 minutes: if < 1,500 accepted rewrites/hour, or it slows the machine for A/B (their Kaggle pushes and CLI must stay responsive), stop it and stay with the banks.

## Limits (unchanged rules)
CPU only, ≤ 4 worker processes, `nice`; disk for C13 ≤ 3 GB (Mac floor 60 GiB free); no public/private test data anywhere (inputs = catalog/spec, kit runtime, program-invented fixtures, train examples); no solution build or packaging; never touch A/B jobs or accounts.

## Calendar (VN)
| Time | Must be true |
|---|---|
| Sat 00:45 | pack v1 sent to the user |
| Sat 01:30 | C13 pilot 300 rows validated, audit ≥ 18/20, throughput measured |
| **Sat 06:30** | **c01 ≥ 1,000 accepted rows in `C2A.json → synth_batches`** |
| Sat 13:00 | c02 delivered (cumulative ≥ 3,000 with any teammate rows) |
| Sun 06:00 | last batch; C stops at Sun 08:00 after intake |
