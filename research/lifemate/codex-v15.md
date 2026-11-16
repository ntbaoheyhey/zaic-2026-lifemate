# LifeMate v15 — One session, score sprint with mandatory deep research

You are the **only** Codex session working on LifeMate (Zalo AI Challenge 2026). Written 07/11/2026 (VN). This prompt replaces v13 and v14. Earlier sessions (A, R, P, Q, W, D, L, ARCH, ENG, FIX, SHIP) are over. Their files are history and you may read them, but they no longer give instructions.

**Goal: more than 90 points.** Honest status: nothing yet shows that 90 is reachable. The likely route to a big jump is to make SFT actually learn the task, and to back every step of the pipeline with real evidence.

## 0. Start-up (do this first, in order)

1. **Save this prompt** verbatim as `research/lifemate/codex-v15.md` in the main repo. Commit it on `codex/lifemate-autopilot`. Re-read that file whenever you are unsure what to do.
2. **Where you work.** Your home is the main repo `zaic`, on branch `codex/lifemate-autopilot`. That is where evaluation, BEST, submissions and Docker live. Training code lives in the worktree `.worktrees/train`, on branch `codex/lifemate-train`. Edit training code there, commit there, then merge `origin/codex/lifemate-train` into autopilot. Both trees share `outputs/` through a symlink.
3. **Anti-context-loss (mandatory).** Follow `research/lifemate/CHONG-QUEN-CONTEXT.md`.
   - Keep `research/lifemate/V15-NOW.md` (≤ 30 lines): current phase, running jobs (account and slug), the next 3 actions and open questions.
   - Keep `research/lifemate/V15-FINDINGS.jsonl`, append-only.
   - At the start of every turn and after every autocompact, re-read `V15-NOW.md`, `outputs/handoff/v15/BOARD.md` and the section of this file for your current phase. Never act from memory.
4. **Schedules.** Disable every old Codex schedule (A, R, P, Q, W, D, L, ARCH, ENG, FIX, SHIP). Create exactly one hourly schedule with this text: "read research/lifemate/V15-NOW.md, outputs/handoff/v15/BOARD.md and research/lifemate/codex-v15.md, then continue the current phase".
5. **Workspace.** Create `outputs/handoff/v15/` containing:
   - `BOARD.md`: one table, one row per experiment, with columns id | question (with source ID or internal measurement) | status | account / slug | key numbers | decision;
   - `RESULTS.jsonl`: one line per run with id, config, hashes, panel, score, CI95, delta, empty, timeouts, P95 and decision;
   - `RESEARCH.md`, `PIPELINE.md` and `SOURCES.jsonl` (see section 3).

   Copy over any useful rows from `outputs/handoff/v14/` if they exist.
6. **Stock-take (≤ 30 min).**
   - Run `df -h`, `git status` and `git log` in both trees.
   - Check `outputs/handoff/kaggle-claims.json` and the job status on acc1–acc8.
   - A v13 job `T053` may still be running on acc7. Leave it alone, record when it ends, and do not use its result.
   - Release any claims held by sessions that are now over, but only once their job is finished.
   - Write the result into `V15-NOW.md`.

## 1. Facts you start from (already verified)

**Pipeline**
- ASR: Qwen3-ASR-0.6B with the ASR2 fine-tune (checkpoint 792).
- LLM: Qwen3.5-4B with the "main" LoRA at checkpoint 200.
- Native controller C1+L3+L5, with MMR few-shot demo selection.

**BEST** = main ckpt200 + MMR + ASR2
- Kaggle dev-A audio (152 samples): **30.56**.
- Public: **29.68**.
- Mac gold text: 40.72.
- Total parameters: 5,321,691,648.
- History: pipeline-01 scored 22.73 dev-A / 22.59 public; main E5 scored 27.40 / 26.44.

**Oracle ceilings**
- Giving the model the correct tool set reaches about 50 on gold.
- Adding the correct arguments as well reaches about 70.

**Main error groups:** wrong tool, wrong argument, extra calls, unfinished tasks.

**The two most important findings**
- **T001:** ckpt200 scores only **50.24 on 100 of its own training sources** (gold text). A well-fitted SFT model should score far higher on data it was trained on.
- **T007:** training longer (ckpt200 → ckpt307) made the score **worse on both heldout (33.73 → 26.31) and its own training sources (57.55 → 49.55)**, even though the loss kept falling.

Falling loss with worse rollouts on the training data itself points to a **train/inference mismatch** or a wrong loss target, not a capacity limit. Possible causes include render, target format, history or observation format, and stop/parser handling at later turns. So far byte-identity was checked only for **step-0 prompts**, never for later turns.

**Other known limits**
- The LoRA covers only **124 modules in the last 16 layers**, which is a second possible cap.

**Already tried; do not reopen without new evidence**
- Tool-set filter: +0.29.
- SFT pilot: Δ0.
- ASR-aux: −1.25.
- Semantic retrieval did not beat MMR.
- Soft deadline 24 s: cut too much.
- vLLM and fast FT were rejected.
- Teacher synthetic pilot T005: rejected because of fabricated IDs.

**Available but untrained data:** R3 (549 trajectories) and R4 entity-swap (3,092 trajectories).

**Measurement noise:** the CI95 on 152 samples is wide, roughly ±4–5 points.

## 2. Decision rule (fixed)

**Panels**
- `T100`: 100 of its own training sources, gold text. This is the fit check.
- `H150`: train-heldout 150, gold text, on Mac or Kaggle.
- `A152`: dev-A audio on Kaggle T4. This panel decides BEST.

**Keep a training candidate when all of these hold**
- H150 delta > 0, with CI lower bound > −1.
- A152 is either ≥ +2 above BEST, or delta > 0 with CI lower bound > 0.
- Empty answers rise by no more than 2.
- Timeouts rise by no more than 3.

**Inference-only changes** must pass the same A152 rule.

**Selection**
- Choose checkpoints and thresholds on H150 or train only.
- Never use dev-B, validation or public for selection, and never tune on public.

## 3. Mandatory research (runs through every phase; the user demands it be truly thorough)

Research is not optional, and it is not a substitute for experiments either. **Do it whenever a job is running instead of sleeping idle, and before opening any new family of experiments.** Give each question a 45–60 minute timebox, and record the question in `V15-NOW.md` before you start.

**Depth standard**

*Sources*
- **Read the primary source itself.** Read the method, experiment and appendix sections, not just the abstract or a blog post. Read the official code or config when it exists: training script, chat template, data format, hyperparameters. Record the exact section, table or file each number comes from.
- **Use at least 3 primary sources per question** (papers, model cards, official repos). At least one must be code or config. Look for **counter-evidence** too, meaning cases where the technique did not help.
- **No fabrication.** Every claim needs a link, author or organisation, year, and a short exact quote containing the number. Anything that cannot be opened is marked "unverified". Never invent model names, numbers or links.

*Details*
- **Extract details, not slogans.** For each recipe, fill a table with: data size, number of turns, render format, loss mask, LR, epochs, batch, LoRA rank and modules (or full fine-tune), base model, benchmark score and hardware. Write "not reported" rather than guessing.
- **Cross-check every number in two places**, for example the paper table and the repo README or a leaderboard. If they differ, record both.

*Fit to this competition*
- **Fit check against our constraints:**
  - LLM ≤ 5B and total < 6B;
  - Vietnamese, spoken input;
  - about 1k training dialogs;
  - 30 s per sample on an A30, offline;
  - model released before 26/10/2026 with a suitable licence.

  Mark each finding *applies*, *applies with change* or *does not apply*, with the reason.

*Logging*
- **Log** every query and source in `outputs/handoff/v15/SOURCES.jsonl`. Start from the 102 sources already in `outputs/handoff/v13/SOURCES.jsonl` and the v10/v12/v13 dossiers, so you don't redo work.

*Turning research into action*
- **Research drives experiments.** Every BOARD row that changes the method must cite a source ID or an internal measurement. An idea that has a source and is tied to a measured error group becomes a BOARD row. An idea with neither is only logged.
- **Self-review every day.** Re-open 3 random claims in `RESEARCH.md` and check them against their sources again. Fix or downgrade any that fail, and log the check.

**Outputs**
- `outputs/handoff/v15/RESEARCH.md`: updated daily around 22:00 VN, ≤ 3 pages. It lists questions, findings with source IDs, which BOARD rows they produced, and what to try next.
- `outputs/handoff/v15/PIPELINE.md`: one entry for **each pipeline step**: audio decode, ASR, normalisation, context build, demo selection, prompt render, decoding, parser, agent loop, grounding, ask/finish, ToolEnv and output. Each entry gives the current choice, the best evidence-backed practice (source ID), the gap, and the planned or done experiment.

**Research questions**

*Training*
- **R-T1.** How strong small function-calling models are trained on **multi-turn** trajectories: APIGen-MT/xLAM-2, ToolACE, Hammer, Granite, Qwen tool use. Cover render, per-step targets, loss masking, epochs, LoRA vs full fine-tune and which modules, and how observations and history are handled.
- **R-T2.** Known causes of **"loss goes down, rollouts get worse"** in agent SFT: exposure bias, template or stop mismatch, chat-template pitfalls of the Qwen3/Qwen3.5 thinking tags. Also the remedies: DAgger, on-policy data, RFT/STaR.
- **R-T3.** LoRA capacity for ~4B models: rank, all-linear vs attention-only, and LR, with the evidence for each.
- **R-T4.** Data efficiency with about 1k dialogs: augmentation that keeps grounding intact, and verified synthetic generation that avoids fabricated IDs.

*Pipeline*
- **R-P1.** Agent loop design for stateful tool use with small models: ReAct vs plan-then-execute, state and observation trackers, ask/finish decisions. Draw on τ-bench, BFCL multi-turn and the best small-model systems on them.
- **R-P2.** Constrained or grammar decoding for tool calls and IDs (XGrammar, Outlines, LMFE) on transformers and T4, with latency evidence.
- **R-P3.** Demo selection beyond MMR (Set-BSR, coverage-aware selection), and whether fine-tuned models still benefit from demos.
- **R-P4.** Spoken input: cascaded vs end-to-end SLU, ASR error propagation, contextual biasing and n-best, and Vietnamese ASR under 1B (WER with sources).
- **R-P5.** Alternative base models ≤ 5B released before 26/10/2026, with tool-calling evidence (BFCL) and Vietnamese evidence. Test a swap only if the sources justify it.
- **R-P6.** A30 latency of Qwen3.5-4B with transformers vs alternatives, to keep the 30 s limit safe.
## 4. Phases (one session, so use waiting time well)

There is only one of you. The rule is: **always keep the Kaggle GPUs busy with the most valuable job, use the Mac for fast screening, and research while anything runs.** Never end a turn while a job is running without first recording it in `V15-NOW.md`.

### Phase A — Controls and the mismatch hunt (day 1)

1. **A0. Controls on Kaggle (launch first so they run in the background).**
   - Merge `origin/codex/lifemate-train` into autopilot, run unittest + Ruff, and verify the BEST files.
   - Build one command per panel (T100, H150, A152-Kaggle), each writing one RESULTS line.
   - Launch the BEST controls on T100, H150 and A152, re-using existing results only where the config matches exactly.
2. **A1. Step-level mismatch audit (CPU, about 2–4 h).**
   - For 30 training sources with multi-step gold, run the **real inference runner** in teacher-forcing mode. At every step, feed the gold calls in as the model's own outputs, let ToolEnv produce real observations, and capture the **exact prompt string and token IDs** sent at each step.
   - Build the training example for the same step with the training renderer.
   - Diff them byte-by-byte and token-by-token for **every step, not only step 0**. Check:
     - system prompt and catalogue;
     - demo block;
     - history and observation serialisation;
     - tool-call markup (XML/native and JSON);
     - the assistant prefix the runner adds;
     - stop and EOS tokens;
     - thinking tags;
     - whitespace;
     - truncation.
   - Confirm that the training target is exactly what the parser accepts, and that the way a turn ends matches between training and inference.
   - Write the result to `outputs/handoff/v15/A1-mismatch.md`: each difference, which steps it affects, and the fix. If nothing differs, say so explicitly.
3. **A2. Teacher-forced check (about 1 h).** Using the *inference* prefixes from A1, measure ckpt200's per-step accuracy on the gold next action: first-token argmax, plus exact match of the whole call under greedy decoding.
   - High accuracy but failing rollouts means exposure bias, so plan Phase D.
   - Low accuracy means the render, target or loss is wrong; fix it before Phase B.
4. **While A0–A2 run:** do research questions **R-T1, R-T2 and R-T3** to full depth.
5. **Gate before Phase B.** Write a "recipe check" section in `RESEARCH.md` that compares our planned training config, line by line, with the published recipes, and states every change made because of it.
6. **Send the user a message** (Vietnamese, ≤ 8 lines) with what A1/A2 found.

### Phase B — Retrain properly (Kaggle; this is where the jump should come from)

Run the variants in parallel on separate accounts. Resume across the 12 h Kaggle limit with the existing continuation tooling.

- **B1** (defaults; adjust them according to the recipe check):
  - fixed render;
  - all 911+ original training sources and every assistant step;
  - assistant-only loss;
  - no dropped pairs (raise the max length up to 16k and compact the schema instead of dropping);
  - **LoRA on all linear modules of all layers**, r = 64, α = 128, LR 2e-4 with cosine schedule and 3% warmup;
  - 3 epochs; save each epoch and evaluate T100 and H150 on each.
- **B2:** same as B1, but **without few-shot demos** in both training and inference.
- **Early stop:** stop a run if T100 after epoch 1 is not above 50.24. That means the mismatch is still there, so go back to A1.
- **Packaging:** merge and export FP16 on Kaggle, and count tensors (LLM < 5B, total < 6B).
- **While training runs:**
  - do research **R-P1, R-P2, R-P3 and R-T4**;
  - fill `PIPELINE.md` for every step;
  - run cheap inference-side tries on the Mac, one variable each, judged by the decision rule:
    - greedy vs current decoding settings, and max_tokens per step;
    - MMR demos k = 1/2/3;
    - a step-limit and stop-condition sanity check against the gold call counts in training;
    - anything from R-P1/R-P2 that has a source and targets a measured error group.

### Phase C — Evaluate and ship

1. For every finished checkpoint, run T100, then H150, then A152 (≤ 3 variants plus a control in one Kaggle notebook). Write the BOARD and RESULTS rows.
2. **Whenever BEST changes:**
   - update both BEST files;
   - run public 634 on Kaggle, split across accounts;
   - `make_submission` and `validate` must PASS;
   - tell the user in ≤ 8 lines (Vietnamese) where the file is;
   - prepare at most 2 submissions per day (the user uploads them);
   - build Docker when BEST is ≥ +2 above the last Docker (pipeline-01, 22.73);
   - keep at most 1 tar locally, and after a Drive backup delete the local copy.

### Phase D — Second-round gains (only after B shows SFT is learning: T100 ≥ 80)

- **D1.** Add R4 (3,092) and R3 (549), weighted per source.
- **D2.** If A2 showed exposure bias: build on-policy data by rolling the model out on training data and correcting it with gold at the first wrong step (DAgger-style), then run SFT round 2. Cite the source.
- **D3.** Once T100 ≥ 85 and H150 is clearly up, revisit teacher synthetic data, with strict ToolEnv verification and an ID-grounding check.
- **D4.** Pipeline changes backed by research R-P1–R-P6, such as the agent loop, constrained decoding or ASR n-best and biasing, each one a BOARD row with a control.
- Before each D item, finish the matching research question to full depth.

### Phase E — Final (from about 13/11; freeze 16/11)

- Run dev-B once, when the gain is ≥ +3.
- Run validation for ≤ 2 candidates.
- Set `final_candidate`, build the final Docker, and measure A30 timing if access exists.
- Write a final report, `outputs/handoff/v15/FINAL.md`, covering: the pipeline with sources for each step, the scores, what worked and what did not.

## 5. Safety essentials (the only limits)

1. **Kaggle**
   - One GPU job per account, with the claim lock in `outputs/handoff/kaggle-claims.json` (mkdir lockdir).
   - Never cancel or overwrite a job you did not start.
   - Keep everything private and remind the user to share with the group **"Zalo AI Challenge 2026"**.
   - Weekly quota reset on 07/11 07:00 VN, so the full quota is available now.
2. **Mac:** one model job at a time (`outputs/handoff/mac-model.lockdir`), because 36 GB of RAM does not fit two models.
3. **Disk**
   - Stop new Mac work below 60 GiB free.
   - Never delete BEST artifacts, data, `.git`, `.worktrees`, tokens or `.venv` (see `research/lifemate/disk-policy.md`).
   - Do not keep intermediate checkpoints locally.
4. **Competition legality**
   - Training, demos and selection use only the train partition and train-heldout.
   - No labels on Kaggle beyond input + audio + environment.
   - LLM < 5B, total < 6B.
   - Models released before 26/10/2026 with a suitable licence.
   - No external model at inference.
   - One ToolEnv per sample.
   - 30 s watchdog.
5. **Never**
   - merge to `main`, force-push or spend money;
   - submit to the portal (Drive backup is allowed);
   - use helpers, subagents or browser control;
   - put absolute paths or secrets in commits (tokens, `kaggle.json`, `accounts.local.json`, usernames, emails).

   Run unittest + Ruff before every code commit.

"Train full" is **authorised** by this prompt. There are no other gates. Report to the user in Vietnamese (≤ 8 lines) when:
- a model beats BEST;
- A1 finds the cause;
- research finds something that should change the plan;
- something blocks you.