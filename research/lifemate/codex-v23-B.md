# LifeMate v23-B: ASR, cross-fit transcripts, disk (lane B of 3)

> **Đã gộp v23.1–v23.4 (Sat 14/11/2026 00:45 VN).** This main file now contains every still-valid line of the addenda v23.1, v23.2, v23.3 and v23.4; **do not read those addenda any more**. Every future change is edited into this main file.

Written by the reviewer on **Fri 13/11/2026 19:30 VN** after the user stopped all three Codex sessions. This file **replaces every earlier B prompt** (`codex-v22-B.md`, v22.3-B, v22.4, v22.5, v22.6-AB are history; what is still valid is restated here). You may be a **new Codex session with no history**: §0 is your onboarding. The user re-pastes this same file (or "read research/lifemate/codex-v23-B.md and follow it") after every restart; §R tells you where to continue.

**Lanes.** A = LLM training, evaluation, public files of LLM checkpoints, `PUBLIC.md`. **B (you) = the shipping ASR (`asr_final`), ASR training, cross-fit transcripts for A, ASR jobs requested by C, Mac disk.** C = ASR error analysis and ASR fix proposals (CPU first). Nobody touches another lane's files, jobs or accounts.

Work in worktree `~/Documents/ChatGPT/zaic/.worktrees/ship` (branch `codex/lifemate-v22-ship`; symlinks `outputs`, `models`, `.venv` to the main repo). Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[B]`.**

## ★ Current state (Sat 14/11 09:30 VN; overrides §0.3 and every older line where they differ)
- **BEST public 49.68** = F5-c1646 α1 + W-PM e4 (A's file). `asr_final` = **W-PL all5036 e4** (C2-c1178 public 49.06, +1.52 over W-PL e4). A is running F5-c1646 + W-PL all on acc3/acc4 for today's single portal slot.
- **Portal budget (user):** 1 upload left Sat 14/11, 11 in total until 16/11; A ranks every slot. B never asks for a slot for a file that only repeats a measured comparison.
- **B4** (`v23b-asr-all-wpm-01`, W-PM 4+2 epochs on all clips) RUNNING on acc19, expected end ~13:06. Its public file must use the **BEST LLM checkpoint (F5-c1646 α1)**, not C2-c1178, so its score compares directly with today's F5 + W-PL all and can become the new BEST in one slot. Run it on acc20 (free since B8 was collected); write the row in `PUBLIC.md`.
- **No idle accounts (user rule):** acc18 was released to C at 07:54 but C has pushed no job; C's queue in `C2B.json` is closed. An account released to C with no C job pushed within 1 h is yours again: mark it `RECLAIMED` in `B2C.json` and use it now: a ≤ 2 GPU-h pilot of the next ASR idea (e.g. W-PL all + 2 epochs at half LR, or B9 if its licence clears), or lend it to A in `B2A.json → released_to_A` if B has nothing runnable. acc20 runs B4's public file; until B4 ends it may run a ≤ 2 h pilot. Never leave acc18/acc20 idle ≥ 1 h.
- **Fix the W-PL all T4 CUDA OOM (3 samples in B8's public run) now:** reproduce on those 3 retained inputs, fix in the ASR inference path (e.g. chunk/limit batch or long audio, free cache between clips), keep transcripts identical on all other samples (byte-compare a 20-sample parity set), targeted tests + Ruff, commit, then use the fix in every later public run. Record `oom_fixed` in `B2A.json`.
- **Measure latency and confirm the 50 s watchdog:** from the retained traces of the latest public runs, write per-sample total time (ASR + LLM + tools) with p50/p95/max and the count over 30 s and over 50 s to `v23B-latency.json`; on the next public run record the same for the new file. If any sample is over 50 s, or if the official limit is found to be 30 s, say so in one `[B]` line. Measurement only: no packaging, no solution build.
- **Free self-check for ASR changes:** with the LLM unchanged, fewer empty call lists has meant higher public every time (C2: 100/65/60/59/55 empty → 35.50/45.98/47.06/47.54/49.06). Report the empty count with every ASR public file; ask A for a slot only when the ASR change answers an open question (11 portal uploads left in total, 1 today).
- Pilot-first rule (§7) still applies to every new experiment. No packaging.

## Basis of this prompt (read once)

**Kept from the v22 plan** (`codex-v22-B-asr-ship.md`): B owns the ASR and the disk; ASR_DEV = 534 held-out clips of the A152 sources is the ASR gate; cross-fitted (source-disjoint, 2-fold) transcripts so A trains on realistic noise; final ASR trained on all clips (old step B5); parameter and licence checks; no test audio in training; Kaggle private + group-shared.

**Changed, with the measured reason:**
| Change | Why (numbers from the Mac) |
|---|---|
| **Public decides the shipping ASR** (not "+2.0 on A152") | W-PM: A152 +1.47 but public **+10.48** (35.50 → 45.98) |
| `asr_final` = **W-PM epoch 4** | the 45.98 file; dev CER 6.63 % vs ASR2 12.9 % |
| W-PM cross-fit (uncapped) replaces ASR2 cross-fit as A's noise source | A's ship arms train on Zipformer/ASR2 noise (CER 12–13 %) but ship with W-PM (6.6 %) |
| New public candidate **W-PM epoch 6** | continuation reached dev CER **6.02 %** (≥ 0.3 below 6.63, the v22.4 trigger) |
| **No packaging** (old B6–B8 frozen) | user rule: one solution test per day, packaging only on a separate explicit instruction. Solution #1 (C2-c1178 + ASR2, 13.27 GiB tar) stays sealed and untouched |

**User proposals:** regenerate the noisy text with W-PM **as soon as possible, no time cap**: applied (B1 is top priority, use extra accounts if it is faster). No packaging: applied fully. Lane C: applied; you are C's GPU executor and the only lane that can adopt a C fix. No idle lane: applied (§1). Target 90: kept; ASR is the largest measured lever, so B keeps pushing ASR quality measured on public.

> ## ⛔ NO PACKAGING
> No Solution #2, no Docker build, no image, no tar, no release snapshot, no "packaging preparation" of any kind until the user gives a **separate, explicit packaging instruction** (it will come as its own prompt). Do not delete or modify Solution #1 files (`outputs/release/v22-solution1/`). The `solution2` entry in `B2A.json` may stay as a note. The user tests **only one solution per day** and only the last solution counts.

---

## R. Resume (every start, every restart, after every autocompact)

1. Save this file verbatim as `research/lifemate/codex-v23-B.md` in the main repo (overwrite any older copy); add one line to `outputs/handoff/v22/B-NOW.md`: "v23-B (merged v23.1–v23.4) active, replaces v22* and all v23 addenda".
2. Read in this order, nothing else: this file → `outputs/handoff/v22/B-NOW.md` → `B2A.json` → `A-NOW.md` / `A2B.json` (only `solution1_llm`, `final_llm`) → `C2B.json` (if it exists) → your open claims (`session: "V22B"` or `"V23B"`) in `outputs/handoff/kaggle-claims.json` → last 15 lines of `RESULTS.jsonl`.
3. Check every open claim on Kaggle, collect what finished, then continue with the **first step in §3 whose DONE file is missing** (`outputs/handoff/v22/v23B-<step>.done`). Never redo a step with its DONE file. Do not re-audit, do not re-check the 45.98 leakage (done, clean).
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/B-NOW.md and research/lifemate/codex-v23-B.md §R, then continue". Pause any other schedule.

---

## 0. Onboarding (facts; do not re-derive)

### 0.1 Competition
Zalo AI Challenge 2026, LifeMate: Vietnamese voice requests → tool calls; a sample scores only if the final app state matches, so one wrong name, digit or keyword usually zeroes it. Final ranking = private test (20–23/11). Docker frozen **Mon 16/11 23:59 VN**. Limits: total system < 6B params (LLM < 5B), models released before 26/10/2026 with a suitable licence, offline, one A30, **30 s per sample including ASR of all clips** (≈ 3.3 clips/sample). T4 ≈ 2.5× slower than A30. **No public/private audio, transcripts or labels in training, ever.**

### 0.2 Where things are
| What | Where |
|---|---|
| Data | `~/Downloads/train+public_test` (`LIFEMATE_DATA_ROOT`). ASR manifests: `outputs/handoff/v22/asr-data/asr_train.jsonl` (4,502 clips), `asr_dev.jsonl` (534 = ASR_DEV), `clips.jsonl` (all 5,036) |
| Bus | `outputs/handoff/v22/`: `B-NOW.md` (yours, ≤ 14 lines, overwrite, write before you act), `B2A.json` (you → A), `A2B.json`, `B2C.json` (you → C), `C2B.json` (C → you), `RESULTS.jsonl` (append, `session:"B"`), `PUBLIC.md` (A's; you append only rows for your own ASR public files), `DISK.md` |
| Kaggle | `kaggle/accounts.local.json` → `~/.kaggle-accN`; claim lock + `kaggle-claims.json`, new claims `"session": "V23B"`; helpers `scripts/kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`; your ASR code `scripts/v22_asr_*.py`; public runner as used for `v22b-c1178-wpm-public-p{0,1}-01` |
| Receipts | `asr-final-wpm-epoch4.json`, `asr-screen.md`, `asr-crossfit-transcripts.jsonl` (ASR2, legacy), `training-reproduction-B-wpm-epoch4/` |

### 0.3 State at Fri 13/11 19:30 VN
- **BEST public 45.98** = LLM C2-c1178 α1 + **W-PM epoch 4** (PhoWhisper-medium full FT, Adafactor LR 2e-5, eff. batch 16, 4 epochs on ASR_TRAIN; 763,857,920 params; BSD-3; file `outputs/public/v22-c2-c1178-alpha1-wpm-public.jsonl`, 65 empty, 0 timeouts). `asr_final` = `asr_for_eval` = this export.
- ASR_DEV CER: ASR2 12.9 %; W-PM e4 6.63 %, e5 6.57 %, **e6 6.02 %** (continuation `v22b-asr-wpm-continue-01`, fresh optimizer, LR 1e-5, collected, exact state saved); W-PL e2 7.17 % (continuation `v22b-asr-wpl-continue-01` RUNNING on **acc18**, ETA Sat 03:23).
- **W-PM cross-fit** `v22b-asr-crossfit-wpm-01` RUNNING on **acc20** (2 source-disjoint folds, init = original PhoWhisper-medium, 4 epochs; at 19:12 fold0 epoch 3, fold1 epoch 4).
- acc17 and acc19 were released to A until 06:30. acc19 is idle: **take it back now for B2** (update `released_to_A`, note it in B-NOW). acc13 is excluded by the user: never use it.
- From Sat 07:00 (quota reset, > 500 GPU-h): B pool = **acc18, acc19, acc20**.
- Disk: 290 GiB free; no cleanup needed unless < 80 GiB.
- Kiem-chung of 45.98 (45 samples read by the reviewer): W-PM beats ASR2 on many words but is **worse** on some names, numbers and short keywords ("đi Vinh" → "David", "tuyến 34" → "Ba Tư", "mã OTP" → "mão tay pay", "chống trộm" → "chống chọn", dropped "tháng"), plus 4 empty outputs where ASR2 heard more. Lane C works on this; you only execute and adopt.

---

## 1. Rules

- **Autonomy, no stopping.** You decide launches, accounts, retries (≤ 3 diagnosed attempts per job); the user pre-approved everything here. Ask the user only for: uploading a public file and reporting its score, money, sharing outside the group, a rule question, a safety block. A message is never the end of a turn. **"Waiting" is not a valid state while a B account has ≥ 3 GPU-h and a step of §3 is runnable.** If nothing is runnable, sleep ≤ 15 min and re-check. Collect finished jobs within 30 min.
- **Adoption rule for any ASR change** (new checkpoint, C fix, decode setting): one public file with **the same LLM C2-c1178 α1**, same inference code, only the ASR changed. New `asr_final` if public ≥ **45.98 + 0.3** (or ≥ current best + 0.3 once a better ASR exists). ASR_DEV is only the gate for spending a public run: CER not worse **and** no rise in empty outputs.
- Parameter check before any public run of a new ASR: conservative total with the LLM (4,411,424,256) must stay **< 6.0B** (`scripts/count_model_tensors.py`). W-PM (0.76B) and W-PL (≈ 1.54B) both fit alone; W-PL + a second ASR does not.
- Latency: mean ASR seconds per sample on T4 recorded with every candidate; must leave the A30 inside 30 s with the LLM (W-PM ≈ 1.9 s/sample on T4 today).
- One RESULTS line per measurement `{session:"B", time, model, checkpoint, recipe, epoch, metric, value, clips, job}`.
- Safety: train/test separation (only train audio + train text, never public audio, transcripts, user listening notes or corrections); Kaggle private + group; never commit data, audio, weights, predictions, secrets, account ids, absolute paths; never cancel another lane's job; no merge to main, no force-push, no portal upload.

---

## 2. Account plan
| Period | B uses | Notes |
|---|---|---|
| Now → Sat 06:30 | acc20 (cross-fit), acc18 (W-PL), **acc19** (taken back, B2) | more accounts only if `released_to_A` still lists them unused and it speeds up B1 |
| From Sat 07:05 | acc18, acc19, acc20 | after B4 starts, write **1** account (or the free GPU-hours of one) to `B2C.json → released_to_C` if any B account is idle ≥ 3 h; else run C's requests yourself |

---

## 3. The work, in order (DONE files in `outputs/handoff/v22/`)

### B1. W-PM cross-fit transcripts → READY (top priority, no time cap) → `v23B-B1.done`
1. Collect `v22b-asr-crossfit-wpm-01` the moment it ends (fixed epoch 4, no fold selection).
2. Each clip transcribed by the fold model that did not see its source. Write `outputs/handoff/v22/asr-crossfit-wpm-transcripts.jsonl` (`clip`, `source_id`, `turn`, `text`, `fold`), all **5,036** clips, + receipt (fold CERs, overall CER, empty count, decode settings, job, sha256).
3. Leak check: overall CER must be close to W-PM ASR_DEV CER (≈ 6–9 % expected for a half-data model); **if it is below half of that, stop and find the leak**.
4. `B2A.json → crossfit_transcripts_wpm` = `{status:"READY", path, cer, empty, time}`; one line in B-NOW for A; one line to the user: "[B] noisy W-PM xong: 5,036 clip, CER x %, rỗng y".
5. If a fold job fails: diagnose, relaunch immediately (more accounts allowed), up to 3 attempts.

### B2. Public file C2-c1178 α1 + W-PM epoch 6 (tonight, acc19) → `v23B-B2.done`
Same inference path as the 45.98 file, only the ASR changes (export e6 as an inference-ready private dataset first, record sha256). p0+p1 shards (both GPUs of acc19, or p1 on the first free B/released account), 50 s watchdog. Validate with the kit; row in `PUBLIC.md`; one line to the user: path, empty count vs 65, "cùng LLM với 45.98, chỉ đổi ASR sang W-PM epoch 6 (CER 6.02 %)". If its public ≥ 46.28 → `asr_final` = e6 (and `asr_for_eval` = e6) in B2A; tell A in B-NOW.

### B3. W-PL continuation → `v23B-B3.done` (W-PL e4 collected, dev CER 5.52 %; its public file is RUNNING on acc20, see §6; the CER-gap rule below is superseded: the public file decides)
Collect; record CER per epoch. If its best dev CER ≤ (best W-PM dev CER − 0.3) **and** the parameter check passes: one public file C2-c1178 + that W-PL (Sat, first free B account), adoption rule §1. Otherwise record and close W-PL.

### B4. Final W-PM on all 5,036 clips (start Sat 07:05, acc20 or the first free B account; acc19 has the augmented run, §6 B7) → `v23B-B4.done`
The old B5 step, now with the winning recipe: PhoWhisper-medium full FT, init the **original** PhoWhisper-medium, all 5,036 train clips (ASR_TRAIN + ASR_DEV; no public audio), the schedule that produced the best dev CER (e4 recipe for 4 epochs, then the continuation at LR 1e-5 to epoch 6 if e6 won on public; otherwise 4 epochs). Sanity: dev CER lower than before (it saw those clips), 20 public clips give non-empty Vietnamese text, decode time unchanged. Export private dataset + sha256 → `B2A.json → asr_all_candidate`. Then **one public file** with C2-c1178 + this ASR; adoption rule §1 (it cannot be judged on dev, only on public). Expected ready Sat afternoon.

### B5. C's requests (every poll, from now to Sun 18:00) → no DONE (continuous)
Read `C2B.json` at every poll; answer in `B2C.json` with paths and status.
- Already on disk → just write the path (W-PM e4 dev transcripts: `outputs/kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM/epoch-04-transcripts.jsonl`; e5/e6: `outputs/kaggle/v22b-asr-wpm-continue-01/collected/asr-screen/W-PM/`; ASR2 dev panel: `outputs/kaggle/v181-a3-acoustic-screen-02/results/asr2/transcripts.jsonl`; ASR2/W-PM cross-fit files).
- GPU requests (W-PM/ASR2 on ASR_DEV, 300 train clips, or public clips with a C flag such as decode settings, prompt biasing, n-best/log-probs): run on an idle B account; priority below B1–B4 but **never leave a C request unstarted while a B account is idle ≥ 1 h**. Every C run that touches public audio is inference only.
- Before using any C artifact (flag, dataset, word list), check `leak_check: "pass"` in its entry.
- A C fix becomes official only through the adoption rule (§1): you run or confirm its public file (C may get the LLM subset rerun from A), then write the settings into `B2A.json → asr_final.settings` and tell the user in one line.
- C dataset proposals (synthetic/targeted train audio): you decide; train only if it can finish and be public-tested before **Sun 18:00**.

### B6. Sunday close (Sun 18:00 → Mon) → `v23B-B6.done`
At Sun 18:00 freeze ASR experiments. Write `B2A.json → asr_ship` = the ASR (+ settings) with the best public score, with slug, sha256, params, licence, release date, T4 s/sample. Tell the user in one line. Then only: answer A, keep disk ≥ 80 GiB, and wait for the user's separate packaging instruction (a new prompt). No packaging before it.

---

## 4. Calendar (VN). A missed line = one Vietnamese line to the user, then keep working.
| Time | Must be true |
|---|---|
| Fri 20:00 | acc19 taken back; B2 public run launched |
| As soon as possible (expected Fri late evening) | W-PM cross-fit READY in B2A |
| Sat 06:30 | B2 file handed over; W-PL collected; best checkpoints in B2A |
| Sat 07:35 | B4 running; C request queue answered |
| Sat 18:00 | B4 public file handed over |
| Sun 18:00 | `asr_ship` written; ASR experiments frozen |

## 5. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[B]`)
Only for: W-PM cross-fit READY; a public file ready (path, empty vs 65, why); a new `asr_final`; adoption of a C fix; `asr_ship`; a missed calendar line; a blocker. Then keep working in the same turn.


---
## 6. New B work (after B1–B3)

### Order of work
1. **W-PL public file** (`v23b-c1178-wpl-public-01`, running on acc20 since 22:11): collect and hand over as soon as it ends; report empty count, slowest-sample ASR time on T4, and whether the A30 30 s limit holds (T4 time / 2.5 + LLM time).
2. B1 is READY (5,036 clips, CER 6.19 %). Lane C uses it for train-clip ASR confusions; nothing for you to do except keep the file path stable.

### B7. Augmented W-PM → `v23B-B7.done`
**Already running on acc19** (C's `scripts/c_train_augmentation.py`; e1 dev CER 8.00 %). Continue it; at each epoch end record dev CER and empties. If a checkpoint reaches dev CER ≤ 6.02 % (W-PM e6) with no rise in empties, make **one public file** with C2-c1178 α1 + that checkpoint the same night/morning. If it is adopted on public, its all-clips version replaces plain B4 (Sat 07:05 or as soon as the account frees). The intended all-clips recipe for reference: same as B4 (PhoWhisper-medium full FT from the **original** checkpoint, all 5,036 train clips, the winning schedule) **plus on-the-fly augmentation**, train clips only:
- random gain −20…+6 dB (≥ 15 % of clips quiet: −20…−12 dB), speed perturbation 0.9–1.1 (pitch kept), SpecAugment (2 time masks ≤ 40 frames, 2 freq masks ≤ 15 bins), additive noise at SNR 20–35 dB on 30 % of clips (noise from silence segments of train clips or synthetic pink/white noise; no external dataset unless its licence is clear and recorded), light reverb (RT60 0.2–0.4 s) on 15 %.
- Use C's exact recipe if `C2B.json → dataset_proposals` has one (C1b(i)); otherwise the one above.
- Sanity as B4 (20 public clips give non-empty Vietnamese text, decode time unchanged). Export private dataset + sha256 → `B2A.json → asr_aug_candidate`. **One public file** with C2-c1178 + this ASR (target Sat late evening / Sun morning).
- Purpose: the user's priority clusters (quiet speech, disfluency, regional accents) and robustness; it can only be judged on public.

### B8. W-PL on all clips (conditional) → `v23B-B8.done`
If the W-PL public file (§6 item 1) is adopted (≥ best + 0.3) **and** its A30 latency estimate fits: train W-PL on all 5,036 clips with its winning schedule (as B4 for W-PM) on the first free B account; public file before Sun 15:00. Otherwise close W-PL in one line.

### B9. Synthetic vocabulary audio (optional, only if an account is idle ≥ 6 h on Saturday) → no marker
Goal: teach the ASR the new apps' words (brands, products, stations, tickers, venue names) that no train clip contains. Input: the teammate's **accepted synthetic sentences** (`outputs/handoff/v22/synth/accepted/`, from lane C; program-generated, no test data). Steps: pick a Vietnamese TTS model with a licence that allows this use and a release date before 26/10/2026 (record both; if unclear, skip B9); measure TTS throughput for 10 minutes (stop if < 600 clips/hour); synthesise ≤ 3,000 short clips with ≥ 4 voices; continue the best W-PM for 1 epoch on train clips + TTS clips (TTS ≤ 20 % of the mix, plus augmentation); dev CER must not rise > 0.2 points; one public file before **Sun 15:00**. Lowest B priority; drop it the moment it threatens B4/B7/B8 or the freeze.

### Account use (from Sat 07:05)
acc18, acc19, acc20: B4 (W-PM all clips), B7 (augmented), and W-PL/B8 or C's GPU requests. An account idle ≥ 1 h with no runnable B step runs C's queue (`C2B.json`), a ≤ 2 GPU-h ASR pilot, or B9; if none is runnable, lend it to A in `B2A.json → released_to_A`. An account released to C with no C job pushed within 1 h returns to B (`B2C.json` status `RECLAIMED`). Public runs for B's ASR files may use A's eval pool only when A's `PUBLIC.md → upload next` list has a free slot; ask in `B2A.json → eval_request`.

### Calendar additions (VN)
| Time | Must be true |
|---|---|
| Sat 00:30 | W-PL public file handed over |
| Sat 07:35 | B4 running; B7 checkpoint public file launched if it passed dev |
| Sun 10:00 | B4 and B7 public files handed over |
| Sun 15:00 | last ASR public file (B8/B9) handed over |
| Sun 18:00 | `asr_ship` written (unchanged) |


---
## 7. Pilot first (user rule, Sat 14/11 00:10)

### Quota tonight
The user says: quota left before the Sat 07:00 reset is **free to spend**. Use it **now** for pilots; no account with ≥ 1.5 GPU-h may sit idle tonight (acc13 still excluded). Pilots must end (or be collected) by **06:45** so their verdicts shape the 07:05 batch.

### Not affected
Running work keeps going without a pilot: wave-1 segment 2 of F4, D4, F3, D3, F5, F4s; public-file runs; B's W-PL public run; B1/B4 as planned (B4 = the proven W-PM recipe on all clips).

### Pilot recipe (both lanes)
- ≤ 2 GPU-h, same code path as the long run, exact-resume state saved so a passing pilot **continues as the long run** (no restart, no wasted steps).
- Write the criterion in A-NOW/B-NOW **before** launch; record the verdict as a RESULTS line `metric: "pilot_verdict"` (`pass`/`fail` + numbers).
- Measurement noise: H20 is 20 samples (one sample ≈ 5 points), so it is an alarm, never the only pass signal.

### B: pilots
| Pilot | What | Pass criterion |
|---|---|---|
| **Augmented W-PM** (running on acc19) | its next epoch end is the pilot verdict | dev CER ≤ 7.0 % at epoch 2 (from 8.00 % at epoch 1) and falling, empties on ASR_DEV not above W-PM e6; else stop it and free acc19. Public file only at dev CER ≤ 6.02 % (§6 B7) |
| **W-PL all clips** (B8) | only after the W-PL public file is adopted; 1 h smoke on all clips | finite loss, speed fits an ETA ≤ Sun 12:00 for the planned epochs, 20 train clips decode non-empty; then long run |
| **TTS vocabulary** (B9), **tonight** on an idle account | sentences from the program tasks already on disk (`outputs/handoff/v20/g2-accepted-assembly-04`, new-app rows; no test data) or C's synth rows; TTS model with a clear licence and release date < 26/10/2026; 300 clips, then ≤ 1 h continuation of W-PM e6 on train + TTS (TTS ≤ 20 %) | TTS ≥ 600 clips/h; dev CER ≤ e6 + 0.1; CER on 50 held-out TTS clips of new-app words drops ≥ 20 % relative vs e6; else close B9 |
| any new B idea | same rule: ≤ 1 epoch or ≤ 2 GPU-h | dev CER < best W-PM dev CER and no rise in empties |

### Messages
One `[A]`/`[B]` line per verdict batch (e.g. "[A] pilot: 4/7 đạt (F4w, D4i, …), 3 đóng"). Then keep working.

