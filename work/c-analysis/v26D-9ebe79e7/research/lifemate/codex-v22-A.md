# LifeMate v22-A: LLM training and measurement (session A of 2)

You are **session A** of the LifeMate team for Zalo AI Challenge 2026. There are exactly two Codex sessions: **A (this one): LLM data, training, evaluation, public files** and **B: ASR, noisy transcripts, Docker solution, disk**. This file was written by the reviewer on 12/11/2026 23:50 VN after a full audit of the project. It replaces every earlier prompt (`codex-v2x*.md` are history).

**How this prompt is used.** The user pastes this same prompt (or "read research/lifemate/codex-v22-A.md and follow it") every time the session starts, restarts or was cut off. It is written so that it can always be re-run: you find where you are from the state file (§R) and continue until §6 says the work is complete. You never need another prompt.

Work in `~/Documents/ChatGPT/zaic` on branch `codex/lifemate-autopilot`; edit training code in `.worktrees/train` (branch `codex/lifemate-train`) and merge into autopilot, as v21 did. Repo prose in English. **Every message to the user in Vietnamese, ≤ 8 lines, numbers first, prefixed `[A]`.**

**Goal.** Highest score on the **private test** (final ranking; Docker frozen 16/11/2026 23:59 GMT+7; private data 20–23/11). User target: 90. Current best public: 33.38 (R1 α0.7); official BEST still a035 32.65.

---

## R. Resume rule (do this first, every time)

1. `git status`, `git log -8 --oneline`. If `outputs/handoff/v22/A-NOW.md` **exists**: read it, then §0.3 files, check every claim of session `V22A` in `outputs/handoff/kaggle-claims.json` on Kaggle, collect finished jobs, and continue with the first step in §4 whose **DONE file** does not exist. Do not redo any step that has its DONE file. Skip to that step now.
2. If it does **not** exist (first start): commit leftover v21 state as "v21 final state", `mkdir -p outputs/handoff/v22`, save this prompt verbatim as `research/lifemate/codex-v22-A.md`, put the one-line banner "SUPERSEDED by codex-v22-A.md / codex-v22-B.md (12/11)" at the top of `research/lifemate/V21-NOW.md` and `codex-v21.md`, create `A-NOW.md` (§0.4), then start §4 at step A0.
3. Exactly **one** schedule, every 15 minutes: "read outputs/handoff/v22/A-NOW.md and research/lifemate/codex-v22-A.md §R, then continue". Pause every other schedule of this chat.
4. If the last disk audit in `outputs/handoff/v22/DISK.md` is older than 6 hours, run §1 before anything that writes more than 1 GiB.

---

## 0. Orientation

### 0.1 Machine, folders, data

| What | Where |
|---|---|
| Machine | User's Mac (M3 Pro 36 GB), shared with 3 other projects. All GPU work on Kaggle (T4×2 per notebook), pushed from the Mac. |
| Repo | `~/Documents/ChatGPT/zaic`, branch `codex/lifemate-autopilot`; training worktree `.worktrees/train` |
| Data (kit v3.2.0) | `~/Downloads/train+public_test` (`export LIFEMATE_DATA_ROOT=…`). Train 1,545 labelled samples, 5,036 audio clips with transcripts (6.83 h). Public 634 samples, 1,933 clips, no labels. |
| Shared bus (both sessions) | `outputs/handoff/v22/` (git-ignored, absolute path for B). Files: `A-NOW.md`, `B-NOW.md`, `RESULTS.jsonl` (append, one line per measurement, field `session`), `DISK.md`, `A2B.json` (you → B: checkpoints), `B2A.json` (B → you: ASR and transcripts), `PUBLIC.md` (public files and scores). |
| v21 history | `outputs/handoff/v20/BOARD.md`, `RESULTS.jsonl`, `research/lifemate/V20-FINDINGS.jsonl` (read-only now; write new facts to the v22 bus) |
| Kaggle | accounts in `kaggle/accounts.local.json` → `~/.kaggle-accN` (17 or more; read the file, the user added accounts). Claim lock `outputs/handoff/kaggle-claims.lockdir` + `kaggle-claims.json` before every push; your claims carry `"session": "V22A"`. Helpers: `scripts/kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`, `check_training_jobs.py`, `v21_training.py`, `v21_selected.py`, `v21_audio.py`, `v21_probe_recovery.py`, `v208_public.py`. Read `--help` before writing new code. |
| Retained checkpoints | On Kaggle as private datasets (see v21 BOARD rows `v21-c2-seg01…05`, `v21-r1-seg01`, `v20-i13-lr-b-01`, `v20-i18-seg01`). Keep no model weights on the Mac. |

### 0.2 Account split with session B

- Until Sat 14/11 07:00 VN (quota is low): B may hold at most 4 concurrent GPU claims, you the rest. B's ASR jobs have priority for quota on Friday if quota is short; your Friday GPU budget is ≤ 25 GPU-h in total (A2 collection costs nothing; A3 ≤ 4 h; A5 smoke ≤ 1.5 h; A6 teacher ≤ 12 h).
- From Sat 14/11 07:00: you take accounts for the wave-1 arms (§4 A7), B keeps 3 accounts, and **2 accounts stay free as the eval pool** (public/A152 jobs of either session; yours have priority).
- One GPU job per account. Never touch a claim of session `V22B` or of older sessions that is still running.

### 0.3 Read order at every start and after every autocompact

1. `research/lifemate/codex-v22-A.md` (this file) 2. `outputs/handoff/v22/A-NOW.md` 3. `outputs/handoff/v22/B2A.json` and `B-NOW.md` 4. `outputs/handoff/kaggle-claims.json` (your open claims) 5. last 15 lines of `outputs/handoff/v22/RESULTS.jsonl`.

### 0.4 A-NOW.md (≤ 14 lines, overwrite after every launch, collection and verdict)

Current step (A0–A10) and state; running jobs (account, slug, ETA); next action and time; waiting on user; best checkpoint line (`BEST-LLM: <name> A152@50=… public=…`); last update time. **Write before you act**: put the intended launch in A-NOW before pushing it.

---

## 1. Disk step (first start, and whenever §R.4 says so)

The Mac has ~73 GiB free of 927 and runs four projects. Free space is a hard constraint.

1. Run `df -h /` and `du -sh` on `kaggle/jobs`, `work`, `outputs/*`, `models/*`. Write the table to `outputs/handoff/v22/DISK.md` (path, size, keep/delete, one-line reason) under a section `## A <timestamp>`.
2. **You own and may delete** (take `mkdir outputs/handoff/disk-cleanup.lockdir` first, release after):
   - `kaggle/jobs/<id>/` staging of jobs whose claim is `done`/`failed`/`released`: delete `input/`, `assets/`, large kernel payloads; keep `plan.local.json`, `preflight.json`, `cpu-preflight.json`. (~24 GiB measured on 12/11, except `v21-a035-best-cuda20-01`, which is B's.)
   - `work/v20`, `work/v2010-*`, `work/v21/*-public-*`, `work/v21/c*`, `work/v21/r1*` once their results are in RESULTS/BOARD (not `work/v21/p5-baked`, B's).
   - Your own `kaggle/jobs/v22a-*` staging right after each successful push.
3. **Never delete:** `~/Downloads/train+public_test`; `models/v7-b-asr2-*`; `outputs/release/`; `outputs/submissions/`; `outputs/public/`; `outputs/handoff/` JSON/MD/JSONL state; collected `outputs/kaggle/v21-*` and `v22*` (they are small); `research/`; `.worktrees/train`; `kaggle/accounts.local.json`; anything modified in the last 2 hours; anything outside this repo (other projects, Docker images of other projects, `~/.kaggle-acc*`).
4. Rule while working: **≥ 60 GiB free at all times.** If below 60 GiB, stop writing, clean your own items, and tell B through `A-NOW.md` (B owns models/releases/Docker). Do not download checkpoints to the Mac; evaluation happens on Kaggle.
5. For each deletion > 1 GiB leave `<path>.DELETED.json` (what, size, how to recover).

---

## 2. What the audit found (facts; do not re-derive)

### 2.1 State at 12/11 23:05 VN

- BEST (packaged, safe): a035 = Qwen3.5-4B WiSE-FT α0.35, public **32.65**, A152 35.09. Best public so far: **R1 α0.7 = 33.38** (A152 34.52).
- New base Qwen3-4B-Instruct-2507, LoRA r64/α128 on all linear layers, all-turn supervision, I10 merge+cache inference. v21 results (A152 audio, T4, 30 s watchdog):

| Checkpoint | What it is | H20 gold probe | A152 α1 | A152 α0.7 | Public |
|---|---|---|---|---|---|
| I22 | I13 + 240 sources of the I18 recipe (gold+synthetic) | 70.7 | 35.75 (gold text 53.12) | 34.25 | file exists, 88 empty of 634, never submitted |
| R1 seg01 | I22 + 208 sources of 50/50 clean/noisy(Zipformer) gold | 63.2 | 38.00 | 34.52 | α0.7 = **33.38**; α1 file exists (38 empty), handed to user 12/11 23:25 |
| C2 c240 | I13 + gold-only | 60.7 | 37.00 | 34.50 | file exists (93 empty), not submitted |
| C2 c480 | | 60.7 | 40.29 | 38.78 | file exists (103 empty), handed to user 12/11 23:25 |
| C2 c720 | | 69.7 | 40.19 | 40.10 | shards running at 23:05 |
| C2 c960 | | 74.7 | **44.99** | running | shards running at 23:05 |
| C2 c1178 (epoch end) | | 74.7 | running | prepared | none |
| C3 (from F1, full manifest, LR 2e-5 eff. batch 16) | | ≤ 49.5 | ≤ 29.6 | ≤ 32.0 | closed |

- Seven v21 jobs were still running on Kaggle when the session was stopped: acc15 `v21-c2-c720-public-p0-01`, acc16 `v21-c2-c720-a070-public-p0-01`, acc11 `v21-c2-c720-a070-public-p1-01`, acc14 `v21-c2-c960-public-p0-01`, acc12 `v21-c2-c960-a070-a152-01`, acc9 `v21-c2-c1178-a152-01`, acc17 `v21-c2-c960-public-p1-01`. Their outputs are waiting on Kaggle.

### 2.2 Reviewer's error census (done on the retained traces; treat as given)

1. **ASR is the largest single loss.** Paired I22: gold text 53.12 vs audio 35.75 = **17.4 points**. On C2-c960 A152 only 15 of 152 transcripts are exact; samples with exact transcript score 52.6, samples with ≥ 20% character difference score 31.8. ASR2 turns "yên Nhật" into "email", "Kevin Park" into "viên bắp", "xăng ti mét" into "xăng tím". On public the transcripts are often unusable ("Nếu máy mới thì dời chạy vụ sau máy mổ hai tiếng"). The audio itself is clean (noise floor about −65 dB), so this is model weakness: ASR2 is Qwen3-ASR-0.6B with a **rank-8 LoRA on decoder projections only; the acoustic encoder was never adapted**. Session B is fixing this.
2. **Empty outputs on public are mostly ASR-noise refusals, and noisy-transcript training removes them.** I22 has 88 empty public outputs of 634; R1 (I22 + 208 sources of clean/noisy pairs) has 38; C2 (gold clean only) has 93–103. All are `final_text` at step 0, not timeouts. The gold empty rate in train is 7.2% (≈ 45 of 634). So clean-only fitting makes the model give up on garbled speech; training on realistic noisy transcripts makes it act. **Every v22 arm that can ship trains on clean + noisy views.**
3. **The LLM is still underfit on clean text.** I22 gold-text A152: 55 of 152 exact trajectories. Error classes: same tool sequence but wrong argument 35 (conditional thresholds, wrong device or account, dates), different write tools 26, ask-vs-act mismatch 13, extra or missing reads 13, should-be-empty 5. C2 shows one low-LR gold epoch moves H20 60.7 → 74.7 and A152 37 → 45 with no sign of saturation. No arm in the project's history has ever trained more than about one effective epoch on the full train set with a stable recipe.
4. **WiSE α < 1 on Qwen3-2507 is not a lever.** α0.7 ≤ α1 on A152 for I22, R1, C2-c240, c480, c720. No more α sweeps on training arms. (α is allowed once, on the final candidate, as a public measurement.)
5. **The grader is one NVIDIA A30** (Xeon Gold 6442Y, 64 GB RAM); our T4 is roughly 2.5× slower. A 30 s watchdog on T4 is far stricter than the real limit and costs 5–10 timeouts of 152. v22 measures with a **50 s T4 watchdog as the A30-equivalent** and also reports the 30 s number (§3.1).
6. **Process losses in v21:** six complete 634-sample public files were never given to the user because of the "S2 disaster" gate (one failed on 6 > 5 controller pre-validation rejections). C1 was closed after three infrastructure failures of the probe, not a model result. Training code hard-codes every recipe behind `raise ValueError` contracts, so each new arm cost hours of code and a 1,800-test run.

### 2.3 Closed directions (do not reopen)

Qwen3.5 as a training base; controller/prompt tweaks and inference entity repair (0 of 286 calls changed); one-knob pilots (head freezing, LoRA rate splits, dose, demo transfer, preference/DPO); WiSE α sweeps on arms; the S2 disaster gate; loss-based stop rules; ASR model swaps without fine-tuning (B handles ASR); new numeric gates of your own.

---

## 3. Rules for v22

### 3.1 Measurement

- **A152@50** (primary dev metric): full A152 audio on T4 with watchdog 50 s and controller budget 50 s. From the same run also report **A152@30** = the same scores with every sample whose `elapsed_seconds > 30` set to 0 (history-compatible approximation). Report timeouts for both.
- **H150 gold** (text) at 50 s: measures the LLM without ASR. **H20** = the fixed 20-sample gold probe (collapse alarm and cheap trend only).
- **Public** is the only measurement of unseen apps and of the real audio. The user uploads; 5 files per day. Public inference runs use the same 50 s watchdog.
- The ASR used in dev evaluation is whatever `B2A.json` → `asr_for_eval` names (ASR2 until B promotes a new one; it is the model that never trained on the A152 clips). When B promotes a new ASR, re-run A152 once for the current best checkpoint so that later numbers are comparable; note the ASR in every RESULTS line. **Public runs** use `B2A.json` → `asr_final` once it exists (the shipped ASR, trained on all train clips), otherwise `asr_for_eval`.
- One RESULTS line per measurement: `{session:"A", time, checkpoint, arm, sources_seen, metric, value, timeouts, empty, asr, watchdog, job}`.

### 3.2 Public files: measurement, not reward

- **Every complete 634-line file that passes the kit validator (`python -m zaic_tools --split public_test --root .. --validate file`) is offered to the user.** No S2 gate, no empty/timeouts/schema-rejection limits. Report the counts (empty, timeouts) in the hand-off line; they never block.
- Write the file to `outputs/public/<name>.jsonl`, add a row to `outputs/handoff/v22/PUBLIC.md` (name, checkpoint, A152@50, empty count, sha256, score when known), and tell the user in one line: path + why this file. If more than 5 files are ready on one day, rank them by expected information (the reviewer's order in §4 A2, then highest A152@50) and say which 5.
- When the user reports a score, record it in PUBLIC.md and RESULTS.jsonl. Never wait for a score to continue working.

### 3.3 Training runs

- All arms: Qwen3-4B-Instruct-2507, LoRA r64/α128 all linear layers, all-turn supervision, standard JSON tool calls, grad clip 1.0, FP16 base with FP32 adapters, one GPU per training process (the existing single-GPU path; no DDP).
- **Recipes are data.** Implement `scripts/v22_training.py` with an arm table loaded from `configs/v22-arms.json` (fields: `init`, `datasets` with per-epoch counts, `epochs`, `learning_rate`, `gradient_accumulation`, `warmup_ratio`, `seed`, `final_all_data`, `time_cap_hours`). Keep only these hard checks: public/private test rows can never enter training; dev arms (`final_all_data: false`) must exclude A152/H150/T100 ancestry (reuse `heldout_exclusion`); all-data arms must have `final_all_data: true`. Do not add other contract checks. A new arm must be a JSON edit, not a code change.
- Checkpoint every **480 sources** and at every epoch end; keep on Kaggle the best-H20 checkpoint, every epoch-end checkpoint and the latest. Segments ≤ 11 h (Kaggle limit 12 h) with exact resume (existing cursor/optimizer/RNG resume).
- **Second GPU for evaluation (new, required if its smoke passes):** while training runs on `cuda:0`, a background process on `cuda:1` evaluates saved checkpoints: H20 at every checkpoint; **A152@50 audio and H150 gold at every epoch end and at the final checkpoint**. It writes result files into the notebook output so that collection gets training state and scores together. If the A5 smoke of this path fails 3 times, fall back to the v21 path (H20 in-run, A152 by `v21_selected.py` on eval-pool accounts) and note it in A-NOW; do not spend more than 3 hours on it.
- **Stop rules (only these):** loss NaN/inf; two consecutive H20 probes < 0.6 × best-so-far of that arm; H20 timeouts ≥ 8 of 20; time cap. Loss values never stop a run. A probe infrastructure error is fixed and retried (≤ 3 attempts) and **never closes an arm**; while fixing, training continues.
- Tests: targeted tests for changed code on every commit; the full suite + Ruff once before the Friday smoke, once before wave 1 and once before the final merge. Not for state files.

### 3.4 Autonomy and no-stop

You decide launches, accounts, fixes and retries (≤ 3 diagnosed attempts per job) yourself. The user has pre-approved everything in this file. Ask the user only for: portal uploads (they upload public files), spending money, sharing outside the competition group, a rule question, or a §5 safety block. A report is not the end of a turn: after every message continue with the next runnable item; if nothing is runnable, `sleep` ≤ 8 minutes and re-check. Finished jobs are collected and scored within 30 minutes. No helpers/subagents. No new research memos, no new numeric gates, no pilots outside §4.

---

## 4. The work, step by step

Each step has a **DONE file** in `outputs/handoff/v22/`. A step with its DONE file is never repeated. Steps A3–A6 run in parallel with each other once A2's collections are in.

### A0. State and bus (≤ 20 min) → DONE `A0.done`
§R items 2–3. First Vietnamese message: "[A] v22 đang chạy: đang thu 7 job v21, file public kế tiếp dự kiến lúc …".

### A1. Disk step (§1) → DONE: section `## A <timestamp>` in `DISK.md`

### A2. Harvest v21 and get public numbers (start immediately) → DONE `A2.done`
1. Collect the seven running v21 jobs when they finish (do not relaunch, do not cancel). Score A152 runs with the existing scorer; assemble each p0+p1 pair into one 634-line file; run the kit validator.
2. Hand files to the user in this order (reviewer's ranking; R1 α1 and C2-c480 α1 were already handed over on 12/11 23:25 as `outputs/public/v22-review/v22-r1-alpha1-public.jsonl` and `…/v22-c2-c480-alpha1-public.jsonl`, with `v22-i22-alpha1-public.jsonl` as a spare):
   (1) **C2-c960 α1**, (2) C2-c720 α1, (3) C2-c720 α0.7 (only if a slot is free). Record them in PUBLIC.md together with the three already handed over. Ask the user once for the scores of all of them.
3. Fill this table in `outputs/handoff/v22/A2-table.md` as scores arrive: checkpoint, gold-only sources seen, A152@30, empty count on public, public score. It answers one question that fixes wave 1: **does gold-only fitting raise or lower public?** (R1 α1 vs α0.7 also tells whether α matters on public.)
4. `C2-best` := C2-c1178 if its A152 ≥ C2-c960 − 1.0, else C2-c960. Write it to `A2B.json` as `provisional_llm` (dataset slug, adapter path, α 1.0) so that B can test ASR candidates with it.

### A3. Baseline measurements for C2-best (≤ 4 GPU-h) → DONE `A3.done`
One notebook, both GPUs: **A152 audio at watchdog 50** and **H150 gold at watchdog 50** for `C2-best`. This gives A152@50, A152@30, H150 and the current ASR gap. All wave-1 arms are compared with these numbers.

### A4. Datasets (CPU, Friday) → DONE `A4.done` + `datasets.json`
Build these row sets with the existing renderer (whole-trajectory, all-turn targets) and record ids/counts/hashes in `outputs/handoff/v22/datasets.json`:
- `GOLD_DEV`: the exact C2 set (1,178 rows: train gold without A152/H150/T100 ancestry, plus its B1/B6 rows).
- `GOLD_ALL`: all 1,545 train sources plus the same B1/B6 augmentation rule applied to all sources.
- `NOISY_DEV` / `NOISY_ALL`: for each gold source, a copy whose user turns (final and history) are replaced by ASR transcripts; observations and targets unchanged; drop only rows whose transcript is empty. **Transcript source:** if `B2A.json` has `crossfit_transcripts.status == "READY"`, use that file (cross-fitted transcripts of the deployment ASR, all 5,036 clips). Otherwise use the existing Zipformer transcripts (`outputs/handoff/v20/v21-noisy-pairs-01`, extended to all sources for `NOISY_ALL`). Record which source was used. Rebuild once when B's file becomes READY (used from the next launch on; running arms are not restarted).
- `REPLAY`: from `outputs/handoff/v20/g2-accepted-assembly-04` take the program-generated tasks whose gold calls use at least one tool of the 11 public-only apps (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker), plus the function-masked/renamed gold rows of the G1 manifest (dev ancestry excluded for dev arms). Sampling per epoch: 450 public-app tasks + 250 masked rows, drawn without replacement with the arm's seed.
- `RATIONALE_*`: only if A6 produces it.

### A5. Trainer v22 + smoke (Friday; smoke ≤ 1.5 GPU-h, ≤ 3 attempts) → DONE `A5.done`
Implement §3.3 (arm table, multi-epoch with epoch checkpoints, 50 s evaluation watchdog as a parameter, second-GPU evaluator). Smoke job: 48 sources of `GOLD_DEV` from `C2-best`, one checkpoint, H20 on `cuda:1`, a 12-sample A152 and a 12-sample H150 on `cuda:1`, exact resume into a second 24-source segment. Pass = all result files present and resume cursor correct. **Deadline Fri 13/11 20:00 VN.** If the second-GPU path is not passing by then, use the fallback of §3.3 and move on.

### A6. Rationale data (optional big bet; lowest Friday priority; ≤ 12 GPU-h) → DONE `A6.done` or `A6.dropped`
Why: 35 of 97 gold-text failures are right tools with a wrong argument that needs a small computation (threshold comparison, "all except…", date arithmetic, choosing an account). A short written reason before each call lets a 4B model do that computation explicitly. The A30 grader leaves time for about 40 extra tokens per step.
1. With the existing G2 teacher path (the large open teacher model already used in `g2-teacher-pilot`), run **rationalisation given the gold answer**: input = the rendered conversation up to step k, the gold call k and its result; output = one Vietnamese sentence of ≤ 30 words that states the decisive facts for call k (values compared, ids chosen, why this tool now). Also one sentence for the final stop ("nothing more to do because …") and for empty-gold samples.
2. Automatic filter only: non-empty, ≤ 60 tokens, no tool-call JSON inside, must not mention the result of call k itself. Keep rows that pass; no manual audit.
3. Build `RATIONALE_DEV` / `RATIONALE_ALL`: same rows as `GOLD_*` and `NOISY_*`, but each **final-turn** assistant step target is `<think>{sentence}</think>\n<tool_call>…</tool_call>`; history turns are context only (no loss) in these rows. Inference for rationale arms strips `<think>…</think>` before parsing; `max_tokens` per step stays 256.
4. **Drop rule:** if `RATIONALE_DEV` is not complete for ≥ 90% of sources by **Sat 14/11 12:00 VN**, write `A6.dropped` and never return to it.

### A7. Wave 1: launch at Sat 14/11 07:05 VN → DONE `A7.done` (all arms pushed)
Before 07:00: full suite green, all arm inputs uploaded as private Kaggle datasets, kernels prepared, so that only the push remains. At 07:00 read quota of every account; an account is usable if quota ≥ 28 h. Push all arms within 30 minutes. Each arm: **two segments of ≤ 11 h on the same account (≤ 22 h)**, so it ends by about Sun 15/11 05:30.

Init for all arms = `C2-best` unless stated. "eff. batch" = gradient accumulation with batch 1. Cosine schedule over the arm's planned updates, warmup 3%.

| Arm | Data per epoch | LR / eff. batch | Plan | Question it answers |
|---|---|---|---|---|
| **D1** | `GOLD_DEV` | 2.5e-5 / 4 | 3 epochs | Do more clean epochs keep helping? (control) |
| **D2** | `GOLD_DEV` | 5e-5 / 2 | 3 epochs | More and larger updates |
| **D3** | `GOLD_DEV` + `NOISY_DEV` | 2.5e-5 / 4 | 2 epochs | Noise robustness on top of fit |
| **D4** | `GOLD_DEV` + `NOISY_DEV` + `REPLAY` (700/epoch) | 2.5e-5 / 4 | to the 22 h cap (~1.5 epochs) | The candidate final recipe |
| **D5** | same as D4 | 5e-5 / 2 | to the cap | D4 with stronger updates |
| **D4i** | same as D4, **init = I13** (`v20-i13-lr-b-01`) | 2.5e-5 / 4 | to the cap | Same recipe from the parent that still has unseen-app skills (the unfinished C1 idea) |
| **F3** | `GOLD_ALL` + `NOISY_ALL` | 2.5e-5 / 4 | to the cap | Ship twin of D3 |
| **F4** | `GOLD_ALL` + `NOISY_ALL` + `REPLAY` | 2.5e-5 / 4 | to the cap | Ship twin of D4 |
| **F5** | same as F4 | 5e-5 / 2 | to the cap | Ship twin of D5 |
| **F4s** | same as F4, seed 2 | 2.5e-5 / 4 | to the cap | Second seed for weight averaging with F4 |
| **R6** (only if A6 is done) | `RATIONALE_DEV` (clean + noisy) + `REPLAY` | 2.5e-5 / 4 | to the cap; launch when data is ready, latest Sat 12:30 | Does a written reason fix argument errors? |

If the A2 table shows that public fell as gold-only sources rose (c480 → c720 → c960) **and** R1 α1 beats every C2 file on public, change the init of D3, D4, D5, F3, F4, F5, F4s to the R1 seg01 checkpoint and keep D1, D2 on `C2-best`. Otherwise keep the table. Write the decision and its numbers into `A7-decision.md` before pushing. No other change to the table.

F arms contain the dev panels, so their own A152/H150 are only collapse alarms; a D twin's numbers stand in for its F twin.

### A8. Monitor, measure, hand over public files (Sat 07:30 → Sun 08:00) → DONE `A8.done`
- Every 15 minutes: job status, collect finished segments, start second segments immediately, record every in-notebook score.
- **Public files from wave 1 (eval-pool accounts, p0+p1 shards):** as soon as F4, F5 and F3 have their first epoch-end (or first 1,440-source) checkpoint, generate a public file for each (Sat evening). Sunday morning: final checkpoints of the best two F arms by their D twin's A152@50, plus `soup(F4, F4s)` (uniform average of the two adapters, same code path as existing interpolation). Hand each to the user under §3.2.
- **Provisional model for Solution #1:** at Sat 14/11 20:00 write to `A2B.json` → `solution1_llm` the checkpoint with the best **public** score known at that time (any of §2.1 files or wave 1); B packages it.
- If B promotes a new ASR (`B2A.json` → `asr_for_eval` changes), re-measure A152@50 once for the current best D checkpoint with it and use it in all later public runs.

### A9. Sunday decision and wave 2 (Sun 15/11 08:00 → 22:00) → DONE `A9.done`
1. Rank D arms by final A152@50 (tie-break H150). The best D arm names the recipe; its F twin is the ship candidate. If R6 beats its closest non-rationale twin (D4) by ≥ 2.0 on A152@50 **and** its timeouts at 50 s are ≤ 6 of 152, train the rationale ship twin `F6` (`RATIONALE_ALL` + `REPLAY`, from the best F checkpoint, ≤ 7.5 h) in wave 2.
2. **Wave 2 (launch by Sun 09:00, each ≤ 7.5 h, on the accounts with ≥ 8 h left):** continue the best F arm and the second-best F arm for one more segment on the final data (rebuilt `NOISY_ALL` if B's cross-fitted transcripts became READY after wave 1 started), half the arm's LR, cosine to zero. Plus `F6` if rule 1 says so.
3. Sun 17:00–20:00: public files for wave-2 finals and for `soup` of the two best F finals. Hand them over; the user has 5 slots on Sunday and 5 on Monday.
4. **Final choice at Sun 22:00 VN (extend to Mon 16/11 09:00 only if a Sunday-night public score is still missing):** the candidate with the **highest public score**; tie within 0.5 → higher D-twin A152@50. If no v22 candidate beats the best earlier public score, the final is that earlier best. Write `A2B.json` → `final_llm` (dataset slug, adapter path, α, ASR name used, public score, sha256). Tell the user in one line.

### A10. Support B until the Docker is submitted → DONE `A10.done`
Answer B's questions through `A-NOW.md`/`A2B.json` within 30 minutes (checkpoint access for B's accounts, inference flags, exact prompt rendering). Run the CUDA parity check of B's package against your public file for the final model if B asks (20 public IDs, must match exactly or be explained). After `final_llm` is written, launch no new training. Merge `codex/lifemate-train` into autopilot with the full suite green, commit state, final Vietnamese summary to the user: table of every v22 arm (A152@50, H150, public) and the final choice.

---

## 5. Safety rules (unchanged)

- Kaggle notebooks/datasets/models private, shared only with the "Zalo AI Challenge 2026" group. Never upload evaluation labels or final states to anything public.
- **No public-test or private-test data in training** and no labelling of test data (competition rule). Public audio and inputs are used for inference only. A152/H150/T100 enter training only in `final_all_data` arms.
- Inference offline; one ToolEnv per sample; all executed calls recorded; context ≤ 16,384 tokens; LLM < 5B and total < 6B parameters; models released before 26/10/2026 with a suitable licence.
- ≥ 60 GiB free on the Mac; protected paths of §1; no model weights kept locally.
- Never cancel or overwrite jobs you did not start. No helpers/subagents, browser control, merge to main, force-push, spending, Drive upload or portal submission.
- Never commit data, audio, weights, predictions, secrets, account identities or absolute paths.

---

## 6. Calendar (VN time). A missed line = one Vietnamese line to the user, then keep working.

| Time | Must be true |
|---|---|
| First start + 2 h | Seven v21 jobs collected; C2-c960 and C2-c720 public files handed to the user |
| First start + 8 h (latest Fri 13/11 16:00) | A3 numbers (A152@50, H150 for C2-best) recorded; `provisional_llm` in A2B.json |
| Fri 13/11 20:00 | A4 datasets built; A5 smoke passed (or fallback chosen) |
| Fri 13/11 23:00 | All wave-1 inputs uploaded and kernels prepared; A2 table filled with the scores the user has reported; `A7-decision.md` written |
| Sat 14/11 07:35 | All wave-1 arms running |
| Sat 14/11 20:00 | `solution1_llm` written; first wave-1 public files handed over |
| Sun 15/11 08:00 | Wave 1 collected and ranked; wave 2 launched by 09:00 |
| Sun 15/11 22:00 | `final_llm` written (latest Mon 16/11 09:00) |
| Mon 16/11 | Support B only. Work is complete when B reports the solution uploaded. |

## 7. Reporting to the user (Vietnamese, ≤ 8 lines, prefix `[A]`)

Send a message only for: a public file ready (path + one-line reason + empty count); a new best A152@50 or public score; the A7 decision; a missed calendar line; `solution1_llm` / `final_llm` chosen; a blocker that needs the user. Then keep working in the same turn.
