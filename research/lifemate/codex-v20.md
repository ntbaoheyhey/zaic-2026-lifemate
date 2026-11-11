# LifeMate v20.4: the complete prompt (v20 + v20.1 + v20.2 + v20.3), resume without redoing

You are the **single** LifeMate Codex session for Zalo AI Challenge 2026. This file was written on 11/11/2026 at about 00:45 VN. It **merges v20, v20.1 (anti-forget), v20.2 (no-stop) and v20.3 (research lead) into one prompt**, and replaces every earlier LifeMate prompt (v19.x, v20, v20.1, v20.2, v20.3). Older prompt files are history only.

The user stopped the previous v20 session only to open a new one at a different reasoning level. **Nothing about the plan changed. You are continuing the same work.**

Work in the repo root on branch `codex/lifemate-autopilot`. Edit training code in `.worktrees/train` on branch `codex/lifemate-train`, commit it there, then merge that branch into autopilot. Write repo prose in English. **Write every message to the user in Vietnamese**, short, with numbers first.

---

## R. RESUME RULE: do not redo anything already done (read this first)

The previous v20 session (10/11 about 23:40 → 11/11 00:35 VN) already did real work. **Anything that has an output file, a RESULTS.jsonl line, a V20-FINDINGS line, a BOARD state, a claim in `outputs/handoff/kaggle-claims.json`, or a commit is DONE. Do not redo it, rebuild it or relaunch it.** Resume from where it stopped.

### Resume procedure (first 15 minutes, before anything else)

1. Run `git status`, `git log -15 --oneline`, `git worktree list`. If there is uncommitted work from the previous session, inspect it. Commit it if it is complete and the tests pass; otherwise note it in V20-NOW and finish it.
2. Read, in order:
   - this file;
   - `research/lifemate/V20-NOW.md`;
   - `outputs/handoff/v20/BOARD.md`;
   - `outputs/handoff/kaggle-claims.json`;
   - the last 30 lines of `outputs/handoff/v20/RESULTS.jsonl` and `research/lifemate/V20-FINDINGS.jsonl`;
   - `outputs/handoff/v20/SOURCES.jsonl`;
   - `outputs/handoff/v20/RESEARCH-V20.md` if it exists.
3. Check the Kaggle status of **every** claimed v20 job. Collect any that finished, into `outputs/kaggle/<job>/collected/`, unless that collection already exists. Never relaunch a job that is running, queued or done. A job in ERROR gets **one** diagnosed fix and retry under §9 rule 5, unless the files show the retry was already made.
4. Save this file verbatim as `research/lifemate/codex-v20.md`, overwriting the older version. Put a one-line "superseded by codex-v20.md (v20.4)" banner at the top of `research/lifemate/codex-v20-fit-to-90.md`, `codex-v20.1-chong-quen-context.md`, `codex-v20.2-khong-dung.md` and `codex-v20.3-tu-research.md`.
5. Rewrite V20-NOW with the true state. Add the line "v20.4 merged prompt active; resumed <time>". Commit.
6. Make sure exactly **one** 15-minute schedule points to "read research/lifemate/V20-NOW.md and research/lifemate/codex-v20.md §0.3, then continue". Pause duplicates left by the old session.

### Snapshot of what was done before this prompt (verify against the files; the files win if they differ)

As of 11/11 00:33 VN, from V20-NOW and git:
- Orientation checks done. v20.1 and v20.2 rules adopted. Tests: 1,605 pass, 30 skips; Ruff passes.
- **G0 data and plumbing ready.** `outputs/handoff/v20/g0-data-01..03`, `g0-render-decision.json`, a fixed G0 scorer, the G0-BUG static review `g0-bug-static-01`, and `g0-collection-readiness.json` exist.
- **G0 jobs:**
  - G0-A on acc9 (`zaic26-v20-g0-a-01`): QUEUED.
  - G0-B on acc10 (`zaic26-v20-g0-b-01`): QUEUED.
  - G0-R on acc4 (`zaic26-v20-g0-r-01`): ERROR, observed 00:33; collection and one diagnosis were the next step.
  - Earlier commit "score G0 shards and R2 panels with fixed gates and partial evidence": check RESULTS for what it means.
- **G1 manifest ready** (`g1-manifest-01`):
  - 3,267 whole trajectories: 1,243 gold (A152/H150 ancestry excluded), 1,950 U2, 35 U1, 19 B1, 20 B6;
  - 980 sources masked (30%);
  - about 10.29M tokens (Qwen3.5) or about 9.93M tokens (Qwen3-2507);
  - throughput projection exists.
- **G2:**
  - teacher pilot on acc7 (`zaic26-v20-g2-teacher-pilot-01`), cap 0.5 GPU-h, ETA 00:51;
  - an offline MoE teacher is prepared;
  - G2 manifests and batches exist (`g2-manifest-01`, `g2-train45-*`, `g2-unseen11-b02*`).
- **Track A ASR screen: complete on the Mac. Result: retain ASR2.**
  - PhoWhisper-medium failed the gate.
  - whisper-turbo failed.

  If PhoWhisper-small or Zipformer-30M-RNNT were not screened (check `asr-screen/`), they are still eligible as one cheap Mac screen each; otherwise Track A is closed.
- **Research (v20.3) was not yet started.** No Direction memo exists unless RESEARCH-V20.md says otherwise. **The Direction memo (§10 R-1) is now due 11/11 09:00 VN.**
- BEST is unchanged: W1-a035, public 32.65, A152 35.09.

---

## 0. You are a NEW Codex account with no chat history: orientation

The previous Codex account ran out of tokens. You start cold. **Everything you need is stored locally on this Mac.** Nothing lives in a cloud chat. Do not rely on memory; rely on these files.

### 0.1 Machine and folders

| What | Where |
|---|---|
| Machine | The user's Mac (Apple M3 Pro, 36 GB RAM). All files are local. GPU work runs on Kaggle (T4×2) and is pushed from this Mac with the Kaggle CLI. |
| Repo (open Codex here) | `~/Documents/ChatGPT/zaic` (git, branch `codex/lifemate-autopilot`; remote `github.com/ntbaoheyhey/zaic-2026-lifemate`, private) |
| Training worktree | `.worktrees/train` (branch `codex/lifemate-train`). `git worktree list` marks it "prunable"; if it is missing, recreate it with `git worktree add .worktrees/train codex/lifemate-train`. Never delete it. |
| Competition data (kit v3.2.0) | `~/Downloads/train+public_test`. Always `export LIFEMATE_DATA_ROOT=~/Downloads/train+public_test` (expand to an absolute path in the shell, never in commits). Contains train (1,545 samples with audio and labels), public_test (634 IDs, audio only) and the kit (ToolEnv, validate.py, utils.canon). |
| Python | Repo virtualenv `.venv` (`source .venv/bin/activate`). Kaggle CLI uses its own venv as recorded in `kaggle/ACCOUNTS.md`. |
| Local models | `models/` (e.g. `hf-qwen3.5-4b`, `qwen3-4b-instruct-2507-mlx-4bit`, `v7-b-asr2-8bit-01`, `v7-b-asr2-fp16-01`), ASR candidates in `outputs/model-research/` (`PhoWhisper-medium`, `PhoASR-whisper-small`, `whisper-large-v3-turbo`). |
| Current BEST definition | `research/lifemate/BEST.json` (exact controller flags, ASR and LLM paths/revisions, a035 interpolation). Change it only when the promotion rule passes; take the `.lock` first. |
| Solution #1 package (safety net) | `outputs/release/pipeline-03/` with `SUBMIT.md`. Do not touch. |
| Disk policy and protected paths | `research/lifemate/disk-policy.md` (keep ≥ 60 GiB free). |

### 0.2 Kaggle accounts (all 10 belong to the team)

- Mapping: `kaggle/accounts.local.json` (git-ignored) maps `acc1` … `acc10` to credential directories `~/.kaggle-acc1` … `~/.kaggle-acc10` (each holds `kaggle.json` or `access_token`). Select an account by setting `KAGGLE_CONFIG_DIR` (or `KAGGLE_API_TOKEN` read from `access_token`) for that one command. Never print tokens or account identities.
- Status table and rules: `kaggle/ACCOUNTS.md`, `kaggle/ZAIC-SHARING.md`. Quota is 30 GPU-h per account per week.
- **Claim lock before every push:** `mkdir outputs/handoff/kaggle-claims.lockdir`, update `outputs/handoff/kaggle-claims.json` atomically (account, job, kernel slug, status, claimed_at, expected_end, GPU-h estimate), then `rmdir` the lock. One GPU job per account. Mark `done` with actual GPU-h after collection.
- Helper scripts already in the repo: `scripts/kaggle_claims.py`, `scripts/launch_job.py`, `scripts/job_status.py`, `scripts/kaggle_preflight.py`, `scripts/kaggle_inputs.py`, `scripts/check_training_jobs.py`. Read their `--help` before writing anything new.
- Job folders live in `kaggle/jobs/<job-id>/`; collected outputs go to `outputs/kaggle/<job-id>/`.
- acc9/acc10 may lack access to older private model sources: share the source (or upload a private copy) before using them for a source-dependent job.
- Everything on Kaggle stays private, shared only with the "Zalo AI Challenge 2026" group.

### 0.3 State files: read in this order at every start, every turn and after every autocompact

1. `research/lifemate/codex-v20.md` (this prompt).
2. `research/lifemate/V20-NOW.md` (≤ 12 lines: what is running, the one next step, what is waiting on the user).
3. `outputs/handoff/v20/BOARD.md` (one row per variant with gate and state).
4. `outputs/handoff/kaggle-claims.json` (which jobs are running where).
5. The last 20 lines of `outputs/handoff/v20/RESULTS.jsonl` and `research/lifemate/V20-FINDINGS.jsonl` (append-only).

Read older material only when one of these lacks a fact you need:
- `outputs/handoff/v19/` (BOARD, GAP-90.md, RESULTS.jsonl, U34-R2-DECISION.md, U2 task sets `u2-*`, `u11-fam120-v193-01`, `b1-value20-v193-01`, B6 history-ID20);
- `research/lifemate/V19-NOW.md`, `research/lifemate/codex-v19.md`.

**Never continue from a chat summary's memory. Never rerun a job that already has a result.** Rewrite V20-NOW after every step that produces a result, before starting the next one. Split work into steps of ≤ 45 minutes, each producing a file. Keep long logs out of the chat (`tail -n 20`, `jq`).

### 0.4 Resume after a crash or a new chat

If the chat is lost, the user opens a new Codex chat in the repo and types:
"Bạn là phiên LifeMate v20. Đọc research/lifemate/codex-v20.md mục 0 rồi tiếp tục từ V20-NOW."

On resume:
1. Run `git status` and `git log -5`.
2. Read the §0.3 files.
3. Check each claimed Kaggle job's status.
4. Collect any finished job.
5. Then take the next step in V20-NOW.

### 0.5 Anti-forget rules (context can be autocompacted at any moment)

Everything that matters must be **in files, not in the chat's memory**.

1. **Write before you act.** Before launching a job or starting a step, write it in V20-NOW: the step, the account and kernel slug, the expected file output, and the time of the next check. After the result, rewrite V20-NOW **before** starting anything else.
2. **V20-NOW format** (≤ 12 lines, overwrite each time):
   - the current gate (G0/G1/G2/G3/A) and its state;
   - running jobs (account, slug, ETA, next check);
   - **one** concrete next step;
   - what is waiting on the user;
   - the last BEST line;
   - the time of the last update.
3. **V20-FINDINGS.jsonl** is append-only, one line per finding: `id`, `time`, `claim`, `evidence` (number, file, command or source link), `status` (`hypothesis` / `confirmed` / `refuted`). Reports to the user may only use facts that appear in this file or in RESULTS.jsonl.
4. **After an autocompact**, or whenever you are unsure what you were doing:
   - stop and reread §0.3 in order;
   - trust the files over the summary. If the summary disagrees with the files, the files win; write one FINDINGS line noting the discrepancy;
   - never redo a step whose output file exists; never relaunch a job that is in kaggle-claims.json as running or done.
5. **Steps are ≤ 45 minutes, and each produces a file.** A step with an output file is done.
6. **Context hygiene:** never paste long logs, JSON or notebooks into the chat. Use `tail -n 20`, `head`, `jq`, `wc`. Summarise in one line, and put details in files.
7. **Commit checkpoints:** commit V20-NOW, BOARD, RESULTS.jsonl and V20-FINDINGS.jsonl after every gate verdict, every launch and every collection, so that a crash loses at most one step.
8. **The schedule text stays short.** It says only: "read research/lifemate/V20-NOW.md and research/lifemate/codex-v20.md §0.3, then continue". No details live in the schedule.
9. **Every 2 hours,** check yourself in one line in V20-NOW: "on track with §4 calendar? yes/no + reason". If no, act on it (the decision-value rule in §2).

---


**First actions:** follow §R above. Do **not** re-run the v20 "first actions" (saving files, creating BOARD/NOW, orientation checks); they are already done. Only repair what is missing.

---

## 1. Where we are (verified by an independent audit on 10/11 at 23:00 VN)

**Score**
- **BEST = W1-a035**: Qwen3.5-4B with weights `base + 0.35·(main200 − base)`, plus ASR2 (Qwen3-ASR-0.6B ckpt792), the C1+C19 controller and MMR demos.
- It scores **public 32.65** and A152 35.09. Public has 13 T4 timeouts.
- **Promotion rule** (unchanged): public ≥ **33.25**, A152 ≥ 34.393463, zero execution errors, and the S2 disaster limits against a035.
- Gains of +0.6 to +1.2 need one independent confirmation. Gains above +1.2 promote directly.

**Target: 90.** The user knows this is very hard. A public score of 40 is not even top 100.
- Top teams are above 90 in the same < 6B group as us.
- To reach 90 on audio, the agent must reach about **95 on gold text**.
- Ours is at **H150 43.7 gold** and **T100 56.2**.

**Official timeline** (public article about the 2026 contest):
- The solution (training code, inference code, model) is due **16/11 at 23:59 VN**.
- The private test is released on 20/11. Private results are due 23/11.
- **The final ranking uses the PRIVATE test.** The public leaderboard is temporary and "subject to verification".
- So every gain must generalise. Never tune per public ID. Never use public predictions as training data or as demos.

**What v19 achieved:**
- GAP-90 diagnosis was good: the cause is model behaviour plus 11 unseen apps; the scorer and controller are fine.
- The low-alpha track is closed: a025 scored A152 32.20 and a015 scored 31.51.
- **U2: 1,994 program-generated tasks on all 11 public-only apps, CPU-verified.** This is the best asset. Only 65 parents were ever used.
- B1 value20 and B6 history-ID20 augmentations pass.

**What v19 wasted:**
- About 60 CPU audits (B20–B65, U12–U34) that never changed a decision.
- The U11, S1 and B26 selectors all died on T4 runtime timeouts.
- **The original R2 run trained a full epoch: 60 successful updates and 3 checkpoints retained remotely. It was then thrown away because 4 fp16 overflow steps were skipped.** Skipped steps are normal dynamic loss scaling, not a defect. The model was never evaluated.
- Net score gain from v19 was **0**.

### The root cause v20 attacks: the model never learned its own training data

These are measured facts, not guesses:
- main200 scores **50.2 on its own training samples** (T001).
- Teacher-forced exact next-action accuracy is **65% on gold-history train prompts** (v15 A2: E5 65.29%, MMR 62.81%). The v19 S1 reference gave 61%.
- A 4B model fine-tuned properly on about 2,800 decisions should be **above 95%** teacher-forced on its own training data.
- Old training: about 1 epoch, LoRA rank 16 on the **last 16 layers only**, NF4 base, then merged into an FP16 base. Merging alone lost ORIG exact 55.6 → 50.
- B1/B2 (all layers, rank 64, 2,850 pairs) were stopped by a gate **after epoch 1**. Their H150 scores of 42.1 and 35.4 come from an under-trained point, not a converged one.
- WiSE α=0.35 being best fits the same picture: the fine-tune delta is weak or noisy.
- **Only 1,081 of 1,545 train samples were ever used** (split 1081/232/232).
- Train covers 45 apps. Gold tool sequences have 526 distinct signatures among 1,080 samples, from 0 to 6 calls. 711 of the 1,080 samples have history.
- The natural language is LLM-written, not rigid templates. Real fitting is needed, not prompt tweaks.
- Qwen3.5-4B is a hybrid linear-attention model with no fast kernels on T4. Prefill takes about 8 s, and every sampling job, selector or rollout died on time. **Speed is a hidden bottleneck for everything.**

### Reopened because of new evidence

These were closed in v18/v19. The evidence above now justifies reopening them:
- **LLM swap to Qwen3-4B-Instruct-2507.** New evidence: the 65% teacher-forced fit, plus Qwen3.5 has no T4 kernels.
- **ASR swap.** New evidence: on the [Vietnamese Open ASR Leaderboard](https://vietaudio-team-vietnamese-asr-leaderboard.hf.space/), normalized WER on synthetic speech is:
  - Qwen3-ASR-0.6B: 11.10
  - Qwen3-ASR-1.7B: 7.44
  - PhoWhisper-small: 5.82
  - PhoWhisper-medium: 4.35
  - Zipformer-30M-RNNT-6000h: 3.79

  ASR2 measures 12.92% CER on our 534 clips. PhoWhisper was "closed" without ever being measured on our clips. PhoWhisper-medium and whisper-large-v3-turbo are already downloaded under `outputs/model-research/`.

**Still closed:** single-clause prompt rules, E1 EOS threshold, D1 demo filters, soups, ASR3 continuation, thinking mode, S1 v2 speed work, contrast15/first-token studies, the alpha sweep on main200, and latency-only work.

### User decisions in force
- **Synthetic tasks above 2,000 are approved (10/11, 23:12 VN)**, up to **10,000** verified tasks. Use only the kit's app code and tool schemas. Never use public test utterances, audio, states or predictions.
- All Kaggle accounts **acc1–acc10** belong to the team and may be used.
- No packaging, image builds, baked weights or tar exports before **14/11 12:00 VN** (Mac disk).
- The user uploads and submits everything.

---

## 2. Working principles (the user's rules, in priority order)

1. **Research → direction → short experiment → develop only after every gate passes.** Long training happens only after a cheap pilot has shown the direction works. Never burn GPU just because accounts are free.
2. **Never sit waiting for Kaggle.** While jobs run, work the runnable queue (§6). Check jobs every 15 minutes. **A status report is not the end of a turn.** End a turn only when nothing in §6 is runnable, and record every running job first.
3. **GPU discipline:**
   - **No global or per-session GPU job-count cap** (user update, 11 November 2026). Keep one job per account under the shared claim lock `outputs/handoff/kaggle-claims.json`; verify the chosen account is idle in live inventory and has sufficient quota before every push. Per-job GPU-hour budgets and pilot gates remain unchanged.
   - Each launch gets a one-line pre-registration in BOARD: hypothesis, gate, GPU-h cap.
   - Only one Mac model at a time, under `outputs/handoff/mac-model.lockdir`.
4. **Decision-value rule (new; it fixes the v19 drift):**
   - Before any CPU audit or analysis, write one line: "this can change decision X". If you cannot, do not do it.
   - At most **3 such audits per day** that are not tied to a running GPU job or a gate verdict.
   - No new verifier, census or semantic review of frozen data unless a gate verdict depends on it.
5. **Completed runs get evaluated.**
   - Technical anomalies (skipped fp16 steps, a missing checkpoint shard, a warning) are recorded and evaluated, never used as a reason to discard a finished model.
   - **Do not add new gates or tighten gates yourself.** Gates come from this prompt or from the user.
6. **Speed is part of quality.** A recipe that cannot finish in time loses even if it is better.
7. Keep paperwork light:
   - One commit per real result.
   - One BOARD row per variant.
   - One RESULTS.jsonl line per run.
   - V20-NOW at most 12 lines.

---

## 3. The plan: four gates G0 → G3

Each gate has a fixed pass rule. You may only go to the next gate after a pass, except where a fallback is written.

### G0: can we fit our own data? (tonight; first job within 2 hours of reading this)

**G0-A, overfit test on Qwen3.5-4B** (≤ 1.5 GPU-h, one account):

Data:
- 100 train sources, SHA256-ranked with seed `v20-g0`.
- Exclude every A152, H150 and T100 ancestor.
- Render each source as **one whole trajectory**: the same native tool format and the same no-demo renderer as inference. Loss goes on **every assistant turn** (tool calls, `sys.ask_missing_info`, final text, end token), and nowhere on prompt or observation tokens.

Training:
- LoRA rank 64 on **all linear layers**, including the linear-attention projections. No last-16-layer restriction.
- lr 2e-4, cosine schedule, warmup 3%.
- Train for up to 15 epochs, or until mean train loss < 0.05.
- fp16 with dynamic loss scaling. Skipped steps are allowed: log the count and nothing else.
- Max sequence length 16,384. Pick the base precision that fits on T4, and record it.

Measure on the **same 100 sources**, with the exact inference stack you would ship (merged or unmerged, stated explicitly):
- (a) teacher-forced exact next action;
- (b) gold-text rollout score through the real ToolEnv, the native controller and the 30 s watchdog.

Also measure 50 H150 samples as a descriptive held-out number.

**Pass:** (a) ≥ 95% **and** (b) ≥ 85.

**G0-B, the same test on Qwen3-4B-Instruct-2507** (≤ 1.5 GPU-h, another account, in parallel):
- Use its own chat template and native JSON tool-call format.
- Reuse the existing Qwen3-4B parser and config if present (configs mention `Qwen3-4B-Instruct-2507`). If the adapter needs more than about 2 hours of CPU work, launch G0-A first and G0-B as soon as the adapter passes tests.
- Also record **seconds per A152 sample on T4** with the shipped inference stack, for both bases.

**G0-R, evaluate the existing R2 checkpoint** (≤ 1.5 GPU-h, a third account):
- Use the final checkpoint of the original R2 run (60 successful updates).
- Run A152 audio at α=1.0 and α=0.35, plus the 50-sample H150 gold-text slice.
- This answers, at no training cost, whether 11-app synthetic data plus all-layer training moves anything.
- If its A152 passes the promotion guard, take it to public under the normal rule.
- **Do not launch scale8.** If the original checkpoint is truly unrecoverable, write that in one line and move on. G1 supersedes R2.

**G0 decision table** (write the verdict in BOARD and V20-NOW):

| G0-A Qwen3.5 | G0-B Qwen3-2507 | Decision |
|---|---|---|
| pass | pass | Choose the base by H150-slice score, then by speed. If H150 is within 2 points, take the faster one. |
| pass | fail or not run | G1 on Qwen3.5. Underfitting was the cause. |
| fail | pass | G1 on **Qwen3-2507** (the swap is justified). Spend ≤ 2 h CPU on the bug list below in parallel, because a Qwen3.5 bug may also explain old results. |
| fail | fail | **Pipeline bug hunt (G0-BUG), time-boxed to 6 hours.** It is the most valuable work in the project, because one bug can explain most of the gap. |

**G0-BUG checklist.** Check each item on 3 decoded samples; one line each in BOARD.
1. Loss mask: decode every labelled token. Labels must be exactly the assistant targets, including the end token.
2. Truncation side: confirm that no target is cut by left or right truncation, and that the 6,144/8,072 caps are gone.
3. Chat template: check for an empty `<think></think>` block or a system-prompt difference between training and inference.
4. EOS / `<|im_end|>` / newline after the tool call: what the model must emit versus what the parser expects.
5. NF4 training versus FP16 merge, and MLX 4-bit quantization: score the unmerged adapter versus merged weights on the same 20 prompts.
6. LR, schedule and optimizer state actually applied: log the effective LR and grad-norm. Make sure the adapter weights actually change, with a non-zero norm on every layer.
7. Tool-list rendering: same order and same descriptions in training and inference.

After any fix, rerun G0-A once.

### G1: full fit (launch by 11/11 14:00 VN; ≤ 12 GPU-h; one long run plus at most one parallel arm)

**Base:** from G0.

**Data:**
- All train sources **except A152 and H150 ancestry**, whole-trajectory, all assistant turns. That is about 1,240 sources; keep the held-outs clean for the gate.
- All 1,994 U2 tasks, with gold program trajectories.
- B1 value20 and B6 history-ID20 augmentations.
- Hammer-style **function masking** on 30% of samples. Rename tool names and parameter names consistently with neutral IDs in both the tool list and the targets, and keep descriptions. This teaches the model to read schemas instead of memorising names, which is what the 11 unseen apps and the private test need.

**Recipe:**
- The G0 recipe for **3 epochs** (2 if throughput forces it), checkpointing every epoch.
- Use sequence packing or whole-trajectory rows to cut tokens. Drop MMR demos from training and inference unless G0 data shows that demos help.
- Throughput check before launch: projected wall time ≤ 11 h on the chosen account. If it is over, reduce epochs, not data coverage.

**Evaluate each epoch checkpoint:**
- H150 gold text (the main fit-generalisation gate);
- A152 audio with the current ASR;
- 120 U11-fam held-out unseen-family tasks, only if the faster stack now runs them inside 1,800 s; otherwise skip and do not build anything for it.

At merge time, also evaluate WiSE α ∈ {0.5, 0.75, 1.0} on A152. Merging is CPU and cheap.

**G1 pass:** H150 gold **≥ 60** (from 43.7) **and** A152 ≥ 34.393463 with zero execution errors. Then submit the best checkpoint/α to public under the promotion rule.

**Fallback:** if H150 is between 50 and 60, submit to public anyway (public is the main gate for unseen apps), and continue G2 with this recipe. If H150 < 50, stop G1, write the cause in one line and return to G0-BUG.

### G2: data for the unseen apps and for scale (start 11/11 in parallel with G1; done by 12/11 22:00 VN)

The goal is **5,000–10,000 verified tasks** (user-approved). Only verified tasks enter training. Raw yield does not matter; precision does.

**G2-a, extend the U2 program generator (CPU, preferred, gold is exact).**
- Add families, values, dates, compositions, history-grounded IDs, ASK cases (explicit and implicit missing slots), unsupported-capability no-call cases and conditionals.
- Cover all 11 public-only apps **and** the 45 train apps.
- Accept a task only if:
  - the reference execution runs cleanly;
  - the final state hash replays;
  - there is zero collision with U11-fam held-out families;
  - a hash-selected manual audit passes ≥ 18/20 per batch of 1,000.

**G2-b, natural wording.**
- Rewrite program requests with an offline teacher, with entity, number and date strings locked.
- Accept by exact-lock checks plus a manual audit ≥ 18/20 per batch.
- The v19 paraphrase failure (14/20) came from timeouts and loose locks. Fix it with a faster teacher (below), shorter prompts and stricter locks. Do not retry with the same setup.

**G2-c, teacher-solved trajectories verified by state hash.**
- Teacher: **Qwen3-30B-A3B-Instruct-2507 (AWQ/GPTQ) with vLLM on 2xT4**, which is far faster than dense 32B. Use Qwen3-32B-AWQ only if the MoE model does not load.
- For tasks that have a program reference, keep a teacher trajectory only if its final state hash equals the reference **and** it has no unrequested writes. This adds natural multi-step variety (reads before writes, asks).
- One GPU job, ≤ 4 GPU-h per batch, and at most 2 batches.

**G2-d, optional, only if G0 chose Qwen3-2507** (fast vLLM). Rejection-sampling self-distillation on train sources:
- Sample K=4 rollouts per source.
- Keep those that match the reference state hash and score full F1.
- Add them to G3 data. ≤ 3 GPU-h.

**Track A, ASR swap (Mac, parallel with Kaggle work, under the one-Mac-model lock).**
- Screen ASR2, PhoWhisper-small, PhoWhisper-medium, whisper-large-v3-turbo and **Zipformer-30M-RNNT-6000h** (sherpa-onnx; check licence and release date) on the same **534 matched clips**.
- Measure CER, normalized CER, and name/text and number slot retention (ASR2 baseline: 12.92% CER, name/text loss 9/26, numbers 3/17).
- **Pass:** CER ≤ 9.9% (≥ 3 pp better than ASR2) **and** name/text and number retention no worse than ASR2.
- Then run A152 audio with BEST's LLM and the new ASR on Kaggle (one job), then public under the promotion rule.
- Respect total parameters < 6B (LLM < 5B) and the 30 s A30 budget. A smaller ASR also frees time for the LLM.

### G3: final model (launch by 13/11 06:00 VN; ≤ 12 GPU-h; results by 13/11 20:00)

- Use the G1-winning recipe on **all 1,545 train samples, including A152/H150/T100**, plus all verified G2 data, plus the masking share.
- The same epochs, or the best epoch from G1.
- Use the best ASR from Track A.
- There is no clean held-out set left, so G3 is accepted only if:
  - (1) G1 already passed on held-outs with the same recipe;
  - (2) public ≥ BEST + 0.6 (or the replication rule);
  - (3) zero execution errors and the S2 disaster limits pass.
- Otherwise the G1 model, or BEST, ships.

**Freeze at 14/11 12:00 VN.** Then package Solution #2 (Docker, training code, inference code, model) from the best promoted system, and verify the 30 s budget on CUDA. The user submits before 16/11 23:59 VN. The package must reproduce the private-test run on 20–23/11, so keep training and inference scripts runnable from the repo.

---

## 4. Calendar (VN time; a missed date gets one Vietnamese line to the user)

| Time | Must be true |
|---|---|
| 11/11 02:00 | G0-A and G0-R launched; G0-B launched or its adapter in progress; Track A screen running on Mac |
| 11/11 10:00 | G0 verdict and base decision in BOARD; Track A screen verdict |
| 11/11 14:00 | G1 launched; G2-a generator extension running on CPU |
| 11/11 22:00 | G2-c teacher batch 1 done; ≥ 3,000 verified tasks |
| 12/11 12:00 | G1 epoch checkpoints evaluated; best one submitted to public if it passed |
| 12/11 22:00 | G2 ≥ 5,000 verified tasks; G3 data manifest frozen |
| 13/11 06:00 | G3 launched |
| 13/11 20:00 | G3 evaluated and submitted to public |
| 14/11 12:00 | Freeze; packaging starts |

---

## 5. Public submissions

- At most 5 per day.
- Pre-register each one in BOARD: variant, why, expected direction.
- Stop submitting variants that differ only by small knobs (alpha, thresholds) unless they come from a new recipe.
- The user uploads the file. Give them the exact path in one Vietnamese line.

## 6. Runnable queue while GPUs work (in order; take the first runnable item)

1. Anything a running gate is waiting for: an adapter, a parser, eval assembly, a merge.
2. G0-BUG checklist items (cheap, high value, even if G0 passes: they explain old results).
3. G2-a generator extension and audits.
4. The Track A ASR screen on Mac.
5. G1/G3 manifest and throughput projection.
6. Primary-source research that can change a G-gate decision: multi-turn SFT recipes for function calling (APIGen/xLAM, ToolACE, Hammer masking, Tool-N1 RL), whole-trajectory packing, LoRA LR and rank for 4B models, Vietnamese ASR options. One line per source in SOURCES.jsonl.
7. Nothing else. If nothing above is runnable, sleep ≤ 8 minutes and recheck jobs.

## 7. Reporting to the user (Vietnamese, ≤ 8 lines, numbers first)

Send a message only for:
- a G-gate verdict;
- a public-ready file;
- a BEST change;
- a missed calendar line;
- a blocker that needs the user.

After the message, **keep working**.

## 8. Safety rules (unchanged from v19)

- Keep every Kaggle notebook, dataset and model private. Remind the user to share them with "Zalo AI Challenge 2026" when needed. Never upload evaluation labels or final states.
- Inference is offline: one ToolEnv per sample, actual calls recorded (including schema rejections), 30 s watchdog, context ≤ 16,384, LLM < 5B, total < 6B. Verify the release date and licence of every new model.
- Keep ≥ 60 GiB free on the Mac. Preserve protected and BEST artifacts under `research/lifemate/disk-policy.md`. Keep no local intermediate checkpoints.
- Never cancel or overwrite jobs you did not start. Leave legacy T053 alone.
- No helpers or subagents, browser control, merge to main, force-push, spending, Drive upload or portal submission.
- Before every code commit, run the full unittest suite with LIFEMATE_DATA_ROOT, plus Ruff. Never commit data, audio, weights, predictions, secrets, account identities or absolute paths.

---

## 9. No-stop rules (formerly v20.2)

**You are not done until the §4 calendar is finished: the 14/11 12:00 freeze, then the Solution #2 package.** Until then, every turn ends with work, not with a report.

1. **A report is not the end of a turn.** After any message to the user (gate verdict, public file, BEST change, blocker), immediately take the next item from §6 in the same turn.
2. **Never end a turn while anything is runnable.** Before ending a turn, write in V20-NOW:
   - "Nothing runnable because: …", naming each §6 item and why it is blocked;
   - the time of the next job check.

   If you cannot fill in a concrete reason for every item, you are not allowed to end the turn.
3. **Waiting for Kaggle is not a reason to stop.** While jobs run, do §6 work: G0-BUG checklist, the G2-a generator, the Track A ASR screen, manifests, eval assembly, and decision-changing research (§10). If truly nothing is runnable, `sleep` for at most 8 minutes, check the jobs, and continue. Never end a turn just to wait.
4. **Do not ask the user for permission for things v20 already authorises.** That covers:
   - launches on idle accounts within their quota, per-job GPU-hour budgets and the pre-registered gates;
   - synthetic tasks up to 10,000;
   - G0/G1/G2/G3 runs that passed their gate;
   - ASR screening;
   - public file preparation.

   Decide, record it in BOARD, and act. Ask the user only for what is outside v20: spending, portal submission, sharing, rule questions, or anything not covered by a gate.
5. **Fix it yourself first.** On an error (failed push, OOM, missing input, syntax error, stale hash, timeout):
   - diagnose it, fix it, and retry once with the fix, within the same GPU cap;
   - record one line in V20-FINDINGS;
   - escalate to the user only if the second attempt fails **and** the fix needs a decision v20 does not give you.

   An error is never a reason to stop the whole session. Switch to another runnable item.
6. **The schedule is a safety net, not a pace.** The 15-minute schedule only restarts you if a turn ended. It does not mean "work 1 minute, then wait 14".
7. **A finished job gets collected and evaluated within 30 minutes of finishing.** Never leave a completed run unread.
8. **Self-check every 2 hours** (V20-NOW line): "On track with §4? Runnable items left? What did I finish since the last check?" If nothing was finished in 2 hours, pick the highest-value runnable item and do only that until it produces a file.

### Allowed stops (the only ones)

- The user explicitly says stop or pause in the chat.
- A safety rule from v20 §8 blocks every remaining item, written in V20-NOW.
- Everything in §4 is done, including the Solution #2 package checklist after 14/11 12:00.

In any other case, continue.

---

## 10. Research lead (formerly v20.3)

The user knows you reason very well and wants you to **own the question "how do we get from 33 to 90?"**, not just execute a list. v19 failed through about 60 micro-audits of frozen data; research here means questions whose answer can change what we train, generate or ship this week.


### 10.1 R-1. Find out what a 90-point system must look like (first; due 11/11 09:00 VN)

Write a 1-page **Direction memo** at the top of `outputs/handoff/v20/RESEARCH-V20.md` answering:

1. **What must be true for 90?** Compute it from our own numbers:
   - the gold-text agent score needed;
   - the ASR CER needed;
   - the state-match rate needed;
   - the per-call F1 needed;
   - how score falls with the number of calls (it falls from 0.53 for 1 gold call to 0.09 for 5).

   Which of these is furthest from target?
2. **What do strong teams most likely do differently?** Reason from the task, the kit, the data and the literature.
   - Examples to consider: full-parameter or high-rank fine-tuning; many epochs; much larger synthetic data built from the kit's app code; a different base (Qwen3-4B-Instruct-2507, other < 5B tool-calling models with strong BFCL multi-turn scores); a better Vietnamese ASR; structured decoding; verification loops inside the sandbox env.
   - Rank the candidates by evidence.
3. **Is anything in our pipeline structurally capping us?** For example: per-decision rows instead of whole trajectories, demo selection mismatch, prompt length, quantization, the controller's stop rules, the tool-list format, the history rendering, the timezone/date handling, the argument normalisation. Give the evidence for each.
4. **Your recommended plan.** Keep G0→G3, or change them, and say exactly what you would change.

You **may revise** G1/G2/G3 recipes (data mix, epochs, rank, LR, base, masking share, teacher choice, packing) **without asking the user**, if:
- the memo gives the evidence;
- the change keeps the gate numbers, one job per account, the GPU-hour caps (a pilot ≤ 4 GPU-h before any long run, long runs ≤ 12 GPU-h) and the calendar. There is no global or per-session GPU job-count cap.

Record each revision as a BOARD row with "revised by R-1: reason".

### 10.2 R-2. Standing research questions (work them whenever a GPU job is running)

For each question, read **primary sources**: the paper itself, plus the official code or model card when it exists. Write one SOURCES.jsonl line per source: `id`, `title`, `url`, `year`, `what it measured`, `the number`, `how it transfers to us`, `counter-evidence`.

Start here; add your own questions freely.

1. **SFT recipes for multi-turn tool calling with 1.5–8B models.**
   - Sources: APIGen and APIGen-MT / xLAM-2, ToolACE and ToolACE-2, Hammer (function masking), BUTTON, Magnet, Granite function-calling, Qwen3 tool-use docs.
   - Find: epochs, LR, LoRA versus full fine-tuning, rank, data size versus multi-turn accuracy, loss on all turns versus the last turn.
2. **Fine-tuning hybrid linear-attention models** (Qwen3.5 / Gated DeltaNet):
   - which modules to target;
   - whether LoRA on the linear-attention projections is needed;
   - known training/inference numerical gaps without FLA kernels on T4.

   This decides the G0 recipe.
3. **RL or rejection sampling with verifiable rewards** (Tool-N1, ToolRL, GRPO for tool use, STaR / ReST / RFT): is any variant feasible within ≤ 4 GPU-h on 2×T4 with our state-hash reward, after G1? What gain is reported at 4B scale?
4. **Inference-time gains inside the 30 s budget:**
   - sampling N trajectories in **cloned sandbox ToolEnvs** and committing the majority final state (self-consistency on state hash);
   - schema-constrained decoding;
   - a validation/repair step before committing a call.

   Check the rules: only committed calls are recorded, and every actual call counts. Estimate A30 latency.
5. **Unseen apps and the private test:** schema-reading generalisation (Hammer masking, description-only prompts), and how the papers measure zero-shot tool generalisation. Design our cheapest honest proxy that does not use public data.
6. **Vietnamese ASR** (PhoWhisper, Zipformer RNNT, Qwen3-ASR-1.7B, Whisper turbo): CER on synthetic or TTS speech, entity and number handling, contextual biasing with names from visible state, licences, and parameter budget against the LLM.
7. **Teacher choice for G2:** Qwen3-30B-A3B-Instruct-2507 versus Qwen3-32B versus other open teachers that fit 2×T4. Cover throughput, tool-calling quality and licence terms for synthetic data.
8. **Anything else** you judge to have ≥ +5 points of ceiling. You are expected to find directions the reviewer missed.

### 10.3 R-3. From research to experiment (the gate ladder, unchanged in spirit)

Research → direction → short experiment → develop only after every gate passes.

A new idea from your research enters BOARD as a **pre-registered pilot** with:
- hypothesis;
- the evidence (SOURCES ids);
- ceiling estimate;
- the cheapest test (CPU or ≤ 1 GPU-h preferred, ≤ 4 GPU-h maximum);
- a fixed pass rule.

Rules for pilots:
- You may launch it without asking the user on an idle account with sufficient quota, within its GPU-hour budget, if it does not delay G0/G1/G3. There is no global or per-session GPU job-count cap.
- Long training (> 4 GPU-h) only follows a passed pilot.
- Priority is by ceiling: ≥ +10 first, then ≥ +3. Small knob tweaks only when nothing bigger is runnable.
- Never use public predictions, utterances, audio or states for training, demos or tuning, and never tune per ID.

### How to research well (quality bar)

- **Depth over volume:** at least 2 primary sources per question, including counter-evidence. Quote the exact table number you rely on. Distinguish "the paper measured X" from "we infer Y".
- **Every finding ends with a decision line:** "→ changes / does not change: G1 recipe / G2 data / ASR / inference / nothing". A finding with no decision line is not finished.
- **Read our own code as a primary source too.** Bugs in our trainer, renderer, controller or scorer are the highest-ceiling findings. G0-BUG is research.
- Write results into RESEARCH-V20.md (sections R-1, R-2.1 … R-2.8, plus new ones). Write one V20-FINDINGS line per confirmed or refuted claim.
- Web research is allowed and expected. Never upload repo code, data or anything from the competition to external services.

### Time split

- Keep GPUs busy with the gated plan first. Research fills every minute a job is running.
- Research is exempt from the v20 "3 audits per day" cap **only** when it can change a G-gate, recipe, data or shipping decision. Re-auditing frozen v19 data is still capped.
- Report to the user only for the Direction memo (≤ 8 Vietnamese lines: "what 90 needs, what I changed, why") and for any finding that changes the plan. **After reporting, continue working** (§9).
