> **[mới 10/11 06:15 VN] SUPERSEDED: everything v17–v18.4 is replaced by ONE prompt `research/lifemate/codex-v19.md`. Read it now and do its first action (V19-NOW.md, schedule).**

> **[mới 09/11 09:30 VN] User: ALL Kaggle accounts acc1–acc8 (incl. acc5, acc7) are the team's and may be used now. See codex-v18.1-gate-funnel.md.**

> **[mới 09/11 ~09:20 VN] Read `research/lifemate/codex-v18.1-gate-funnel.md` now: it overrides v18 on gates, empty outputs (E1) and training (user request). Stop B1.**

# LifeMate v18 — Measure on public, fix generalisation, ship #2

You are the **single** LifeMate Codex session. Written 09/11/2026 ~07:45 VN after an independent review of v17 (user approved). This prompt **replaces v17** and governs to the end. Branch `codex/lifemate-autopilot`, repo root.

First action: save this file verbatim as `research/lifemate/codex-v18.md`, replace `V17-NOW.md` with `research/lifemate/V18-NOW.md` (≤ 12 lines, plain sentences, no packed `;` lists), point the single hourly schedule to `read research/lifemate/V18-NOW.md and research/lifemate/codex-v18.md, then continue`, commit. Repo prose English, **messages to the user Vietnamese**.

---

## 0. What the review found (verified from files, not from reports)

1. **The micro-rule loop is exhausted.** 19 GPU-measured C-candidates: mean A152 delta **−0.80**; 13 negative, 3 zero, 3 positive. Prompt edits flip a few samples both ways (C10: delta 0, CI ±1.58), so +1..+2 promotions after ~20 tries are near noise. Proof: A152 30.56 → 33.85 (+3.3) but public 29.68 → **29.81 (+0.13)**.
2. **Public uses apps that train never has.** `public_test_tools_catalog.json` has 36 apps, **11 not in train** (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker; 34 tools). **410/634** public samples install one; **243** C19 public predictions call one. A152/H150/T100 come from train, so they cannot measure tool generalisation — the very thing public (and almost surely private) tests. This also explains why longer fine-tuning hurts.
3. **Public was under-used:** 5 result files/day are allowed; v17 submitted one.
4. Do **not** spend effort on latency: grader is A30 (~2–3× T4); 37/634 public samples stopped on T4 time budget and will mostly finish on A30. Keep the 30 s watchdog and current soft deadline unchanged.
5. Closed for good: C-style single-clause prompt rules, PhoWhisper/PhoASR, Qwen3-ASR-1.7B (over 6B budget), LLM swap, thinking mode, latency work.

## 1. Decision rule (replaces v17 §4)

- **Public634 is the primary measurement.** A152 is a regression guard only.
- **Promote** a variant when: public ≥ current best public **+0.4**, A152 ≥ BEST A152 −1.5, timeouts ≤ 3/152, 0 execution errors, valid 634-row file. Ties (|Δpublic| < 0.4) keep the simpler/cheaper variant.
- **Pre-upload hygiene gate (added 09/11 09:05 VN):** before telling the user a public file is ready, require A152 empty ≤ BEST empty + 2 and public empty ≤ 80 (C19 has 71), public timeouts ≤ 6, and for W1/T1 A152 regressions (samples down) ≤ improvements + 3. A file failing this is not uploaded; record it on BOARD only.
- Never hand-edit predictions, never tune per-id, never use public outputs as training data or demos. Tuning a few global knobs (α, demo policy) on public aggregate is allowed and is the plan.
- Target **3–5 public files/day**. A file is ready → message the user at once (Vietnamese, ≤ 4 lines: path, what changed, A152, "nộp và báo điểm"). Record the score as soon as the user reports it in `research/lifemate/public-submissions.md` + BOARD.
- Run public as 2 × 317 shards on two accounts; always keep ≥ 3 Kaggle accounts busy. Batch variants that share a model load.

## 2. Work items (in priority order; run in parallel across accounts)

**W0 — today, first hour.** Stop launching C-candidates. B1 epoch 2: score T100/H150 once when it ends; no further continuation; it enters W1 only as a soup ingredient. Tell the user once that v18 is running.

**W1 — Weight interpolation (WiSE-FT), no training.** Build merged LLM weights `W = W_base + α·(W_main200 − W_base)` for α ∈ {0.5, 0.7, 0.85} (CPU tensor arithmetic or PEFT adapter scaling; verify parameter count unchanged and greedy outputs at α=1 equal current BEST on a 5-sample smoke). Also a soup `W_base + 0.5·Δmain200 + 0.5·ΔB1ep1` (and ΔB1ep2 if it exists). Everything else = current BEST (C1+C19). Run public634 for all four plus A152 in the same notebooks. Ref: Wortsman et al. 2022, *Robust fine-tuning of zero-shot models* (WiSE-FT).

**A3 — ASR3.** Continue the ASR LoRA from ASR2 ckpt792 for 1–2 more epochs with the same recipe (latest + history-turn audio, A152 sources excluded for the measured version). Screen on A152 audio: CER and the 26 broad name slots. Accept only if CER ↓ ≥ 0.7 pp and name slots not worse; then public634 on top of the current best LLM variant. Also prepare (do not ship before measuring) an all-1545 ASR version for the final package.

**D1 — Demo policy for unseen apps (inference only).** When the sample's installed apps include apps absent from the train catalog, variants: (a) drop MMR demos whose tools share no app *group* with the installed apps; (b) halve the demo budget to 1024 for those samples. Train-derived A152 cannot see this — measure on public only (plus A152 guard, which should be ~unchanged).

**T1 — Generalisation retrain (only if quota allows).** Launch by **11/11 12:00 VN** or drop it. Same base, same LoRA layer set as main200, same step count as ckpt200 (no extra epochs). Augmentation per example (Hammer, arXiv 2410.04587 "function masking"): random consistent renaming of app/tool/parameter names in both schema and targets, shuffled tool order, random extra distractor tools; ~50 % ASR2 transcripts as input instead of gold text. Validation = leave-app-out: hold out ~6 train apps entirely (all their samples) from training and score that panel vs main200 at matched α. Ship only through the §1 public rule.

**F1 — Final full-data versions (13/11, only for winners).** Retrain the winning ASR (and LLM only if T1 won) on all 1545 sources with the same steps-per-example ratio; confirm on public before packaging.

## 3. Calendar (VN)

| Date | Done by end of day |
|---|---|
| 09/11 | W0; W1 four variants launched (public + A152); A3 training launched; ≥ 3 public files ready |
| 10/11 | W1 decided; D1 measured; A3 screened; ≥ 3 public files |
| 11/11 | Combination of winners on public; T1 launched by 12:00 or dropped |
| 12/11 | T1 leave-app-out + public; F1 launched for winners |
| 13/11 | Freeze final candidate; start Solution #2 packaging |
| 14/11 | #2 checks: container CPU exit 0, exact-package GPU A152, exact-package public634 within 1.0 of its candidate |
| 15/11 | Recommendation to user by 18:00: submit #2 (path, MD5, description) or keep #1 |
| 16/11 | Buffer only. Official deadline 23:59 |

## 4. Overhead (strict)

- One commit per real result. No status-only commits, no new runbooks or verifiers.
- BOARD row per variant: id | change | A152 | public | decision.
- Check jobs between work items only; never idle while an account is free and a W/A/D item is runnable.
- Kaggle claim lock, ≤ 3 accounts per job, datasets/notebooks private + shared with group "Zalo AI Challenge 2026" (Editor). All accounts acc1–acc8 may be used (user 09/11); never cancel a job someone else started. Mac: one model job, disk ≥ 60 GiB.

## 5. Rules (unchanged)

LLM < 5B, total < 6B, context ≤ 16,384, 30 s watchdog, offline, deterministic, one real ToolEnv per sample, every actual call submitted. No labels/gold transcripts/final states/state.json in agent input. You never upload to Drive, submit on the portal, spend money or share outside the group — the user does.
