SUPERSEDED by codex-v21.md (12/11)
# LifeMate v20.10: complete prompt for a NEW Codex session (merges v20.4 → v20.9)

You are the **single** LifeMate Codex session for Zalo AI Challenge 2026. This file was written on 12/11/2026 at about 02:10 VN. The user stopped the previous session; you start with **no chat history**. This file contains everything: orientation, the plan, the rules and the current state. It replaces every earlier LifeMate prompt. Older prompt files (codex-v20*.md and earlier) are history only.

**Precedence:**
- **Part A** is the base plan and rules (v20.4).
- **Part B** holds later user decisions and course corrections (v20.5–v20.9).
- **Where they conflict, Part B wins**, and within Part B the later version wins.
- The **Part B v20.9 section is the current operating plan**: arms S1–S4, the collapse guard, the first Qwen3-2507 public submission, the G3 warm start and the calendar.

Work in the repo root `~/Documents/ChatGPT/zaic` on branch `codex/lifemate-autopilot`. Edit training code in `.worktrees/train` (branch `codex/lifemate-train`), commit it there, then merge it into autopilot. Write repo prose in English. **Write every message to the user in Vietnamese**, short, with numbers first.

---

## R. RESUME RULE: do not redo anything already done (read this first)

The previous v20 sessions (10/11 23:40 → 12/11 01:48 VN) did a great deal of work. **Anything that has an output file, a RESULTS.jsonl line, a V20-FINDINGS line, a BOARD state, a claim in `outputs/handoff/kaggle-claims.json`, or a commit is DONE. Do not redo it, rebuild it or relaunch it.** Resume from where it stopped.

### Resume procedure (first 15 minutes)

1. Run `git status`, `git log -15 --oneline`, `git worktree list`.
   - The working tree has uncommitted edits to old v16–v18 history files (banners). Review them and commit them as "history banners" if they are only banners.
   - If any v20 work is uncommitted, finish it and commit it.
2. Read, in order:
   - this file;
   - `research/lifemate/V20-NOW.md`;
   - `outputs/handoff/v20/BOARD.md` (especially the rows for F1, F2, G1, I08–I14 and the DECIDED lines);
   - `outputs/handoff/kaggle-claims.json`;
   - the last 30 lines of `outputs/handoff/v20/RESULTS.jsonl` and `research/lifemate/V20-FINDINGS.jsonl`;
   - `outputs/handoff/v20/INITIATIVES.md`;
   - the top of `outputs/handoff/v20/RESEARCH-V20.md` (the Direction memo).
3. **Check the Kaggle status of every claimed v20 job**, especially **I13** on acc16 (`zaic26-v20-i13-lr-b-01`; it was running at 01:43 VN with a 4 h cap). Collect and score it if it finished; the scorer fix is already merged. Never relaunch a running, queued or done job.
4. Save this file verbatim as `research/lifemate/codex-v20.md`, overwriting the older version. Commit.
5. Rewrite V20-NOW with the true state. Add the line "v20.10 merged prompt active; resumed <time>". Commit.
6. Keep exactly **one** schedule, every 15 minutes: "read research/lifemate/V20-NOW.md and research/lifemate/codex-v20.md §0.3, then continue". Pause duplicates.
7. Then go straight to the Part B v20.9 plan: launch S1 and S3 first.

### State snapshot (12/11 01:48 VN; verify against the files, which win if they differ)

**Base and status**
- **The base is now Qwen3-4B-Instruct-2507** (standard native JSON, all-turn supervision). Qwen3.5-4B is closed for new training.
- **BEST is unchanged:** W1-a035 (Qwen3.5) public 32.65, A152 35.09.
- **17 Kaggle accounts** (acc1–acc17); acc11–acc17 were added on 11/11 and are CUDA-verified, except acc13, which has a CUDA error and is unverified. One job per account, no global cap (v20.7).

**G0 / F results**
- G0-A (Qwen3.5) fails.
- G0-B03 (Qwen3-2507): TF 72%.
- **F1-I10, epoch 6, fitted on 100 sources: TF 95.0%, train100 88.67, H50 45.56. The fit gate PASSES.**
- F2 (LR 4e-4): worse than F1's 2e-4.

**Initiatives**
- I08 untied merge and **I10 merge+cache** (−16% median latency): adopted in inference.
- I09: sample-local cache; part of I10.
- I11: fused blocks. FAIL.
- I12: verified sampled trajectories. Added 0 novel rows.
- I14: reuse-only preferences. FAIL.
- I01: current-turn loss. FAIL.
- I03: compaction. Neutral to worse.
- I04: two-GPU DDP. NCCL stall; use one GPU per process.
- I05: specialist model. FAIL.
- **I06/I07 paired data: accepted for G3.**

**G1**
- **G1-B02, epoch 1** (3,267 trajectories, LR 2e-4, batch 1, about 3,260 updates): **collapsed**. H150 0.67, 117/150 timeouts, loss rise around source 1,400. It is stopped and not eligible.
- **A152 audio failed with an OOM at merge** because ASR2 is allocated before the LoRA merge. The fix is designed: merge the LLM before allocating ASR2. It still needs CPU validation and a ≤ 0.25 h CUDA startup probe.
- **I13** (LR 5e-5, matched 1,600-source prefix) was running on acc16. A conditional full fit at 5e-5 is prepared but must wait for I13 to PASS.

**Data**
- **G2/G3 data:** candidate04 has 6,980 rows and 2,094 masks (not frozen). The G1 manifest has 3,267 trajectories with 30% masking. One G3 epoch is about 10 h.
- The conditional G3 train/save runtime is ready.

**ASR**
- ASR2 is kept. PhoWhisper-medium and whisper-turbo failed the screen.

**Calendar**
- The 23:00 G1 verdict was missed.
- The current calendar is the **v20.9 calendar in Part B**.

---

# PART A: base plan and rules (v20.4; Part B overrides where they conflict)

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

### 0.4 Resume after a crash or a new chat (the §R procedure above takes precedence)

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
   - At most **4 GPU jobs at once**, one job per account, under the shared claim lock `outputs/handoff/kaggle-claims.json`.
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

**Track A, ASR swap (Mac, parallel with everything, does not count towards the 4 GPU jobs).**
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
   - launches within the 4-job cap and the pre-registered gates;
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
- the change keeps the gate numbers, the GPU caps (≤ 4 jobs, a pilot ≤ 4 GPU-h before any long run, long runs ≤ 12 GPU-h) and the calendar.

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
- You may launch it without asking the user if it fits inside the 4-job cap and does not delay G0/G1/G3.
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

---

# PART B: later user decisions and corrections (these override Part A)

**Historical launch instructions are already DONE. Do not relaunch them.** That covers:
- v20.5 §1 (B03);
- v20.8 §3 (F1, F2, G1-B, G1-B2);
- the v20.8 calendar.

Keep the *rules* in these sections. The *actions to run now* are only those in the v20.9 section, from the state in §R.

## v20.5: full autonomy
### 1. B03 is approved by the user (11/11 08:30 VN)

- Run the extra B03 attempt now: **one run, ≤ 1.35 GPU-h**, with the fix you already diagnosed.
- This is the user's explicit approval for the exception you asked about. Record it in BOARD as "USER-APPROVED v20.5".
- G1 then proceeds as soon as its own gate inputs are ready. Do not wait for anything else.

### 2. From now on: you decide; the user does not need to approve operational choices

The user gives you **full decision authority inside v20**. Replace §9 rule 5 (one retry only) and §9 rule 4 with this:

**You decide alone, record it in BOARD with a one-line reason, and act. Never stop to ask.** This covers:
- retries and re-runs after a diagnosed cause: up to **3 attempts per job**, each fixing a different diagnosed cause;
- exceptions to your own sub-gates, process rules or checks that you created yourself (not the v20 gate numbers);
- changes to recipes, data mix, batches, accounts, ordering, the teacher, ASR screens and research pilots that you justify with evidence;
- launching pilots and runs, preparing public files, merging, collecting.

The only limits are these:

| Limit | Value |
|---|---|
| Promotion gate (unchanged) | public ≥ 33.25 (BEST + 0.6, replication rule for +0.6..+1.2), A152 ≥ 34.393463, zero execution errors, S2 disaster limits |
| G-gates (unchanged) | G0 pass rule, G1 H150 gold ≥ 60, G3 acceptance rule |
| GPU | ≤ 4 jobs at once, one per account; pilots ≤ 4 GPU-h; a long run ≤ 12 GPU-h only after a passed pilot; total retries for one job ≤ its original GPU cap |
| Calendar | §4 dates; freeze 14/11 12:00 VN |
| Safety (§8) | private Kaggle resources, no test data or labels in training, LLM < 5B and total < 6B, 30 s watchdog, disk ≥ 60 GiB, no spending, no portal submission, no force-push or merge to main, no deleting user data |

**Ask the user only if** an action breaks one of those limits, or is a competition-rule or legality question. In every other case:
1. decide;
2. write one BOARD line, "DECIDED v20.5: what + why + evidence";
3. continue.

If you are unsure between two reasonable options, pick the one that produces a measured result sooner and costs less GPU. A wrong cheap decision you can measure beats a correct question that waits for hours.

### 3. Reminder

- Report to the user only gate verdicts, public-ready files, BEST changes, missed calendar lines, or a true limit breach (Vietnamese, ≤ 8 lines).
- After reporting, **keep working** (§9).
- The Direction memo (§10 R-1) is still owed if it is not done yet.


## v20.6: your initiatives are pre-approved
### Context: why the user is saying this

- The user chose you deliberately as the strongest available reasoner. They expect you to **think for yourself**: find what the reviewer missed, invent new directions and run them, not only execute G0→G3.
- Where we are:
  - BEST is still **public 32.65**. The target is **90**. The top teams are above 90 in the same < 6B group.
  - The final ranking uses the **private test**: solution due 16/11 23:59 VN, private test released 20/11, results due 23/11. Gains must generalise.
  - The time left is short (freeze 14/11 12:00 VN). The gap is about 57 points. The plan we have is unlikely to close all of it alone.
- **So original ideas are the most valuable thing you can produce now.**

### The rule: the user approves every initiative you propose, in advance

**Any new idea, direction, technique or experiment that you come up with through your own research or analysis is already approved by the user. Do not ask; do not wait.** This includes, for example:
- a new training recipe, objective or curriculum;
- RL or rejection sampling;
- a new data-generation method;
- a different base model or ASR model;
- inference-time search or verification;
- structured or constrained decoding;
- a new controller design;
- a pipeline rewrite;
- a bug-fix hypothesis;
- anything the literature or our code suggests.

You may also **reorder or replace parts of G0–G3** if your evidence says your idea has a higher expected gain. Write the reasoning in BOARD first.

To use this approval:
1. Write a short **initiative card** in `outputs/handoff/v20/INITIATIVES.md` (5–8 lines): idea; evidence (SOURCES ids, our numbers, code findings); ceiling estimate; cheapest test; pass rule; GPU-h; "USER PRE-APPROVED v20.6".
2. Launch the cheapest test immediately when a GPU slot is free (or on CPU or the Mac).
3. If it passes, develop it fully. That includes long training, using the normal pilot → long-run ladder.
4. Tell the user in ≤ 3 Vietnamese lines **after** starting, only for ideas with a ceiling ≥ +5 points or ones that change the plan. Then keep working.

Generate ideas actively. Aim for at least **3 new initiative cards per day**, ranked by ceiling. At least one should be bold (ceiling ≥ +10) even if it is uncertain.

### What does not change (the user's standing principles)

- **Research → direction → short test → develop only after the gate passes.** Long training (> 4 GPU-h) only after a passed pilot. Never burn GPU just because accounts are free.
- Promotion of anything to BEST still needs public ≥ 33.25 (the replication rule for +0.6..+1.2), A152 ≥ 34.393463, zero execution errors and the S2 limits.
- ≤ 4 GPU jobs at once, one per account. The §4 calendar and the 14/11 12:00 freeze.
- Safety (§8): never train, tune or build demos on public or private test inputs, predictions or states, and never tune per ID; LLM < 5B and total < 6B; 30 s watchdog; private Kaggle resources; no spending, portal submission, force-push or merge to main; disk ≥ 60 GiB.
- Ask the user only if an idea needs to break one of these limits or raises a competition-rule question.


## v20.7 (user, 11/11): no global GPU job-count cap
- No global or per-session GPU job-count cap remains. **One job per account.** Check live inventory, claims, quota and private input access under the claim lock before every push.
- Pilots ≤ 4 GPU-h. Long runs ≤ 12 GPU-h, only after a passed pilot or with the v20.9 in-run collapse guard.
- Availability alone does not justify a run.

## v20.8: unblock rules
### 1. Why you stopped (the reviewer's diagnosis, 11/11 13:45 VN)

You did not stop because of a bug. You stopped because every path hit a **budget wall**:
- G0-A, G0-B and G0-R are marked "reruns exhausted / no fourth run".
- I04 is blocked with "no blind retry, do not reset budget".
- I05 is closed.
- G1 is blocked by G0's 95% gate.

With nothing left that you considered launchable, you ended the turn. That is the wrong outcome. **Part of the cause is a reviewer error in v20:** the G0 overfit test asked for up to 15 epochs inside 1.5 GPU-h. On T4 at about 400 tokens/s, that is impossible. B03 reached only 2.16 epochs, A03 even fewer. **So G0 never actually tested whether the model can fit. It tested whether 2 epochs fit, and they do not.**

What the G0 runs did show (keep this):
- **Qwen3-4B-Instruct-2507 (B) learns much faster than Qwen3.5-4B (A)** under the same budget: teacher-forced 72.1% versus 38.1%. B also runs faster (I03 measured +12% with compaction).
- B03's fit was still rising when the budget ended, which is not convergence.
- Supervising only the current turn (I01) is clearly worse. Compaction (I03) is neutral to slightly worse.
- DDP across two T4s (I04) stalls in NCCL. **Use one GPU per process.** Use a second account for a second arm instead of a second GPU for the same arm.

### 2. New rules (these replace the conflicting parts of v20.4–v20.7)

1. **The base is Qwen3-4B-Instruct-2507** (G0 table: A fails, B is clearly better and faster). Close Qwen3.5 for new training. BEST a035 stays as the fallback.
2. **A budget is per attempt, not per lifetime.** A new attempt that fixes a newly diagnosed cause, or that tests a different hypothesis, gets its own fresh budget. "Budget exhausted" or "reruns exhausted" is **never** a reason to end a turn. It only means "do not repeat the same thing unchanged".
3. **Dead-end rule.** If every planned path is blocked, you have 30 minutes to write a new initiative card (v20.6) and launch it. Ending a turn with "waiting" while accounts and quota are free is not allowed.
4. **GPU-hours are available.** 13 accounts, including 90 new hours on acc11–13; the user removed the concurrency cap (v20.7). Keep one job per account and one GPU per process. "Do not waste GPU" still holds: every job must be able to change a decision.

### 3. What to launch now (all on Qwen3-4B-Instruct-2507, B03 recipe, all-turn supervision, standard native JSON)

#### F1. Real fit curve on the G0 100 sources (one account, ≤ 6 GPU-h, single GPU)
- Same data and all-turn loss as B03. Run up to 10 epochs or until train loss < 0.05.
- Evaluate teacher-forced exact on all 501 targets **after every epoch** (cheap). Run train100 rollout and H50 at epochs 4, 7 and the final one.
- **Pass:** TF ≥ 95% and train100 rollout ≥ 85 at any epoch. This is the original G0 gate, now actually testable.
- Diagnostic: if TF plateaus below 90% while loss keeps falling, there is a train/inference mismatch. Run the G0-BUG items on the same checkpoint and compare unmerged versus merged scoring on 20 prompts.

#### F2. LR sweep arm (a second account in parallel, ≤ 4 GPU-h)
- Identical to F1 with LR ×2 (or ×0.5 if F1 already uses ≥ 3e-4) for 5 epochs.
- Pick the faster-fitting LR for G1 and G3.

#### G1-B. Start the full fit now (third account, ≤ 12 GPU-h, single GPU, checkpoint every epoch)
- Prepared G1 manifest on base B: 3,267 trajectories, 30% masking. Use the I03 compaction only if F1/F2 show no quality loss. Otherwise use standard JSON.
- Target 3 epochs, or whatever fits in the remaining time.
- **Why now, before F1 passes:** the calendar is missed (G1 was due 11/11 14:00), and B03's curve is still rising. The "pilot before long run" principle is kept by an **early-stop gate**: evaluate epoch 1 on H150 gold and A152. **Stop the run if epoch 1 H150 gold < 45** (main200 is 43.7), or if A152 has execution errors. Otherwise continue.
- G1's pass gate is unchanged: H150 gold ≥ 60 and A152 ≥ 34.393463. Then public under the promotion rule.
- If F1 later reveals a bug, stop G1-B, fix the bug and relaunch with a fresh budget.

#### G1-B2 (optional, fourth account)
The same as G1-B with the faster LR from F2, launched as soon as F2's 3-epoch result exists. Keep whichever is better on H150.

### 4. Revised calendar (VN time)

| Time | Must be true |
|---|---|
| 11/11 15:00 | F1, F2 and G1-B launched |
| 11/11 23:00 | F1 verdict; G1-B epoch 1 evaluated (continue or stop) |
| 12/11 18:00 | G1-B finished and evaluated; best checkpoint/α on public if it passes |
| 12/11 22:00 | G3 manifest frozen (6,980-row candidate 04 + accepted I06/I07 rows) |
| 13/11 00:00 | G3 launched on the winning recipe (≤ 12 GPU-h); a parallel twin with the other LR if useful |
| 13/11 20:00 | G3 evaluated and submitted to public |
| 14/11 12:00 | Freeze, then package Solution #2 |

### 5. Unchanged

- The promotion rule: public ≥ 33.25, A152 ≥ 34.393463, zero execution errors, S2 limits, replication rule.
- Clean held-outs, the safety rules of §8, the freeze date.
- No public or private test data in training.
- v20.6 pre-approval of your own initiatives.
- v20.2 no-stop rules.
- Report to the user in ≤ 8 Vietnamese lines only for gate verdicts, public files, BEST changes and missed dates, then keep working.


## v20.9: CURRENT OPERATING PLAN
### 1. What the reviewer verified (12/11 01:50 VN)

**Good work since v20.8:** 51 commits, no idle stop, every job collected.

**Measured facts:**
- **F1-I10 (Qwen3-2507 fitted on only 100 sources, epoch 6): TF 95.0%, train100 88.67, H50 45.56, 0 errors. The fit gate PASSES.** The model can learn our data, and with 100 sources it already generalises about as well as the old main200 (H150 43.7).
- I10 merge+cache is −16% median latency. I09 has 0 timeouts on train20.
- **F2 (LR 4e-4) is worse than F1 (2e-4).** Higher LR hurts.
- **G1-B02 epoch 1 (3,267 trajectories, LR 2e-4, effectively batch 1, about 3,260 updates, 7 skipped steps) collapsed:** H150 0.67 with 117/150 timeouts. You recorded a loss rise around source 1,400. Timeouts at that scale mean degenerate generation (loops or no stop), which is a **training-stability failure, not a data or recipe-content verdict.**
- A152 audio could not start: an OOM at merge, because ASR2 is allocated before the LoRA merge. Your fix (attach/merge the LLM before ASR) is the right one.
- I13 (LR 5e-5, matched prefix of 1,600 sources) is running on acc16 (ETA about 03:45).
- BEST is unchanged: a035 public 32.65. The G1 verdict for 23:00 was missed.

**Reviewer's diagnosis:** batch size 1 with LR 2e-4 over thousands of updates in fp16 is the most likely cause of the collapse. 100 sources × 6 epochs was stable; 3,260 single-row updates were not. Standard SFT practice uses an effective batch of 16–64 with gradient clipping and a warmup.

### 2. Do now, in parallel (one account each, one GPU each; fresh budgets)

All arms use Qwen3-4B-Instruct-2507, standard JSON, all-turn loss, the I10 inference stack, and the same 3,267-source G1 manifest unless stated otherwise.

**Mandatory inside every long run: the in-run collapse guard.**
- Save a checkpoint every ~800 sources.
- Run a 20-sample H50 probe on it (gold text, I10, 30 s watchdog).
- **Stop the run** if probe timeouts > 4/20, or probe score < 30, or the loss of the last 200 sources rises > 25% over its running minimum.
- Log the probe and the loss in the job output.

This replaces "train 6 h, then find out". A collapsed arm costs ≤ 1.5 h, not 6 h.

| Arm | Recipe | Question it answers | Cap |
|---|---|---|---:|
| **S1** | LR 1e-4, **gradient accumulation 16** (effective batch 16), grad-clip 1.0, warmup 5%, cosine, 2 epochs | Does a standard batch fix the collapse? (the reviewer's main bet) | 12 h |
| **S2** | I13 recipe at full scale: LR 5e-5, bs 1, grad-clip 1.0, 2 epochs. Launch **only if I13 passes its gate**; if I13 fails, launch S2 as LR 5e-5 + accumulation 16 instead | Is a lower LR alone enough? | 12 h |
| **S3** | Same as S1, but **gold only** (1,243 gold + B1/B6 rows, no U2, no masking) | Did the synthetic U2 or the masking cause the collapse? It is also a strong fallback candidate. | 8 h |
| **S4** | Same as S1 with masking reduced to 10% | A masking-share check. Only if a fourth free account has ≥ 12 h of quota. | 12 h |

**Gate per arm (unchanged numbers):**
- **Early continue:** after the first full epoch, H150 gold ≥ 45 and zero A152 execution errors.
- **G1 pass:** H150 gold ≥ 60 and A152 ≥ 34.393463 → public under the promotion rule.

**If an arm stops at the guard,** record why in one line and give its account to the next arm in the list. Do not rerun the same recipe unchanged.

### 3. First public datapoint for Qwen3-2507 (parallel, cheap)

- Finish the audio startup fix (merge the LLM before allocating ASR2): CPU validation, then the ≤ 0.25 h CUDA startup probe.
- Then run **F1-I10 epoch 6** (the 100-source fit) on A152 audio. If A152 ≥ 34.393463 with 0 errors, submit it to public.
- Even if it does not beat BEST, its public number is the **first measurement of how Qwen3-2507 behaves on the 11 unseen apps**. Record it as a diagnostic. It does not promote unless it passes the rule.

### 4. G3 under the real clock

- One epoch of the 6,980-row G3 candidate is about 10 h. There is no room for a from-scratch 2-epoch G3.
- **G3 = warm start from the best passing G1 arm's checkpoint, for 1 epoch over the full G3 set:** all 1,545 train including A152/H150/T100, all accepted G2 incl. I06/I07, and the same recipe and LR as the winning arm (LR halved for the continuation). Use the same in-run collapse guard.
- **G3 acceptance (unchanged):** the source arm passed G1 on clean held-outs, public ≥ 33.25 (replication rule) and zero errors / S2 limits.
- If no G1 arm passes by 13/11 06:00, **skip G3**. Ship the best measured model that passes the promotion rule, or a035.

### 5. Calendar (VN)

| Time | Must be true |
|---|---|
| 12/11 04:30 | S1 and S3 launched; I13 collected; S2 launched by its rule; audio startup probe done |
| 12/11 10:00 | F1-I10 A152 measured (and on public if eligible); first S1/S3 probes logged |
| 12/11 20:00 | First epoch of S1/S2/S3 evaluated (continue or stop); the best checkpoint on public if G1 passes |
| 13/11 02:00 | G3 warm start launched from the winning arm (≤ 12 h incl. eval) |
| 13/11 18:00 | G3 evaluated, public submitted |
| 14/11 12:00 | Freeze; package Solution #2 from the best promoted system (fallback a035 / Solution #1) |

### 6. Unchanged

- The promotion rule, clean held-outs, §8 safety, and no public/private test data in training.
- v20.2 no-stop rules, v20.5 autonomy, v20.6 pre-approved initiatives, v20.8 per-attempt budgets and the dead-end rule.
- Report to the user only gate verdicts, public files, BEST changes and missed dates (≤ 8 Vietnamese lines), then keep working.
