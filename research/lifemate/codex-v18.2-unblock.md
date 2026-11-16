> **[mới 10/11 06:15 VN] SUPERSEDED: everything v17–v18.4 is replaced by ONE prompt `research/lifemate/codex-v19.md`. Read it now and do its first action (V19-NOW.md, schedule).**

# LifeMate v18.2 — Unblock: measure W1 on public tonight, make S1 fast, no idle accounts

Addendum to `codex-v18.md` + `codex-v18.1-gate-funnel.md` (09/11 ~20:45 VN, user asked for a direction check). **Where they differ, this file wins.** Messages to the user in Vietnamese.

## 0. What the review found (from BOARD, V18-NOW `bad68ad`, W1 traces)
1. **S2 as written is too strict and blocked the only promising candidate.** W1-a050 on full public634: **62 empty** (C19 71), **6 timeouts** (C19 2–4; v18 pre-upload limit ≤ 6), 634 provenance-verified rows. It was rejected on the 160-id slice for 4 timeouts vs 1, and a070/a085 for 23 vs 22 empty: 1–3 samples on T4, i.e. noise. The full public files already exist and were never scored.
2. **S1 costs 7.2 GPU-h per model (12.7 s per decision), not 15–25 min.** It generates each call greedily with full prefill and a 30 s watchdog. That is not a screening tool; two models per notebook means ~14 h before a decision.
3. E1 (EOS threshold) and D1/A3 rejections are correct; close them.

## 1. Do now (tonight, in this order)
1. **Build public files for W1-a050, W1-a085 and W1-a070** from the existing p0-02/p1-02 predictions with `make_submission.py` + `validate_submission.py` (634 ids, 0 fills). Folder `outputs/submissions/v18-w1-<alpha>-01/`. Tell the user immediately (Vietnamese, ≤ 4 lines, paths, order: a050 first, then a085, then a070). These are probes of the main v18 idea; public decides.
2. In parallel, launch **A152 for W1-a050** on a free account (regression guard only).
3. **Cancel the W1 alpha S1 jobs (acc6, acc8) and the soup S1 job (acc4)**: public answers the W1 question directly and much cheaper. Keep the downloaded partial outputs. Keep **T1 S1 on acc5** running (T1 has no public file yet).
4. If W1-a050 public ≥ 29.81 + 0.4 → it becomes BEST; next try α = 0.35 and 0.6 straight on public634 (no S1/S2), plus A152 guard.

## 2. Gate changes
- **S2 is a disaster switch only.** Reject only if empty > reference + 6, timeouts > reference + 4, any execution error, or schema rejections > reference + 2. Otherwise go straight to public634. Timeouts on T4 do not decide anything (A30 grader); report them.
- **Public is the decider** (v18 §1 unchanged: promote at public ≥ best + 0.4, A152 ≥ BEST − 1.5).
- **S1 v2 (rewrite before using S1 again):** no generation, no ToolEnv, no watchdog. One forward pass per trajectory over the full gold transcript (system + tools + demos + history + all gold calls and results) with prefix reuse, batch where memory allows. Metrics from the logits only: (a) first-token tool-name accuracy at each call start, (b) per-call teacher-forced exact match = every target token is argmax, (c) mean NLL of gold call tokens, (d) EOS-vs-call decision at step 0. Target ≤ 25 min per model on one T4 for 302 sources. Validate once that S1 v2 ranks main200 vs base the same way as S1 v1. Use S1 only for things without a public file (T1 checkpoints, future training pilots).

## 3. No idle time while jobs run
At every check, every free account gets a runnable job from this queue (top first). CPU/Mac work happens while GPUs run, never instead of them.

GPU queue:
1. A152 guard for any variant whose public file is ready.
2. Public634 for the next W1 alpha if a050 wins (α 0.35 / 0.6).
3. T1: when S1 v2 shows a checkpoint ahead of main200 on RN, run it on public634 directly.
4. Soup (main200 + B1) only through public634, only if W1 wins, using the bounded-memory build that passed diagnostic03.
5. ASR full-data (1545) training only after an ASR component passes on public; A3 is closed, so currently not runnable.

CPU/Mac queue (while waiting):
1. S1 v2 implementation + unit tests (CPU tiny-model smoke).
2. Submission files and description text for every finished public run.
3. Solution #2 packaging skeleton from the current BEST, so it can be swapped to the winner on 13/11 in under 2 h (Dockerfile, entrypoint, weights slot, CPU e2e script).
4. Error census of W1-a050 public outputs vs C19 (label-free: which samples changed from empty to calls, which unseen-app tools are now called).

## 4. Reporting
Message the user only when a public file is ready, a public score changes BEST, or you are blocked. Keep V18-NOW ≤ 12 short lines.
