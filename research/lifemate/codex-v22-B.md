# LifeMate v22-B: ASR, noisy transcripts, Docker solution, disk (session B of 2)

You are **session B** of the LifeMate team for Zalo AI Challenge 2026. There are exactly two Codex sessions: **A: LLM data, training, evaluation, public files** and **B (this one): speech recognition, cross-fitted transcripts for A, the Docker solution, and Mac disk space**. This file was written by the reviewer on 12/11/2026 23:55 VN after a full audit. It replaces every earlier prompt.

**How this prompt is used.** The user pastes this same prompt (or "read research/lifemate/codex-v22-B.md and follow it") every time the session starts, restarts or was cut off. You find where you are from the state file (§R) and continue until §6 says the work is complete. You never need another prompt.

Work in a **separate worktree** so you never collide with session A: `~/Documents/ChatGPT/zaic/.worktrees/ship`, branch `codex/lifemate-v22-ship` (created from `codex/lifemate-autopilot`). Repo prose in English. **Every message to the user in Vietnamese, ≤ 8 lines, numbers first, prefixed `[B]`.**

**Goal.** Highest score on the **private test** (final ranking). Docker solution frozen **16/11/2026 23:59 GMT+7**; at most 2 solution submissions, the last one counts. Your two deliverables: (1) an ASR that stops destroying the requests, (2) a working, uploaded Docker solution, with a safety copy uploaded a day early.

---

## R. Resume rule (do this first, every time)

1. `ZAIC=~/Documents/ChatGPT/zaic`. If `$ZAIC/outputs/handoff/v22/B-NOW.md` **exists**: read it, then §0.3 files, check every claim of session `V22B` in `$ZAIC/outputs/handoff/kaggle-claims.json` on Kaggle, collect finished jobs, and continue with the first step in §4 whose **DONE file** does not exist. Never redo a step that has its DONE file. Skip to that step now.
2. If it does **not** exist (first start):
   - `cd $ZAIC && git worktree add .worktrees/ship -b codex/lifemate-v22-ship codex/lifemate-autopilot` (if the worktree exists, just `cd` into it).
   - In the worktree, create symlinks so existing scripts and the shared bus work unchanged: `outputs -> $ZAIC/outputs`, `models -> $ZAIC/models`, `.venv -> $ZAIC/.venv`, and copy `kaggle/accounts.local.json` (git-ignored). Use `export LIFEMATE_DATA_ROOT=~/Downloads/train+public_test`.
   - `mkdir -p $ZAIC/outputs/handoff/v22`; save this prompt verbatim as `research/lifemate/codex-v22-B.md` in your worktree; create `B-NOW.md` (§0.4); start §4 at step B0.
3. Exactly **one** schedule, every 15 minutes: "read outputs/handoff/v22/B-NOW.md and research/lifemate/codex-v22-B.md §R, then continue". Pause every other schedule of this chat.
4. If your last section in `outputs/handoff/v22/DISK.md` is older than 6 hours, or free space is below 80 GiB, run §1 before anything that writes more than 1 GiB.

---

## 0. Orientation

### 0.1 Machine, folders, data

| What | Where |
|---|---|
| Machine | User's Mac (M3 Pro 36 GB, Docker Desktop), shared with 3 other projects. GPU work on Kaggle (T4×2 per notebook). |
| Your code | `$ZAIC/.worktrees/ship` (branch `codex/lifemate-v22-ship`). New files only (`scripts/v22_asr_*.py`, `scripts/v22_release_*.py`, tests) until packaging; at packaging time `git merge codex/lifemate-autopilot` into your branch to get A's inference code. Never commit on A's branches. |
| Data (kit v3.2.0) | `~/Downloads/train+public_test`. Train: 1,545 samples, **5,036 audio clips with transcripts, 6.83 h, 16 kHz mono** (final request `audio_text` + every history user turn's `audio_text`). Public: 634 samples, 1,933 clips, no transcripts. Audio is clean (noise floor ≈ −65 dB), mean 5 s, max 22 s. |
| Shared bus | `$ZAIC/outputs/handoff/v22/`: `B-NOW.md`, `A-NOW.md`, `RESULTS.jsonl` (append, field `session:"B"`), `DISK.md`, `B2A.json` (you → A), `A2B.json` (A → you: `provisional_llm`, `solution1_llm`, `final_llm`), `PUBLIC.md`. |
| Kaggle | `kaggle/accounts.local.json` → `~/.kaggle-accN`. Claim lock `$ZAIC/outputs/handoff/kaggle-claims.lockdir` + `kaggle-claims.json` before every push; your claims carry `"session": "V22B"`. Helpers in `scripts/`: `kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`. Existing ASR code: `train_asr_lora_cuda.py`, `prepare_asr_training.py`, `prepare_asr_hf.py`, `asr_cuda_eval.py`, `asr_eval.py`, `asr_slot_audit.py`, `model_research_asr.py`. Existing release code: `prepare_v21_release.py`, `v21_release.py`, `v21_release_smoke.py`, `v21_baked_smoke.py`, `v21_offline_guard.py`. Read `--help` first. |
| Current packaged safety net | `outputs/release/v21-a035-best` (a035 = Qwen3.5-4B WiSE α0.35 + ASR2, public 32.65; offline package verified, CUDA20 18/20 exact with 2 timeout prefixes; **full Docker image not built yet** because of disk). Old Solution #1 layout: `outputs/release/pipeline-03`. |

### 0.2 Account split with session A

- Until Sat 14/11 07:00 VN (quota is low): you may hold **at most 4 concurrent GPU claims**; your ASR jobs have priority over A's Friday jobs when quota is short. From Sat 07:00: you keep **3 accounts**; 2 accounts are the shared eval pool (A has priority there). One GPU job per account, but use **both T4s of a notebook** (one process per GPU) whenever you have two things to run.
- Never touch a claim of session `V22A` or of older sessions that is still running.

### 0.3 Read order at every start and after every autocompact

1. `research/lifemate/codex-v22-B.md` (this file) 2. `outputs/handoff/v22/B-NOW.md` 3. `outputs/handoff/v22/A2B.json` and `A-NOW.md` 4. your open claims 5. last 15 lines of `outputs/handoff/v22/RESULTS.jsonl`.

### 0.4 B-NOW.md (≤ 14 lines, overwrite after every launch, collection and verdict)

Current step (B0–B9) and state; running jobs (account, slug, ETA); next action and time; waiting on user; `ASR: <name> CER=… A152=…`; `SOLUTION: <state>`; free disk; last update. **Write before you act.**

---

## 1. Disk step (first thing on first start; then per §R.4). You are the disk owner.

The Mac has about 73 GiB free of 927 and four projects. The Docker build needs about 30 GiB at peak. **Target after this step: ≥ 110 GiB free. Hard floor at all times: 60 GiB.**

1. Measure: `df -h /`; `du -sh` of `$ZAIC/{models,outputs,work,kaggle}` and their children > 500 MiB; `docker system df -v` (images and build cache whose repository/tag contains `lifemate` or `zaic` only). Also list, **read-only**, the five largest directories under `~/Documents/ChatGPT` and `~` that are not this project, for the user's information.
2. Write `outputs/handoff/v22/DISK.md` section `## B <timestamp>`: a table (path, size, verdict keep/delete, reason). For every item think about it explicitly: is it needed to rebuild BEST, to package a solution, to resume a running job, or as evidence that exists nowhere else? If none, it goes.
3. Take `mkdir $ZAIC/outputs/handoff/disk-cleanup.lockdir`, delete, release. Candidates measured by the reviewer on 12/11 (verify each before deleting):
   - **Triple copy of the baked a035 weights:** `outputs/release/v21-a035-best` (10 G, keep this one), `work/v21/p5-baked` (8.5 G, delete after sha match with the kept copy), `kaggle/jobs/v21-a035-best-cuda20-01` (10 G staging, delete; the Kaggle dataset exists).
   - `models/v10-d-main-download` (8.5 G), `models/qwen3.5-4b-4bit` (2.9 G), `models/v10-d-main-4bit` (2.3 G): Mac-MLX era. Delete if the kept baked a035 copy passes its hash check and the main200 export exists on Kaggle (record the slug in the tombstone).
   - `outputs/handoff/v17` (12 G) and `outputs/handoff/v18` (1.8 G): keep JSON/MD/JSONL state under 5 MiB each, delete large payloads (bundles, traces copies, model fragments).
   - `outputs/kaggle/k5-asr-*`, `v7-b-asr2-s5-01`, `v13-eng-*`, `v181-*`, `v182-*`, `v6-ft-*`, `v8-r-main-merge-*` (old collected outputs, ~4 G): delete payloads, keep small reports. **Keep** `outputs/kaggle/v7-b-asr2-epoch-01` (provenance of ASR2).
   - `outputs/v13-eng` (1.5 G), `outputs/cleanup` (0.5 G), `outputs/model-research` (2 G; keep Zipformer only while A still needs it), old `outputs/v11-*`, `outputs/p4-*`.
   - Docker: remove images and build cache tagged for LifeMate/ZAIC that are not the current safety image; never run a global `docker system prune`, never touch other projects' images.
   - Session A owns `kaggle/jobs/*` staging (except the a035 one above) and `work/v20`, `work/v21/*public*`: do not delete those; remind A through `B-NOW.md` if they are large.
4. **Never delete:** `~/Downloads/train+public_test`; `models/v7-b-asr2-8bit-01`, `models/v7-b-asr2-fp16-01`, `models/hf-qwen3-asr-original`; one complete copy of the a035 package; `outputs/release/pipeline-03`; `outputs/submissions/`, `outputs/public/`; `outputs/handoff/v20`, `outputs/handoff/v22`, `kaggle-claims.json`; collected `outputs/kaggle/v21-*`, `v22*`; `research/`; `.worktrees/train`; credentials; anything modified in the last 2 hours; **anything outside this repo** (the other three projects, their Docker images, `~/.codex`, `~/Library`).
5. For each deletion > 1 GiB leave `<path>.DELETED.json` (what, size, sha256 of the main files, how to recover).
6. Report to the user in one message: free space before/after, what was deleted, and the read-only list of the largest non-project directories (so the user can decide about them). If the 110 GiB target cannot be reached inside this project, say exactly how many GiB are missing; do not delete outside the project.
7. Keep new ASR checkpoints and LLM weights **on Kaggle**; download to the Mac only what the Docker build needs, right before the build, and delete the previous candidate's weights first.

---

## 2. What the audit found (facts; do not re-derive)

1. **ASR is the largest single loss in the pipeline.** Same LLM (I22), same 152 samples: gold text 53.12, audio 35.75, a gap of **17.4 points**. On the newest checkpoint (C2-c960, A152 44.99) only 15 of 152 transcripts are exact. Typical errors of ASR2: "yên Nhật" → "email", "Kevin Park" → "viên bắp", "Dì Hạnh" → "Dị hẹn", "xăng ti mét" → "xăng tím", "quá rồi thì cài báo" → "vé rồi thì khai báo". Public transcripts are often unusable ("Nếu máy mới thì dời chạy vụ sau máy mổ hai tiếng").
2. **The audio is clean** (noise floor ≈ −65 dB, peak 0.4, 16 kHz). The speech is colloquial, fast, with regional wording ("nghen", "hổng", "dùm") and foreign names. This is a domain-adaptation problem, not a noise problem.
3. **ASR2 was never really adapted.** It is Qwen3-ASR-0.6B with a **rank-8 LoRA on decoder projections only** (two short epochs; "ASR3" stopped after 200 updates). The acoustic encoder never saw our audio. CER on the held-out 534-clip panel: base 20.7% → ASR2 12.9%. Zero-shot screens: Zipformer-30M 12.2%, PhoWhisper-medium 17.0%, Whisper-large-v3-turbo 20.1%, PhoWhisper-small 20.7%. **No model with an adapted encoder and no large Whisper-class model has ever been fine-tuned on our 6.8 h of in-domain audio.** That is your main job.
4. **Parameter budget.** Rule: LLM < 5B, total < 6B. The LLM is Qwen3-4B-Instruct-2507: 4,022,468,096 parameters (the project's tensor counter reports 4,411,424,256 when the tied output head is counted separately). ASR2 is 782,426,112. A Whisper-large-class ASR (≈ 1.54B) fits under 6B with either way of counting, but the margin with the conservative count is small: **verify with `scripts/count_model_tensors.py` before promoting, and require total < 6.0B with the conservative count.**
5. **Models must be released before 26/10/2026** with a suitable licence, inference offline. PhoWhisper (2023, BSD-3-Clause) and Whisper large-v3 (2023, Apache-2.0) / large-v3-turbo (2024, MIT) qualify; record release date, licence and revision for whatever you use.
6. **The grader is one NVIDIA A30** (Xeon Gold 6442Y 16 cores, 64 GB RAM), limit 30 s per sample including ASR of the final clip and all history clips (mean 3.3 clips per sample). T4 is about 2.5× slower than A30. Output file `result/submission.jsonl` with `id`, `tool_calls`, `state_hash`.
7. **Noisy-transcript training works, and needs realistic noise.** Training the LLM on clean + ASR-transcribed copies of the gold data cut empty public outputs from 88 to 38 of 634 and gave the best public score so far (33.38). An ASR fine-tuned on all train clips produces transcripts of those clips that are too clean; session A therefore needs **cross-fitted** transcripts (each clip transcribed by a model that did not train on it). Only you can produce them.
8. Timeline facts: Docker freeze 16/11 23:59; private data 20/11; results 23/11. No solution has ever been uploaded by this team. The user was unsure on 10/11 whether the solution portal was open and whether an official Docker guideline exists beyond the portal's "Submission Guidance" tab.

---

## 3. Rules

- **Autonomy and no-stop.** You decide launches, accounts, fixes and retries (≤ 3 diagnosed attempts per job). The user pre-approved everything in this file. Ask the user only for: the official Docker guideline / portal status (step B6.1), uploading the solution, spending money, sharing outside the competition group, a rule question, a safety block. A report is not the end of a turn; if nothing is runnable, `sleep` ≤ 8 minutes and re-check. Collect and score finished jobs within 30 minutes. No helpers/subagents, no new research memos, no gates other than those written here.
- **Ceremony budget.** Targeted tests for code you changed on every commit; full suite + Ruff once before the first ASR launch, once before each Docker build. One RESULTS line per measurement: `{session:"B", time, model, recipe, epoch, metric, value, clips, job}`.
- **Safety:** Kaggle resources private, shared only with the "Zalo AI Challenge 2026" group. **Public and private test audio is never used for training or for pseudo-labels** (competition rule); public audio is for inference only. Never commit data, audio, weights, predictions, secrets, account identities or absolute paths. Never cancel jobs you did not start. No merge to main, no force-push, no portal or Drive upload (the user uploads).

---

## 4. The work, step by step

Each step has a **DONE file** in `$ZAIC/outputs/handoff/v22/`. A step with its DONE file is never repeated. After B1, steps B2 (ASR) and B6 (packaging) run in parallel: ASR jobs run on Kaggle while you do packaging on CPU.

### B0. Worktree, bus, state (≤ 20 min) → DONE `B0.done`
§R item 2–3. First message: "[B] v22 đang chạy: dọn bộ nhớ, rồi fine-tune ASR ngay".

### B1. Disk step (§1) → DONE: section `## B <timestamp>` in `DISK.md` and the user message of §1.6

### B2. ASR fine-tuning screen (start immediately after B1; ≤ 20 GPU-h in total) → DONE `B2.done` + `asr-screen.md`

**Data.** Build one manifest of all 5,036 train clips with their transcripts (`audio_text`, text kept exactly as written: the model must learn the dataset's own spelling of numbers, units and names). Split by **source sample**: `ASR_DEV` = the 534 clips of the A152 sources (the existing held-out panel; never trained on in this step); `ASR_TRAIN` = the other 4,502 clips.

**Candidates** (one process per GPU, two per notebook; launch all as soon as a 10-minute smoke of the script passes):

| Id | Model | Recipe |
|---|---|---|
| W-PL | `vinai/PhoWhisper-large` | Full fine-tune (encoder + decoder), FP16 autocast, LR 1e-5, warmup 10%, linear decay, effective batch 16, **8 epochs**, SpecAugment (time masking on), speed perturbation ×{0.9, 1.0, 1.1}, language `vi`, task transcribe, no timestamps; evaluate `ASR_DEV` after every epoch; keep the best-CER checkpoint |
| W-L3 | `openai/whisper-large-v3` | same |
| W-PM | `vinai/PhoWhisper-medium` | same, LR 2e-5 (smaller, faster fallback) |
| W-T | `openai/whisper-large-v3-turbo` | same, LR 2e-5 |
| Q-X | `Qwen/Qwen3-ASR-0.6B` from the ASR2 checkpoint | LoRA rank 64 on **encoder and decoder** attention + MLP projections (or full fine-tune if it fits in 15 GB), LR 1e-4 (LoRA) / 1e-5 (full), 8 epochs, same augmentation. Keeps the current package almost unchanged. |

If gradient checkpointing or batch 4 × accumulation 4 is needed for memory on a T4, use it. If a candidate cannot be loaded or trained after 3 diagnosed attempts, drop it with one RESULTS line and go on.

**Metrics on `ASR_DEV`** (existing normalisation of `asr_eval.py`): CER, plus the existing slot audit (name slots lost of 26, number slots lost of 17), plus decode seconds per clip on T4 with greedy or beam-2 decoding (batch all clips of a sample together).

**Verdict rule (write `asr-screen.md` with one table row per candidate and epoch):**
- A candidate **passes** if CER ≤ 9.0% (ASR2: 12.9%), or CER ≤ 11.0% with name-slot losses ≤ 5 of 26 (ASR2: 9).
- Rank passing candidates by CER; tie within 0.5 → fewer slot losses → faster.
- If nobody passes: take the best candidate, run 8 more epochs at half LR once. If still nobody passes, write `B2.done` with verdict `KEEP_ASR2` and go to B4 with ASR2's own recipe (so A still gets cross-fitted transcripts).

### B3. Does the better ASR raise the task score? (≤ 3 GPU-h) → DONE `B3.done`
For the best passing candidate (and the second-best if within 1.0 CER): one **A152 audio** run with the LLM named in `A2B.json` → `provisional_llm` (if A has not written it yet, use the v21 C2-c960 checkpoint), **watchdog 50 s** (A30-equivalent; also report the score with samples over 30 s zeroed). Run the same LLM with ASR2 on the other GPU of the same notebook as the paired control. Check parameter totals with `count_model_tensors.py` and mean ASR seconds per sample.

**Promote** the candidate if: paired A152 gain ≥ **+2.0** points, conservative total parameters < 6.0B, and mean ASR time per sample on T4 ≤ 5 s. Then write `B2A.json` → `asr_for_eval` = `{name, kaggle_slug, revision, licence, release_date, params, cer, a152_gain}` and tell the user and A in one line each. If the gain is below +2.0, record the numbers, keep ASR2 as `asr_for_eval`, and continue with B4 using ASR2's recipe.

### B4. Cross-fitted transcripts for session A (≤ 10 GPU-h) → DONE `B4.done`
With the promoted recipe (or the ASR2 recipe if nothing was promoted), fixed number of epochs = the best epoch found in B2:
1. Split all 1,545 sources into two folds by `sha1(source_id) mod 2`. Train fold model M0 on the clips of fold 1, M1 on the clips of fold 0 (both GPUs of one notebook).
2. Transcribe every train clip with the model that did **not** see it (same decoding settings as inference). Write `outputs/handoff/v22/asr-crossfit-transcripts.jsonl` (`clip`, `source_id`, `turn`, `text`, `fold`), all 5,036 clips, and report its CER against the references (it should be close to the B2 `ASR_DEV` CER; if it is less than half of it, something leaked: stop and fix).
3. Set `B2A.json` → `crossfit_transcripts` = `{status: "READY", path, asr_name, cer, time}`. **Target: before Sat 14/11 06:00 VN** so that A's wave 1 uses it. If later, still deliver it; A uses it in wave 2.

### B5. Final ASR on all clips (≤ 4 GPU-h) → DONE `B5.done`
Only if an ASR was promoted in B3: train the promoted recipe on **all 5,036 clips** for the same number of epochs. Sanity checks: CER on `ASR_DEV` is now lower than in B2 (it has seen those clips); 20 public clips give non-empty Vietnamese text; decode time unchanged. Export a merged, inference-ready FP16 model as a private Kaggle dataset; set `B2A.json` → `asr_final` (slug, sha256). This is the ASR that ships. `asr_for_eval` stays the B2 held-out model for A's dev measurements; A's public runs switch to `asr_final`.

### B6. Solution packaging (CPU work from Friday morning, in parallel with ASR jobs) → DONE `B6.done`
1. **Official format.** Look for the organisers' Docker/submission guideline in `docs/` and in `outputs/release/pipeline-03/SUBMIT.md`. Ask the user **once**, in one Vietnamese message: is the solution-submission portal open now; is there a newer official Docker guideline (ask them to drop the file or screenshots into the project); and remind them they have 2 solution submissions, the last counts. Do not wait for the answer: build to the known format (entrypoint reads `LIFEMATE_DATA_ROOT`, writes `result/submission.jsonl`, offline, linux/amd64, one A30).
2. **Entrypoint for the new stack:** Qwen3-4B-Instruct-2507 merged checkpoint + I10 cache inference + controller (start from `prepare_v21_release.py` / `v21_release.py`, which already passed a 20/20 CUDA parity check for I22) + pluggable ASR (ASR2 or the Whisper-class model). Requirements:
   - real hard watchdog 30 s per sample (spawn + kill), internal budget 27 s, never lose executed calls on timeout, `state_hash` always from the environment;
   - ASR of all clips of a sample in one batch; model load outside the per-sample clock exactly as the organisers' guideline defines it (if unknown, assume the clock starts at sample dispatch);
   - no network, no reading of `*_environment/` files by the agent, one ToolEnv per sample, context ≤ 16,384 tokens;
   - a `--limit N` option for smoke tests and a resume-safe output writer (a crash never corrupts completed lines).
3. **Parity:** on Kaggle T4, run the offline package on 20 fixed public IDs and compare with A's evaluation runner on the same checkpoint and ASR: predictions must match exactly, or each difference must be explained by a timeout prefix. ≤ 1 GPU-h per check.

### B7. Solution #1: safety upload (build Sat night; user uploads Sunday) → DONE `B7.done`
1. At **Sat 14/11 20:00 VN** read `A2B.json` → `solution1_llm` (A writes the best-public checkpoint known then). ASR = `asr_final` if B5 is done and B3 promoted it, else ASR2. If `solution1_llm` is missing at 21:00, package the checkpoint with the best public score in `PUBLIC.md`; if that is a035, use the existing `outputs/release/v21-a035-best`.
2. Disk check (§1): ≥ 95 GiB free before the build. Download weights, build the full image for linux/amd64, `docker save` to one tar, delete intermediate layers and the downloaded weights after the tar is verified.
3. Smoke inside the container on the Mac (CPU, `--network none`): 3 public samples structural pass (it will be slow; raise the watchdog only for this CPU smoke and say so). GPU truth = the B6.3 parity run of the same package files on Kaggle.
4. Write `outputs/release/v22-solution1/SUBMIT.md`: tar path, size, MD5 and SHA256, exact upload steps per the organisers' guideline, the model/ASR names, parameter totals, the public score of this model, and the description text in Vietnamese and English.
5. Tell the user: "[B] Solution #1 sẵn sàng: <path>, <size> GiB, MD5 …; bạn upload trong Chủ nhật 15/11". **Target: tar ready by Sun 15/11 10:00 VN.**

### B8. Solution #2: final (Mon 16/11) → DONE `B8.done`
1. When `A2B.json` → `final_llm` appears (Sun 22:00, latest Mon 09:00): if it is the same checkpoint and ASR as Solution #1, do **not** rebuild; tell the user Solution #1 is final. Otherwise delete Solution #1's local weights (keep its tar until the user confirms the new upload), rebuild with `final_llm` + final ASR, repeat B6.3 parity and B7.3 smoke, write `outputs/release/v22-solution2/SUBMIT.md`.
2. **Hard times (VN):** tar + SUBMIT.md ready by **Mon 16/11 14:00**; the user must start the upload by **16:00**; nothing is rebuilt after 18:00. If the final package fails parity or smoke and cannot be fixed by 14:00, tell the user to keep Solution #1 as the final submission.
3. After the user confirms the upload: record checksum and time in `B-NOW.md`, delete local weights and old tars (keep the submitted tar until 24/11), final disk report.

### B9. Stretch, only if B2–B7 are on schedule and promoted CER is still > 6% → DONE `B9.done` or `B9.skipped`
Second-opinion transcript: a small independent ASR (≤ 100M parameters, released before 26/10/2026, permissive licence; check the parameter total again) whose transcript is appended to the user turn as an alternative hypothesis. This needs A to train with two-hypothesis user turns, so propose it to A through `B2A.json` → `second_asr_proposal` with measured CER and oracle-combination CER on `ASR_DEV` (how often at least one of the two transcripts has each name/number slot right). A decides for wave 2. Do not start this before B7.4.

---

## 5. Calendar (VN time). A missed line = one Vietnamese line to the user, then keep working.

| Time | Must be true |
|---|---|
| First start + 2 h | Disk step done (≥ 110 GiB free or the exact shortfall reported); ASR manifest built; ASR script smoke passed |
| First start + 4 h | All five ASR candidates training |
| First start + 12 h (latest Fri 13/11 18:00) | `asr-screen.md` complete; verdict written |
| Fri 13/11 22:00 | B3 A152 paired result; promotion decision in `B2A.json` |
| Fri 13/11 22:00 | B6 entrypoint for the Qwen3-2507 stack passes CPU tests |
| Sat 14/11 06:00 | Cross-fitted transcripts READY for A |
| Sat 14/11 12:00 | `asr_final` exported; B6.3 parity pass for the provisional model |
| Sun 15/11 10:00 | Solution #1 tar + SUBMIT.md handed to the user |
| Mon 16/11 14:00 | Solution #2 tar + SUBMIT.md handed to the user (or "keep Solution #1") |
| Mon 16/11 23:59 | Official freeze. Work is complete when the user confirms the upload and B8.3 is done. |

## 6. Reporting to the user (Vietnamese, ≤ 8 lines, prefix `[B]`)

Send a message only for: the disk report; the ASR screen verdict (table of CER per candidate); the B3 promotion decision; the one-time Docker guideline question; a solution tar ready (path, size, checksums); a missed calendar line; a blocker that needs the user. Then keep working in the same turn.
