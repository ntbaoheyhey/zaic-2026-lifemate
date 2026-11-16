SUPERSEDED by codex-v22-A.md / codex-v22-B.md (12/11)
# LifeMate v21: complete prompt for a NEW Codex session (replaces v20.10)

You are the **single** LifeMate Codex session for Zalo AI Challenge 2026. This file was written on 12/11/2026 at about 10:40 VN by the reviewer, after the user stopped the v20.10 session. You start with **no chat history**. This file is self-contained: orientation, current state, the reviewer's verdict on v20, the new plan, the rules and the calendar. It replaces every earlier LifeMate prompt; `codex-v20*.md` files are history only.

Work in the repo root `~/Documents/ChatGPT/zaic` on branch `codex/lifemate-autopilot`. Edit training code in `.worktrees/train` (branch `codex/lifemate-train`), commit there, merge into autopilot. Repo prose in English. **Every message to the user in Vietnamese**, short, numbers first.

**Final goal:** the highest possible score on the **private test** (final ranking = private test, released 20/11; public LB is temporary). The user's target is 90. Every hour from now must be spent on things that can move the audio score this week: better checkpoints, more public measurements, and a working Solution #2 package for the new base. Solution deadline 16/11; internal freeze 14/11 12:00 VN.

---

## R. Resume rule: do not redo anything already done (read first)

Anything with an output file, a RESULTS.jsonl line, a V20-FINDINGS line, a BOARD state, a claim in `outputs/handoff/kaggle-claims.json`, or a commit is DONE. Do not redo, rebuild or relaunch it.

### First 20 minutes

1. `git status`, `git log -15 --oneline`, `git worktree list`. Commit any uncommitted v20 state (V20-NOW, BOARD, FINDINGS) as "v20.10 final state". The edits to old v16–v18 history files are banners: commit them as "history banners" if that is all they are. `docs/handover/RESOURCES.md.lock` is a stale lock: remove it if no process holds it.
2. Read: this file → `research/lifemate/V20-NOW.md` → `outputs/handoff/v20/BOARD.md` rows **F1-I10, S1–S4, I13, I15, I18, I22, I23, I24, I25, I22 public fallback, I22 paired gold** → `outputs/handoff/kaggle-claims.json` → last 20 lines of `outputs/handoff/v20/RESULTS.jsonl` and `research/lifemate/V20-FINDINGS.jsonl`.
3. Check the Kaggle status of every running claim. At 10:03 VN these were running:
   - **I22 public p0** (acc15) and **p1** (acc16): 317 samples each, 4 h cap, launched 10:00/10:03.
   - **I22 paired gold** (acc11): A152 gold-text with the exact I22 checkpoint, 1.75 h cap, launched 09:48.
   - **I24** gold-only dose pilot (acc14) and **I25** unequal LoRA rates pilot (acc12), 4 h caps, launched about 08:10/08:31.
   Collect anything finished. Never relaunch a running, queued or done job.
4. Save this file verbatim as `research/lifemate/codex-v21.md`. Create `research/lifemate/V21-NOW.md` (format §0.5). Put a one-line banner at the top of `V20-NOW.md` and `codex-v20.md`: "SUPERSEDED by codex-v21.md (12/11)". Keep using `outputs/handoff/v20/` BOARD, RESULTS.jsonl, INITIATIVES and V20-FINDINGS.jsonl (append; do not create new copies). Commit.
5. Exactly **one** schedule, every 15 minutes: "read research/lifemate/V21-NOW.md and research/lifemate/codex-v21.md §0.3, then continue". Pause duplicates.
6. Then go straight to §3 (the plan), item P0.

---

## 0. Orientation (you are a new chat; everything lives on this Mac)

### 0.1 Machine and folders

| What | Where |
|---|---|
| Machine | User's Mac (M3 Pro, 36 GB). GPU work runs on Kaggle (T4×2), pushed from this Mac with the Kaggle CLI. |
| Repo | `~/Documents/ChatGPT/zaic` (branch `codex/lifemate-autopilot`; remote `github.com/ntbaoheyhey/zaic-2026-lifemate`, private) |
| Training worktree | `.worktrees/train` (branch `codex/lifemate-train`). If missing: `git worktree add .worktrees/train codex/lifemate-train`. Never delete it. |
| Competition data (kit v3.2.0) | `~/Downloads/train+public_test`. `export LIFEMATE_DATA_ROOT=~/Downloads/train+public_test` (absolute in the shell, never in commits). Train 1,545 samples with audio+labels; public_test 634 IDs (audio only); kit (ToolEnv, validate.py, utils.canon). |
| Python | `.venv` in the repo. Kaggle CLI venv as recorded in `kaggle/ACCOUNTS.md`. |
| Models | `models/` (incl. `qwen3-4b-instruct-2507-*`, `v7-b-asr2-8bit-01`, `v7-b-asr2-fp16-01`); ASR candidates in `outputs/model-research/` (Zipformer-30M-RNNT, PhoWhisper-medium/small, whisper-large-v3-turbo). |
| BEST definition | `research/lifemate/BEST.json` (take its `.lock` before changing; change only under §4 promotion rule). |
| Solution #1 (safety net) | `outputs/release/pipeline-03/` with `SUBMIT.md`. Do not touch. |
| Disk | `research/lifemate/disk-policy.md`; keep ≥ 60 GiB free (114 GiB free at 10:20 VN). |

### 0.2 Kaggle accounts

- **17 accounts acc1–acc17** (all belong to the team; acc13 had a CUDA error and is unverified). `kaggle/accounts.local.json` (git-ignored) maps them to `~/.kaggle-accN`. Select with `KAGGLE_CONFIG_DIR` (or `KAGGLE_API_TOKEN` from `access_token`) per command. Never print tokens or identities.
- Quota 30 GPU-h/account/week. Check quota before each launch. **One GPU job per account; no global job cap.**
- **Claim lock before every push:** `mkdir outputs/handoff/kaggle-claims.lockdir`, update `kaggle-claims.json` atomically, `rmdir`. Mark `done` with actual GPU-h after collection.
- Helpers already exist: `scripts/kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`, `kaggle_inputs.py`, `check_training_jobs.py`, `kaggle_public_gate.py`, `v20_g1_evaluate.py`. Read `--help` before writing anything new. Job folders `kaggle/jobs/<id>/`; collected outputs `outputs/kaggle/<id>/`.
- **Known pitfall (fixed 12/11 09:56):** Kaggle expands an uploaded `.tar.gz` into many files; use the repaired expanded-mount path from `work/v2010-public-mount/`.
- Everything on Kaggle stays private, shared only with the "Zalo AI Challenge 2026" group.

### 0.3 State files: read in this order at every start, every turn and after every autocompact

1. `research/lifemate/codex-v21.md` (this prompt)
2. `research/lifemate/V21-NOW.md`
3. `outputs/handoff/v20/BOARD.md` (only the rows you need)
4. `outputs/handoff/kaggle-claims.json`
5. Last 20 lines of `outputs/handoff/v20/RESULTS.jsonl` and `research/lifemate/V20-FINDINGS.jsonl`

Files win over any chat summary. Never rerun a job that has a result.

### 0.4 Resume after a crash or a new chat

The user types: "Bạn là phiên LifeMate v21. Đọc research/lifemate/codex-v21.md mục R và 0 rồi tiếp tục từ V21-NOW." Then: `git status`, read §0.3, check claimed jobs, collect finished ones, take the next step in V21-NOW.

### 0.5 Anti-forget rules

1. **Write before you act.** Before a launch or step, write it in V21-NOW (step, account/slug, expected output file, next check time). After the result, rewrite V21-NOW before anything else.
2. **V21-NOW** (≤ 12 lines, overwrite): current plan item (P0–P6) and state; running jobs (account, slug, ETA); one next step; what waits on the user; BEST line; last update time; every 2 h one self-check line "on track with §5? yes/no + reason".
3. **V20-FINDINGS.jsonl** append-only: `id`, `time`, `claim`, `evidence`, `status`. Reports to the user only use facts from FINDINGS or RESULTS.
4. Steps ≤ 45 minutes, each produces a file. Commit NOW/BOARD/RESULTS/FINDINGS after every launch, collection and verdict.
5. Never paste long logs into the chat (`tail -n 20`, `jq`).

---

## 1. Where we are (reviewer audit, 12/11 10:20 VN)

### 1.1 What v20 achieved (real progress)

- **Base switched to Qwen3-4B-Instruct-2507** (standard native JSON, all-turn supervision, I10 merge+cache inference). Qwen3.5-4B is closed for training.
- **The pipeline can fit:** F1-I10 (100 sources, epoch 6) TF 95.0%, train100 88.67, 0 errors.
- **Text generalisation improved a lot:** historical H150 gold control was **43.73**; Qwen3-2507 checkpoints now reach **H150 58.21 (I15/I13 ckpt) and 58.51 (I22 = I18 snapshot)**. I13 H50 61.87; I18 probe H20 70.67 at 240 sources (best probe ever).
- **First audio gain since 10/11: I22 A152 = 35.75** vs BEST a035 A152 35.09 (+0.66), 0 execution errors.
- G2 data: accepted assembly04 = 5,396 rows (5,225 program + 37 wording + 134 teacher), 56 apps; G3 candidate04 = 6,980 rows. Track A ASR swap: all four alternatives fail (Zipformer 12.24% CER vs ASR2 12.92%, not better on slots); keep ASR2.
- Engineering fixes that stay: audio startup (merge LLM before allocating ASR2), expanded-mount public inputs, I10 cache.

### 1.2 What did not work

- **BEST unchanged for 2 days** (a035 public 32.65). **No Qwen3-2507 model has ever been measured on public** (the first one, I22, launched at 10:00 on 12/11).
- Every long training arm was stopped or failed: S1/S2/S4 stopped at 576 sources by the loss guard; S3 full epoch H150 52.76 / A152 29.17; I23 stopped (loss +66%); I18 stopped at 240 sources by the loss guard **while its probe was H20 70.67, 0 timeouts**.
- Fitted Qwen3-2507 models are **much weaker on audio than on text**: F1 A152 24.85, S3 29.17, I15 29.14, I22 35.75, while their H150 is 52–58. The old a035 (WiSE-FT α 0.35, mostly base weights) is robust to ASR noise; our new fine-tunes mostly are not.
- About 25 initiatives in 30 h; most were one-knob variants (frozen head, unequal LoRA rates, dose, demos, adapters) each judged by a strict pre-registered gate and closed. Heavy per-launch ceremony (full 1,800-test suite, pins, privacy receipts) for every small pilot.

### 1.3 Reviewer's verdict: right base, wrong selection rules

The direction (Qwen3-2507, full fit, verified data) is right. **Three rules are wrong and are replaced in v21:**

1. **The loss-rise guard (the reviewer's own v20.9 rule) is a bad stop signal.** "Last-200-source loss > 25% above its running minimum" on a shuffled stream of very different trajectories fires on normal noise: the running minimum of a noisy window is biased low. It killed I18 at its best probe. **v21 removes the loss guard as a stop rule.** Stops are decided by held-out probes only (§2.2).
2. **The selection metric was text (H150 ≥ 60), but the score is audio.** I22 passed the A152 floor and is the only audio gain, yet was labelled FAIL. **v21: A152 audio and public are the decision metrics; H150 is descriptive and a tie-breaker** (§4).
3. **Public submissions were treated as a final reward, not a measurement.** We have about 5/day × 4 days ≈ 18 public measurements left before the 16/11 deadline; public is the only signal on the 11 unseen apps. **v21: every candidate with A152 ≥ 34.4 and 0 errors goes to public** (cap 5/day, §4).

And one gap: **Solution #2 packaging for the Qwen3-2507 stack does not exist** (the release backend is built around the Qwen3.5 FLA package). Without it, nothing we train this week can be submitted. This starts now, on CPU, in parallel (P5).

---

## 2. Working rules for v21 (replace the v20 rules where they conflict)

### 2.1 Autonomy (unchanged from v20.5/v20.6)

You decide operational choices yourself: launches, accounts, recipes inside §3, fixes, retries (≤ 3 attempts per job with a diagnosed fix each time). The user pre-approves everything in this file. Ask the user only for: spending money, portal uploads (they upload public files themselves), sharing outside the group, rule questions, or anything that breaks §6 safety.

### 2.2 New training-run rule: probe-selected checkpoints (replaces the v20.9 collapse guard)

Inside every training run:
- Save a checkpoint every **240 sources** (keep at most the best 2 + the latest on Kaggle output).
- At each checkpoint run the **H20 probe** (the same fixed 20 gold-text samples as before, I10 stack, 30 s watchdog). Log probe score, timeouts and training loss.
- **Track best-so-far probe.** The run's deliverable is the **best-probe checkpoint**, not the last one.
- **Stop only when** one of these holds:
  - two consecutive probes < 0.75 × best-so-far, or
  - probe timeouts ≥ 8/20 (degenerate generation), or
  - loss is NaN/inf or > 3× its first-checkpoint value (true divergence), or
  - the time cap is reached.
- Training loss is logged and reported but **never** stops a run by itself.
- At the end, run full **A152 audio** (and H150 gold if time allows) on the best-probe checkpoint, and on the second-best if its probe is within 3 points.

### 2.3 Lean mode (less ceremony, more measurements)

- **No new one-knob pilots** (head freezing, factor-rate splits, dose variants, demo transfer, external adapters, preference variants). The v21 plan in §3 is the queue; initiatives must change the audio score by a plausible ≥ 2 points and fit before 14/11 12:00.
- Tests: run the targeted tests for the code you changed on every commit; run the full suite + Ruff before each merge of `codex/lifemate-train` into autopilot and before packaging. Do not re-run the full suite for state-file-only commits.
- Pins, privacy receipts and manifests: keep what launch_job.py already writes; do not add new per-launch documents.
- One BOARD row per job; RESULTS.jsonl one line per measurement. No long prose in BOARD.

### 2.4 No-stop rules (unchanged in substance)

A report is not the end of a turn: after a message, continue with the next runnable item. Waiting for Kaggle is not a reason to stop: do P5 packaging, P3 data prep, collection, scoring. If nothing is runnable, `sleep` ≤ 8 minutes and recheck. A finished job is collected and scored within 30 minutes. Fix errors yourself (diagnose, fix, retry), log one FINDINGS line, switch to another item meanwhile. Allowed stops: the user says stop; a §6 safety rule blocks everything (written in V21-NOW); §5 calendar complete including Solution #2.

---

## 3. The plan (priority order; run in parallel on separate accounts)

### P0. Harvest what is already running (now → 14:30)

1. **I22 paired gold** (acc11): collect; compute paired gap `G = A152_gold(I22) − A152_audio(I22) (35.75)`. Record in FINDINGS. G decides the size of P3 (see P3).
2. **I22 public p0/p1** (acc15/16, ETA ≈ 14:00–14:05): collect, merge into one 634-line jsonl, run validate.py and the S2 disaster checks (empty / timeouts / schema vs frozen a035 limits). Write it to `outputs/public/` with a short `README` line, and tell the user in one Vietnamese line: path + "nộp lên public". **This is the first public number for Qwen3-2507.**
3. **I24 (acc14) and I25 (acc12)**: let them finish their current 4 h pilot (sunk cost, ends ≈ 12:10/12:30). Collect. Do not continue them under the old loss guard. If either has a saved checkpoint whose probe ≥ 60 with ≤ 2 timeouts, run its A152 (≤ 1.5 h); otherwise close them. No continuations of I23/I24/I25 recipes.

### P1. WiSE-FT on Qwen3-2507 (start now; cheapest audio lever; never tried on this base)

Evidence: WiSE-FT is how BEST was made on Qwen3.5 (α 0.35 beat higher α on public), and our fitted 2507 checkpoints lose 20–30 points from text to audio. Interpolating fine-tuned LoRA weights with the base should trade a little text accuracy for robustness to ASR noise.

- Source checkpoints: **I22** (I18 snapshot) first; then **I15** (retained I13).
- Interpolation: scale the LoRA delta by α ∈ {0.5, 0.7} (α 1.0 = I22 itself, already measured 35.75). Same I10 stack, ASR2, controller.
- Each α: A152 audio full 152 (≈ 1.5 h each on its own account). Run both α of I22 in parallel now; I15 α 0.7 on a third account.
- Any α with A152 ≥ 34.4 and 0 errors → public (§4). If α 0.5 > α 0.7 > 1.0 on A152, also run α 0.35.
- Use the same interpolation code path as the a035 BEST (check `BEST.json` and the v18/v19 W1 code); for Qwen3-2507 the delta is the merged LoRA delta.

### P2. Probe-selected continuation training (launch by 12:30; the main training bet)

All arms: Qwen3-2507, standard JSON, all-turn loss, I10, the §2.2 probe rule, 1 GPU per account, **≤ 8 h each**.

| Arm | Start from | Data | Recipe | Why |
|---|---|---|---|---|
| **C1** | retained I13 checkpoint (the I18 initialisation) | exact I18 coverage: the 1,721 G1 sources not seen by I13 | I18 recipe: LR 2.5e-5, batch 4 (accum), clip 1.0, warmup 5%, cosine | I18 was the best trajectory (probe 70.67) and was killed only by the loss guard. Finish it properly. |
| **C2** | retained I13 checkpoint | gold-only: train gold excluding A152/H150/T100 ancestors + B1/B6 rows (the S3 set) | same as C1 | Separates "synthetic coverage" from "gold refinement" at the same init. |
| **C3** | F1-I10 epoch-6 checkpoint (100-source fit) | the full clean G1 manifest (3,267) | LR 2e-5, effective batch 16, clip 1.0, warmup 5%, cosine, 1 epoch | A different, well-fitted start; tests whether a stable low-LR pass from a fitted model keeps the fit and gains coverage. |

- Each arm's best-probe checkpoint gets A152 audio; then WiSE α from P1's best α (and α 1.0). Candidates with A152 ≥ 34.4, 0 errors → public.
- If an arm stops by §2.2 before 720 sources, record why in one line and give the account to P3.

### P3. ASR-robust agent training (size set by the P0 paired gap G)

If **G ≥ 10 points**, the audio path is the main bottleneck and P3 gets two accounts; if G < 10, one account.

The problem: ASR2 was fine-tuned on all 3,166 train audio clips, so ASR2 transcripts of train audio are unrealistically clean, and I21's cached noise failed its manual audit (10/20). Fix the noise source, not the audit:

1. **Noise source:** transcribe train audio with an ASR that **never saw our train audio** and has a similar error level: Zipformer-30M-RNNT (CER 12.24% on our 534 clips, close to ASR2's 12.92%), on Mac/CPU or a Kaggle job. Verify on the 534-clip panel that its errors on names/numbers look like ASR2's (error-type histogram), and record this.
2. **Data:** for every train source not in A152/H150/T100 ancestry, make a copy where the user turns are replaced by the Zipformer transcript; keep the gold trajectory (tool calls with correct entity names from the observations). **Keep all rows**; the training target is "act correctly from noisy speech". Exclude only rows where the transcript is empty or the request intent is clearly lost (a cheap automatic check: the gold first tool name or a required numeric slot is unrecoverable from the transcript AND absent from any observation). No manual 18/20 gate; A152 decides.
3. **Arm R1:** start from the best available checkpoint (I22 now; switch to a P2 winner if one exists by launch time), 50% noisy / 50% clean mix, C1 recipe, §2.2 probes (probe on gold text H20 **and** on a fixed 20-clip audio-ASR2 transcript probe if available without new inference; otherwise gold only), ≤ 6 h. Paired with C1/C2 on A152.
4. **Inference-side entity repair (CPU first, then 1 A152 run):** at controller level, when a tool argument string that should name an existing entity (contact, item, place, playlist…) is not an exact match to any entity seen in observations or schema enums but is within a small normalised edit distance of exactly one, replace it with that entity and record the repair. Measure first on the retained I22 A152 traces offline (how many failed calls would change), then one A152 run if ≥ 5 calls change. This is not the old controller tweaks: it targets ASR name errors, which the 2.82-point H150 ceiling (gold text) did not measure.

### P4. Final model (G3-lite) by 13/11 evening

- At **13/11 08:00 VN**, take the best promoted or best-public candidate (from P1/P2/P3). If its public ≥ BEST+0.6, launch one **G3-lite** continuation: from that checkpoint, 1 short pass (≤ 6 h) over the accepted G2 rows + all train gold **including** A152/H150/T100 sources, same recipe at half LR, §2.2 probes on H20 (now in-distribution, so treat it only as a collapse alarm).
- G3-lite is judged by **public only** (dev panels are now in training). Submit it; promote only if public ≥ current BEST + 0.6.
- If nothing reaches public ≥ BEST+0.6 by 13/11 12:00, skip G3-lite and spend the GPUs on more WiSE α / checkpoint public measurements of the best candidates.
- The old 6,980-row 2-epoch G3 (≈ 10 h/epoch) is cancelled: no time.

### P5. Solution #2 package for the Qwen3-2507 stack (CPU work starts now, in parallel)

Must be done regardless of model choice; the final model is swapped in at the end.
1. Today: build the Solution #2 inference entrypoint for **Qwen3-2507 + LoRA (merged, optional WiSE α) + ASR2 + I10 controller**, reusing `outputs/release/v18-solution2-skeleton` and the existing Docker layout of Solution #1 (`outputs/release/pipeline-03`). It must read the official input format, run offline, enforce the 30 s/sample watchdog, LLM < 5B, total < 6B, and write the official output.
2. 13/11: Docker build on the Mac (watch disk ≥ 60 GiB), CPU smoke on 3 samples, then a Kaggle CUDA smoke on 20 public IDs comparing outputs with the Kaggle eval runner (must match exactly or explain).
3. 14/11 12:00 freeze: swap in the final promoted model, rebuild, smoke, write checksums and `SUBMIT.md`. The user uploads (Drive + checksum); you never upload.
4. Fallback is always the BEST that is packaged and smoke-tested (a035 / Solution #1 exists already).

### P6. Research (only while waiting; only what changes P1–P4)

Allowed questions: WiSE/model-soup ratios for LoRA SFT on tool calling; ASR-noise-robust SLU/agent training (noisy-transcript augmentation, N-best); entity repair in spoken task-oriented dialogue. ≤ 30 minutes per question, one SOURCES.jsonl line per source, one FINDINGS line per conclusion. No new research memos.

---

## 4. Selection and promotion rules (v21; replace G1/G3 gates)

| Stage | Rule |
|---|---|
| **Probe → A152** | Best-probe checkpoint of each run (§2.2) gets full A152 audio. |
| **A152 → public** | A152 ≥ **34.4** (BEST 35.09 minus noise margin) and 0 execution errors and S2 disaster checks pass (empty / timeouts / schema within a035 limits). Highest A152 first. **Cap 5 public files per day**; rank candidates if more qualify. |
| **Public → BEST** | public ≥ **BEST + 0.6** (now ≥ 33.25). If the gain is +0.6…+1.2, it stays BEST only if a second candidate from the same recipe family also beats old BEST, or its A152 is also ≥ BEST A152. Update `BEST.json` under lock. |
| **Package** | Only BEST goes into Solution #2. |

H150 gold is measured when cheap and used only as a tie-breaker between candidates within 0.5 public points. **No new numeric gate may be added** unless it is written here by the reviewer or the user.

Each public file: pre-register in BOARD (candidate, A152, why), validate 634 lines, write to `outputs/public/<name>.jsonl`, tell the user one Vietnamese line with the path. The user uploads and tells you the score; record it in RESULTS.jsonl when they do (if they have not answered, keep working; never wait for it).

---

## 5. Calendar (VN time; a missed line = one Vietnamese line to the user, then keep working)

| Time | Must be true |
|---|---|
| 12/11 11:30 | V21-NOW live; I22 paired gold collected and G recorded; P1 WiSE α 0.5/0.7 on I22 launched |
| 12/11 12:30 | P2 C1, C2, C3 launched (separate accounts); I24/I25 collected |
| 12/11 14:30 | I22 public file validated and handed to the user |
| 12/11 16:00 | P3 Zipformer transcripts of train audio done; R1 data built; P5 entrypoint passes CPU tests |
| 12/11 18:00 | P1 A152 results; qualifying α on public; R1 launched |
| 12/11 22:00 | P2 first full A152 results; best candidates on public (≤ 5 for 12/11) |
| 13/11 08:00 | G3-lite decision (launch or skip) |
| 13/11 18:00 | Docker built + CUDA smoke pass for the current BEST |
| 13/11 22:00 | G3-lite public measured (if launched) |
| 14/11 12:00 | Freeze: final BEST packaged, checksums, SUBMIT.md; user uploads |
| 15/11 | Only fixes to the package; no new training |

---

## 6. Safety rules (unchanged)

- Kaggle notebooks, datasets and models private; shared only with the "Zalo AI Challenge 2026" group. Never upload evaluation labels or final states.
- **No public-test or private-test data in training** (public audio may be used only for inference). A152/H150/T100 are train-split dev panels and may be used in G3-lite only.
- Inference offline: one ToolEnv per sample, actual calls recorded (incl. schema rejections), 30 s watchdog, context ≤ 16,384, LLM < 5B, total < 6B. Verify release date and licence of any new model (Zipformer: record licence before using its transcripts for training).
- Keep ≥ 60 GiB free on the Mac; respect protected paths; keep no local intermediate checkpoints.
- Never cancel or overwrite jobs you did not start; leave legacy T053 alone.
- No helpers/subagents, browser control, merge to main, force-push, spending, Drive upload or portal submission.
- Never commit data, audio, weights, predictions, secrets, account identities or absolute paths.

---

## 7. Reporting to the user (Vietnamese, ≤ 8 lines, numbers first)

Send a message only for: a public-ready file (path + one-line reason), a BEST change, an A152 result ≥ 34.4, a missed calendar line, the Solution #2 package ready, or a blocker that needs the user. Then keep working in the same turn.

First message after resume (one time): "v21 đang chạy: đã thu …, đang chạy …, file public I22 dự kiến ~14:00."
