# LifeMate v14 — Score sprint (restart after ARCH/ENG disconnect)

> Written 07/11/2026 (VN). **This file replaces codex-v13.md** for every new session. v13 artifacts stay as read-only history. Two Codex sessions share this file:
> - **FIX** runs in `zaic/.worktrees/train`, branch `codex/lifemate-train`. It owns the training bug hunt and training runs.
> - **SHIP** runs in the main repo `zaic`, branch `codex/lifemate-autopilot`. It owns evaluation, BEST, inference-side gains, submissions and Docker.
>
> Save this file as `research/lifemate/codex-v14.md` in both places. Write repo prose in English and user messages in Vietnamese.
>
> **Anti-context-loss (mandatory, kept from v13):** follow `research/lifemate/CHONG-QUEN-CONTEXT.md`. FIX keeps `FIX-NOW.md`; SHIP keeps `SHIP-NOW.md` (each ≤ 30 lines). Re-read your NOW file and the shared board at the start of every turn and after every autocompact. Never act from memory.

---

## 0. What v13 taught us, and why v14 is different

- **v13 opened 55 tickets in about 1.5 days and produced 0 score gain.** Most effort went into bitwise reproducibility of training (T030/T033/T048/T053), provenance pins and review receipts. **v14 drops that.** Score is the only goal. Evidence is still required, but it is light: one journal line per run with config, hash and numbers.
- **The key facts v13 did establish:**
  - **T001 D-FIT:** main checkpoint-200 scores only **50.24 on 100 of its own training sources** (gold text). A properly fitted SFT model should score far higher on data it trained on.
  - **T007:** training longer (ckpt200 → ckpt307) made **both** heldout (33.73 → 26.31) and **its own train sources** (57.55 → 49.55) *worse*, while the loss kept falling.
  - Lower loss together with worse rollouts on the training data itself is the classic signature of a **train/inference mismatch** (render, target format, history or observation format, stop/parser handling at later turns) or a wrong loss target. It is not a capacity limit. v13 verified byte-identity only for **step-0 prompts** ("803 step-0 prompts"), never for later turns.
  - LoRA so far covers only **124 modules in the last 16 layers**. That is a second possible cap.
  - **T005 teacher pilot was rejected:** low yield, fabricated IDs. Do not scale synthetic data until SFT itself works.
- **Current BEST:** main ckpt200 + MMR + ASR2. Kaggle dev-A audio 30.56, public 29.68, Mac gold 40.72, 5.32B params.

**Goal: > 90 points.** Honest status: no evidence yet that this is reachable. The fastest route to a large jump is to **make SFT actually learn the task**, because a model that cannot reproduce its own training trajectories cannot be expected to generalise.

## 1. Shared board (how FIX and SHIP connect)

Everything lives in `outputs/handoff/v14/`, shared through the `outputs/` symlink. Write atomically (tmp + `mv`) under `outputs/handoff/v14/.lockdir`.

- **`BOARD.md`** holds a single table, one row per experiment:

  | id | owner | question | status (queued/running/done/dropped) | account / slug | key numbers | decision |
  |---|---|---|---|---|---|---|
- **`INBOX-FIX.md` and `INBOX-SHIP.md`:** messages tagged `[new]`; mark them `[ack <time>]` once handled. Use these for handoffs, for example "model X ready at `kaggle_source` Y".
- **`RESULTS.jsonl`:** one line per run with id, config, hashes, panel, score, CI95, delta, empty, timeouts, P95 and decision.
- **`heartbeat-<ROLE>.json`:** written every turn.

Each session keeps exactly one hourly schedule, with the text: "read `<ROLE>-NOW.md`, `outputs/handoff/v14/BOARD.md` and `INBOX-<ROLE>.md`, then continue `codex-v14.md`". Disable all older schedules (A, R, P, Q, W, D, L, ARCH, ENG).

## 2. Decision rule (simple, fixed)

- **Panels:**
  - `H150` = train-heldout150, gold text, Mac or Kaggle;
  - `T100` = 100 own-train sources, gold text, the fit check;
  - `A152` = dev-A audio on Kaggle T4, used for BEST decisions.
- **Training candidate:** keep it if H150 improves over the control (delta > 0 with CI lower bound > −1), **and** A152 improves by ≥ +2 over BEST, or delta > 0 with CI lower bound > 0. Empty must not rise by more than 2. Timeouts must not rise by more than 3.
- **Inference-only change:** must pass the same A152 rule.
- Select checkpoints on H150 only. Never use dev-B, validation or public for selection. Do not tune on public.

## 3. FIX — find the train/inference mismatch, then train properly

**F1. Step-level mismatch audit (CPU, first, about 2–4 h).**
1. For 30 train sources with multi-step gold, run the **real inference runner** in teacher-forcing mode. At every step, feed the gold calls as the model's own outputs, let ToolEnv produce real observations, and capture the **exact prompt string and token IDs** the runner would send at every step.
2. Build the training example for the same step with the training renderer.
3. Diff them byte-by-byte and token-by-token for **every step, not only step 0**. Check:
   - system prompt and catalog;
   - demo block (E5 vs MMR vs none);
   - history and observation serialization;
   - tool-call markup, both XML/native and JSON;
   - the assistant prefix the runner adds;
   - stop and EOS tokens;
   - thinking tags;
   - whitespace;
   - truncation.

   Also confirm the training target is exactly what the parser accepts, and that what the model must emit to end a turn matches between training and inference.
4. Output: `outputs/handoff/v14/F1-mismatch.md` listing each difference, the steps affected and a fix. If no difference is found, say so explicitly and move to F2. A single difference at later steps can fully explain T001/T007.

**F2. Teacher-forced likelihood check (Kaggle or Mac, about 1 h).** Using the *inference* prefixes from F1, compute ckpt200's per-step accuracy on the gold next action: argmax of the first token, and whole-call exact match under greedy decoding. If it is high but rollouts fail, the problem is exposure bias or error compounding (go to F4). If it is low, the problem is the render, target or loss (fix it, then F3).

**F3. Retrain with the fixed render (Kaggle; this is where the jump should come from).** Run these in parallel on separate accounts. Resume across the 12 h Kaggle limit with the existing continuation tooling.
- **F3a:** fixed render; all 911+ original train sources and every assistant step; assistant-only loss; no pair dropping (raise max length up to 16k, compact the schema rather than drop); **LoRA on all linear modules of all layers**, r = 64, α = 128, LR 2e-4 cosine, warmup 3%; 3 epochs. Save each epoch and evaluate T100 and H150 for each.
- **F3b:** same as F3a, but **without few-shot demos** in both training and inference. A fine-tuned model may not need demos, and dropping them cuts context and latency.
- **F3c (after F3a shows T100 ≥ 80):** add R4 entity-swap data (3,092 trajectories) and R3 (549), weighted per source.
- Stop a run early if T100 at epoch 1 is not above ckpt200 (50.24). That means the mismatch is not fixed.
- Merge and export FP16 on Kaggle, count tensors (< 5B LLM, < 6B total), and post the `kaggle_source` to `INBOX-SHIP`.

**F4. Only if F2 shows exposure bias:** build on-policy data from model rollouts on train with gold correction at the first wrong step (DAgger-style), then SFT round 2. Cite the source in the BOARD row.

**F5. Only after SFT works (T100 ≥ 85, H150 clearly up):** revisit teacher synthetic data with strict ToolEnv verification and an ID-grounding check, because T005's failure mode was fabricated IDs.

## 4. SHIP — evaluation, quick inference gains, submissions

1. **S0.** Merge `origin/codex/lifemate-train`, run tests and Ruff, verify BEST. Post the A152 control and H150/T100 control numbers for BEST to the BOARD, re-using existing results where the config matches exactly.
2. **S1.** Build one command for each panel (T100, H150, A152-Kaggle) that writes a RESULTS line. FIX uses the same commands.
3. **S2.** Evaluate every model FIX hands over, in the order handed over: T100, then H150, then A152 (batch ≤ 3 variants plus control in one Kaggle notebook). Write results to the BOARD and RESULTS.
4. **S3.** Cheap inference-side tries while waiting, one variable each, judged by the decision rule:
   - (a) greedy vs current decoding settings, and the max_tokens per step;
   - (b) number of MMR demos, k = 1/2/3;
   - (c) a step-limit and stop-condition sanity check against gold call counts in train.

   Do not reopen tool-filter, ASR-aux, semantic retrieval, soft deadline, vLLM or fast FT; all were already rejected.
5. **S4.** Whenever BEST changes:
   - update both BEST files;
   - run public 634 on Kaggle, split across accounts;
   - `make_submission` and `validate` must PASS;
   - tell the user in ≤ 8 lines;
   - make at most 2 submissions per day;
   - build Docker when BEST is ≥ +2 above the last Docker.
6. **S5 (from about 13/11).** Final checks: dev-B once when gain ≥ +3, validation for ≤ 2 candidates, set `final_candidate`, final Docker, A30 timing if access exists.

## 4b. Mandatory research track (both sessions, every day)

The user requires real research on the pipeline and every other lever. It runs alongside experiments and must not block them.

**Rules**
- **Sources first.** Start from the 102 sources already in `outputs/handoff/v13/SOURCES.jsonl` and the v12/v13 dossiers. Add new ones to `outputs/handoff/v14/SOURCES.jsonl` with: url, authors or org, year, venue or type, a short exact quote holding the number, and access date. If a source cannot be opened, mark the claim "unverified". Never invent model names, numbers or links.
- **Research drives experiments.** An experiment row on the BOARD that changes the method must cite at least one source ID, or an internal measurement, in its `question` column. An idea backed by a source and tied to a measured error group becomes a BOARD row. An idea with neither is only logged.
- **When to research.** Do it while jobs run (instead of idle sleep), and before opening any new experiment family. Each question gets a 45-minute timebox.
- **Daily output.** Update `outputs/handoff/v14/RESEARCH.md` once a day (about 22:00 VN), ≤ 2 pages. Each session writes its own section: questions asked, findings with source IDs, which BOARD rows they produced, and what to try next. Also keep `outputs/handoff/v14/PIPELINE.md`. For **each pipeline step**, from audio decode and ASR through normalisation, context build, demo selection, prompt render, decoding, parser, agent loop, grounding, ask/finish, ToolEnv and output, it records: the current choice, the best evidence-backed practice (source ID), the gap, and the planned or done experiment.

**Depth standard (the user demands truly thorough research)**
- **Read the source itself.** Abstracts and blog summaries do not count. Read the method, the experiment and the appendix sections. Also read the official code or config when it exists: training script, chat template, data format, hyperparameter files. Record the exact section, table or file that each number comes from.
- **Three primary sources per question, at minimum.** Use papers, model cards or official repos. At least one must be code or config. Also look for **counter-evidence**, meaning papers or issues where the technique did not help, and record it.
- **Extract the details, not the slogan.** For each recipe, fill a table: data size, number of turns, render format, loss mask, LR, epochs, batch, LoRA rank and modules (or full), base model, benchmark and score, hardware. Leave a cell empty with "not reported" rather than guessing.
- **Fit check against our constraints:** ≤ 5B LLM and < 6B total, Vietnamese, spoken input, about 1k train dialogs, 30 s on A30, offline, release before 26/10/2026, and licence. Mark each finding as *applies*, *applies with change* or *does not apply*, with the reason.
- **Cross-check every number.** Record the number from two places (for example the paper table and the repo README or leaderboard). If they differ, record both.
- **Research gate before F3.** FIX may launch F1 and F2 at once. Before the F3 full retrain, FIX must finish FIX questions 1, 2 and 4 to this depth (about 3–4 h) and write a "recipe check" section in RESEARCH.md. It compares our planned config with the published ones, line by line, and states any change made because of it. SHIP finishes questions 1 and 2 before S3 inference tweaks.
- **Self-review.** At the end of each day, re-open 3 random claims in RESEARCH.md and check them against their sources again. Fix or downgrade any that fail, and log the check.

**FIX research questions (training side)**
1. How strong small function-calling models are trained on **multi-turn** trajectories: APIGen-MT/xLAM-2, ToolACE, Hammer, Granite, Qwen tool use. Cover render, per-step targets, loss masking, epochs, LoRA vs full, which modules, and how they handle observations and history.
2. Known causes of **"loss goes down, rollout gets worse"** in agent SFT: exposure bias, template or stop mismatch, chat-template pitfalls of Qwen3/Qwen3.5 thinking tags, and the remedies (DAgger, on-policy data, RFT/STaR).
3. **Data efficiency with about 1k dialogs:** augmentation that preserves grounding, and verified synthetic generation that avoids fabricated IDs (T005's failure).
4. LoRA capacity choices for 4B models (rank, all-linear vs attention-only, LR) and the evidence behind them.

**SHIP research questions (pipeline and inference side)**
1. **Agent loop design for stateful tool use** with small models: ReAct vs plan-then-execute, state or observation trackers, ask/finish decisions (τ-bench, BFCL multi-turn and the best small-model systems on them).
2. **Decoding:** constrained or grammar decoding for tool calls and IDs (XGrammar, Outlines, LMFE) on transformers and T4, with latency evidence.
3. **Demo selection** beyond MMR (Set-BSR, coverage-aware selection) and how fine-tuned models use demos.
4. **Spoken input:** cascaded vs end-to-end SLU, ASR error propagation, contextual biasing and n-best, and Vietnamese ASR under 1B (WER with sources).
5. **Alternative base models** ≤ 5B released before 26/10/2026 with tool-calling evidence (BFCL) and Vietnamese evidence. Test a swap only if the sources justify it.
6. **Latency on A30:** what is known about Qwen3.5-4B throughput with transformers vs alternatives, so the 30 s limit stays safe.

Send the user a Vietnamese message (≤ 8 lines) when research finds something that should change the plan.

## 5. Safety essentials (the only limits)

1. **Kaggle:** one GPU job per account, with the v7.2 claim lock (`outputs/handoff/kaggle-claims.json`). Never cancel or overwrite another session's job. A v13 job `T053` may still be running on acc7: leave it, record its end, and do not use its result. Keep everything private and remind the user to share with the group **"Zalo AI Challenge 2026"**. Weekly quota reset on 07/11 07:00 VN, so the full quota is available now.
2. **Mac:** one model job at a time (`outputs/handoff/mac-model.lockdir`), because two models do not fit in 36 GB of RAM.
3. **Disk:** stop new Mac work below 60 GiB free. Never delete BEST artifacts, data, `.git`, `.worktrees`, tokens or `.venv` (see `disk-policy.md`). Do not keep intermediate checkpoints locally.
4. **Competition legality:**
   - train, demos and checkpoint selection use only the train partition and train-heldout;
   - no labels on Kaggle beyond input + audio + environment;
   - LLM < 5B, total < 6B;
   - models released before 26/10/2026 with a suitable licence;
   - no external model at inference;
   - one ToolEnv per sample;
   - 30 s watchdog.
5. **Not allowed:** merge to `main`, force-push, spending money, portal or Drive submission (backing up to the user's Drive per `disk-policy.md` is fine), helpers or subagents, browser control, absolute paths in commits. Run unittest + Ruff before each code commit.

"Train full" is **authorised** for F3/F4 by this prompt. No other gates apply. Report to the user in Vietnamese (≤ 8 lines) whenever a model beats BEST, when F1 finds the cause, or when something blocks you.
