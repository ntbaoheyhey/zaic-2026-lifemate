# LifeMate v23-C: ASR (voice → text) error clusters and ASR fixes (lane C of 3)

Written by the reviewer on **Fri 13/11/2026 19:40 VN**. This file **replaces `codex-v22.6-C.md`** (C never really started under it: no `outputs/handoff/v22/C/` exists). You are a **new Codex session with no history**: §0 is your onboarding. The user re-pastes this same file (or "read research/lifemate/codex-v23-C.md and follow it") after every restart; §R tells you where to continue.

**Lanes.** A = LLM training and public files of LLM checkpoints. B = the shipping ASR (`asr_final`), ASR training, cross-fit transcripts, Mac disk. **C (you) = only the speech-to-text step: find which ASR errors break tool arguments, propose and test general fixes.** The LLM, prompts, controller and tool calls are out of scope except as a downstream signal. Nobody touches another lane's files, jobs or accounts.

Work in git worktree `~/Documents/ChatGPT/zaic/.worktrees/c-asr` (branch `c-asr`, created from `codex/lifemate-autopilot`; symlink `outputs` and `.venv` to the main repo); commit only there. Your files go under `outputs/handoff/v22/C/`. Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[C]`.**

## Basis of this prompt (read once)

**From the v22 plan:** ASR is the largest measured loss (gold text 53.1 vs audio 35.8 on A152 with the old ASR); audio is clean, the errors are domain (names, numbers, colloquial and regional words, foreign words); ASR_DEV (534 held-out clips) is the ASR gate; no test data in training.

**From the real state (Mac, 19:30):** W-PM fixed most of it (public 35.50 → **45.98**), yet the reviewer's check of 45 public samples still found W-PM breaking slot words that ASR2 sometimes heard right, and 4 empty W-PM outputs. Two held-out transcript sets exist **with gold text**: W-PM on ASR_DEV (534 clips) and ASR2 cross-fit on all 5,036 train clips; W-PM cross-fit on all 5,036 clips is being produced by B (expected tonight). So the analysis can be done on gold data, at scale, without guessing.

**User proposals:** a lane that clusters ASR errors: applied as this lane. Scope voice → text only: applied. Start from ASR_DEV with gold, use public only to confirm clusters: applied (C1 before C2). CPU + accounts released by A and B: applied (A and B each release 1 after the Sat 07:00 reset). Communicate via C2A/C2B, A and B read them every 15-minute poll: applied. **Adjusted:** C does not train or change the shipping ASR itself; B adopts a C fix only if it beats 45.98 + 0.3 on public with the same LLM, because ASR_DEV and A152 have both mispredicted public before (A152 said +1.5 for an ASR that gave +10.5). No packaging: applied.

> ## ⛔ Hard rules
> 1. **No public labels in training (competition rule, zero tolerance).** Public audio and any transcript of it are used only to learn which error types exist and how often, and to measure public scores. Never build training data, lexicon, hotword list, correction table or synthetic sentence from public audio, public transcripts, user listening notes or any correction of a public sample. No public id or public-only string in code. Allowed: train audio + train text; text generated from train or from the **tool specs/catalog of the apps as the agent sees them at runtime** (including the 11 public-only apps, their spec is input, not a label); values known at runtime for the same sample (history turns, assistant replies, tool results, spec enums); synthetic audio of such allowed text.
> 2. Public-derived notes live only in `outputs/handoff/v22/C/analysis-public/`. Write `C/LEAK-GUARD.md` stating this and add `scripts/c_check_no_public_leak.py` (fails if new code/data/word lists contain `public_\d+` or any 6-gram that appears in a public transcript but not in `train.jsonl` or the tool specs). Run it before every hand-off; put `leak_check: "pass"` in every hand-off entry.
> 3. **No packaging**, no Docker, no LLM changes, no training of the shipping ASR, no edits to A/B state files, scripts, `datasets.json` or jobs, never start/stop/re-pin an A or B job.
> 4. **Disk:** Mac is shared and tight. Your new files ≤ 300 MB; no audio copies, no model downloads on the Mac (models run on Kaggle); delete temp files at the end of each step.
> 5. **Anti-loop:** each step has a timebox and a deliverable. At the end of the timebox write what you have, mark DONE (add "partial" if so) and move on. Do not try new ASR model families (B screened 5; W-PM won). Do not re-check the 45.98 leakage (done, clean).

---

## R. Resume (every start, every restart, after every autocompact)

1. First start only: create the worktree and `outputs/handoff/v22/C/`; save this file verbatim as `research/lifemate/codex-v23-C.md`; create `C/C-NOW.md`; create `C2A.json` and `C2B.json` (`{"session":"C","updated":…,"gpu_requests":[],"questions":[]}`) if missing.
2. Every start: read this file → `C/C-NOW.md` → `B2C.json` and `A2C.json` (if they exist: `released_to_C`, answers) → `B2A.json` keys `asr_final`, `crossfit_transcripts_wpm` (read only) → your open claims (`session:"V23C"`).
3. Continue with the **first step in §3 without `C/DONE-<step>`**. Never redo a step with its DONE file.
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/C/C-NOW.md and research/lifemate/codex-v23-C.md §R, then continue". **No idle state:** if you are waiting on a GPU result, work on the next CPU step; if nothing is runnable, sleep ≤ 15 min and re-check.

---

## 0. Onboarding (facts; do not re-derive)

- Repo `/Users/bao/Documents/ChatGPT/zaic`. Raw data `/Users/bao/Downloads/train+public_test/`: `train/train.jsonl` (1,545 labelled samples with gold tool calls); `public_test/audio/<id>/`: `<id>.wav` = current turn, `<id>_u1.wav`, `_u2.wav`… = history turns (634 samples, 1,933 clips).
- **BEST public 45.98** = LLM C2-c1178 α1 + ASR **W-PM epoch 4** (PhoWhisper-medium full FT on 4,502 train clips). Same LLM + ASR2 (Qwen3-ASR-0.6B, decoder LoRA r8) = 35.50. ASR_DEV CER: ASR2 12.9 %, W-PM e4 6.63 %, W-PM e6 6.02 % (B is testing e6 on public tonight).
- Scoring: final app state must match exactly; one wrong digit, name or keyword usually zeroes the sample. **Count broken tool arguments, not CER.**
- Limits: total < 6B params with the LLM (conservative LLM count 4,411,424,256; W-PM 763,857,920; ASR2 782,426,112 → LLM + W-PM + ASR2 = 5.958B, fits by 42M; W-PL ≈ 1.54B cannot be combined with a second ASR). 30 s per sample on one A30 including ASR of ≈ 3.3 clips; T4 ≈ 2.5× slower (W-PM ≈ 1.9 s/sample on T4, ASR2 ≈ 3.3 s).
- Audio is clean (16 kHz mono, ≈ 5 s). Speech is fast, colloquial, regional (nghen, hổng, dùm, mô, ni), with foreign names and English words. 410/634 public samples use 11 apps not in train (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker): their vocabulary never appears in ASR train text.

**Files you use (read only):**
| What | Path (under `outputs/`) |
|---|---|
| ASR manifests (gold text) | `handoff/v22/asr-data/asr_dev.jsonl` (534), `asr_train.jsonl` (4,502), `clips.jsonl` (5,036) |
| W-PM e4 on ASR_DEV | `kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM/epoch-04-transcripts.jsonl` |
| W-PM e5/e6 on ASR_DEV | `kaggle/v22b-asr-wpm-continue-01/collected/asr-screen/W-PM/epoch-0{5,6}-transcripts.jsonl` |
| ASR2 on ASR_DEV | `kaggle/v181-a3-acoustic-screen-02/results/asr2/transcripts.jsonl` (check it covers the 534 clips) |
| ASR2 cross-fit, all 5,036 train clips (held-out per clip) | `handoff/v22/asr-crossfit-transcripts.jsonl` |
| W-PM cross-fit, all 5,036 (when B2A says READY) | `handoff/v22/asr-crossfit-wpm-transcripts.jsonl` |
| Public traces 45.98 (W-PM) | `kaggle/v22b-c1178-wpm-public-p{0,1}-01/collected/public.traces.jsonl` |
| Public traces 35.50 (ASR2) | `kaggle/v22a-c2-c1178-public-p{0,1}-01/collected/` |
| Reviewer's manual check of 45 public samples | `research/lifemate/kiem-chung-45.98.md` |
| ASR step of the inference pipeline | B's `scripts/v22_asr_*.py` and the public runner used by `v22b-c1178-wpm-public-p0-01` (how audio → text is called, decode settings) |

---

## 3. Steps (markers `outputs/handoff/v22/C/DONE-C1` … `DONE-C6`)

### C1. Error clusters on gold data (CPU, ≤ 2 h; extend once when W-PM cross-fit is READY) → `DONE-C1`
1. Align hypothesis vs reference (word + char) for: W-PM e4 and e6 on ASR_DEV (534), ASR2 on ASR_DEV, and the ASR2 cross-fit on all 5,036. Classify every error span: `E1` proper/foreign name · `E2` number, time, date, money, code (incl. number words vs digits) · `E3` short keyword / domain word (mã, tuyến, OTP, app or tool words) · `E4` English word or brand · `E5` regional/dialect word · `E6` deletion of a short word (tháng, không, nữa…) · `E7` insertion/hallucination · `E8` empty or truncated · `E9` spacing/punctuation only (harmless).
2. **Slot damage:** for each clip that is the current turn of a train sample, take the gold tool-call arguments from `train.jsonl` (names, numbers, devices, places, amounts, dates; normalized) and count values present in the reference but missing or changed in the hypothesis. Report per class the number of **broken tool arguments** and of **samples with ≥ 1 broken argument**.
3. **Oracle-of-two** on ASR_DEV: CER and broken arguments if a perfect chooser picked the better of W-PM e4 / ASR2 per clip, and per span (ROVER ceiling). This is the ceiling of fusion.
4. **Fit check:** W-PM e4 CER on 300 random `asr_train.jsonl` clips (trained on). If no output exists, put a request in `C2B.json` and continue. Train CER ≈ dev CER → under-fit (more epochs/data help); train ≪ dev → memorises (variety, augmentation, biasing help). One line.
5. When `crossfit_transcripts_wpm` is READY: rerun 1–3 on all 5,036 clips with W-PM cross-fit vs ASR2 cross-fit (larger, still held-out) and update the tables.
Deliverable `C/c1-dev-errors.md` + `c1-dev-errors.jsonl`.

### C1b. Audio preprocessing before ASR (user proposal; CPU ≤ 1 h + one short GPU run ≤ 1 GPU-h) → `DONE-C1b`
Why: the user hears some clips as hard to understand by ear. The audio is technically clean (noise floor ≈ −65 dB), so first find out **what makes those clips hard**, then test cheap, inference-time variants.
1. **Hard-clip profile (CPU, ASR_DEV 534 clips, gold text known):** for each clip compute RMS/peak level (dBFS), leading/trailing silence, clipped-sample share, speech rate (gold characters per second of voiced audio), duration, and current vs history turn. Correlate with W-PM e4 CER and broken arguments (C1). Answer in a table: are high-error clips quiet, fast, truncated/clipped at the edges, or just dialect/names (then preprocessing will not help)? Do the same profile, without labels, for the 25 clips of `c3-nghe.md` later.
2. **Variants, one GPU run on ASR_DEV** (W-PM e4 inference, same decode settings; request in `C2B.json` or run on a `released_to_C` account): (a) none (control); (b) loudness normalize to −20 LUFS / peak −1 dBFS; (c) trim leading/trailing silence (energy VAD, keep 150 ms padding); (d) time-stretch **0.9×** with pitch kept (inside the training speed-perturbation range ×0.9–1.1); (e) light high-pass 80 Hz; (f) b + c combined; (g) **one** denoise try (e.g. spectral gating) only, since denoise usually hurts Whisper on clean audio. Record CER, broken arguments, empty outputs and T4 seconds per clip for each.
3. **Keep rule:** a variant is kept only if CER drops **≥ 0.3 points absolute** vs (a), broken arguments and empties do not rise, and the added latency per sample on A30 is small (estimate; (d) makes audio 11 % longer). It must be applied **identically at training and at inference**: if it is inference-only and W-PM was trained on raw audio, test that as is first; if a retrain of W-PM on preprocessed audio is needed, put it in `C2B.json → dataset_proposals` and B decides (only if it can be public-tested before Sun 18:00).
4. A kept variant becomes a C5 candidate (flag `audio_preproc=<variant>`), through the same dev gate and public subset splice.
5. **User priority (13/11 19:50):** fix **quiet speech, disfluent / non-linear sentences (restarts, self-corrections, filler), and regional accents** first; proper names come last (skip them if no general fix exists). Order of work, safest first:
   - **(i) Training augmentation proposal for B** (most likely to finish in time): random gain −20…+6 dB (with very quiet copies), speed 0.85–1.15, SpecAugment (time + frequency masks), light additive noise (SNR 20–35 dB) and light room reverb, applied on train clips only. Put it in `C2B.json → dataset_proposals` with the exact recipe; B decides whether its W-PM retrain can be public-tested before the deadline. Augmentation affects only training; inference stays unchanged.
   - **(ii) Cheap inference preprocessing** (steps 2–3 above): it must match what the shipped ASR saw in training or be shown harmless on ASR_DEV.
   - **(iii) Regional accents and disfluency** (no new model): measure on ASR_DEV by tagging gold clips that contain regional words (nghen, hổng, dùm, mô, ni, chi, rứa…) or restarts/self-corrections ("à không", "à mà thôi", repeated words), and report W-PM CER and broken arguments on these subsets vs the rest. Fixes come from C4 families 2 (context prompt) and 5 (targeted data: upweight train clips with these traits).
   - **(iv) Speech-enhancement model, hard time box ≤ 2 h in total, drop it if CER on ASR_DEV does not fall.** **SonicMaster** (AMAAI-Lab, arXiv 2508.03448, Aug 2025) is a text-conditioned **music** restoration and mastering model, not a speech model: try it only if the time box allows, and expect no gain. A small **speech** enhancement model is a better fit. Any model must be released before **26/10/2026** with a suitable licence, and you must record its release date, licence and **parameter count**: it counts toward the 6B limit, and LLM + W-PM leaves about 0.8B. Also measure its A30-estimated latency inside the 30 s per sample. Denoise/enhancement usually hurts Whisper on clean audio, so the keep rule in step 3 applies unchanged.
6. **Deadline: every ASR change (preprocessing, augmentation retrain, enhancement model) must be decided by Sun 15/11 18:00 VN**, when B freezes `asr_ship`. Anything that cannot be public-tested by then is dropped. Preprocessing or enhancement runs inside the 30 s sample clock, so latency is part of the gate, not an afterthought.
Deliverable `C/c1b-audio-preproc.md` (profile table, variant table, accent/disfluency subset table, augmentation proposal, enhancement verdict). Run it right after C1, before C2; while a GPU run waits, continue with C2.

### C2. Public suspects, no labels (CPU, ≤ 1.5 h) → `DONE-C2`
For all 1,933 public clips from the two trace sets: W-PM vs ASR2 text; disagreement overall and **restricted to slot tokens** (digits/number words, capitalized/Latin tokens, words from the installed apps' spec); suspicion signals (log-probs if logged, words outside train+spec vocabulary, Latin gibberish, characters per second too low for the clip length, empty); current vs history turn; new-app vs old-app sample; downstream signal only (sample empty in 45.98, calls changed 35.50 → 45.98). Tag suspected `E1`–`E8`. Deliverable `C/analysis-public/c2-clips.jsonl` + `c2-summary.md`.

### C3. Cluster table + listening sheet (CPU, ≤ 1 h) → `DONE-C3`
- `C/analysis-public/c3-clusters.md`: ≤ 12 rows: cluster (class × context) · broken-argument rate on gold data (C1) · suspected count on public · estimated public points at stake (samples × chance it zeroes the sample, state the assumption) · 3 example clip ids · one-line trait · fix family (C4). Mark clusters that are **bigger on public than on train** (likely new-app vocabulary, names).
- `C/analysis-public/c3-nghe.md`: **25 public clips** where listening decides (largest slot disagreement, empty outputs, new-app words), each with `afplay "/Users/bao/Downloads/train+public_test/public_test/audio/<id>/<file>.wav"`, W-PM and ASR2 text, suspected class, and `Nghe được: ___`. Top note: analysis only, never training data or lexicon. If the user fills it, update counts and the listened precision of each class.
→ `[C]` message: top 5 clusters (counts, points at stake), path of `c3-nghe.md`.

### C4. Ranked fix list (CPU, ≤ 1 h) → `DONE-C4`
`C/c4-fixes.md`: 3–5 fixes, ordered by the user's priority (quiet speech, disfluency, regional accents before proper names) within equal gain/cost, each with target clusters, expected public gain (C3 sizes × honest success rate), cost (CPU-h, GPU-h, A30 latency per sample, params), validation, why it is general (rule 1). Rank by gain/cost. Families (at most one of your own):
1. **Fusion W-PM + ASR2** (fits 6B by 42M; check latency): per-clip choice by confidence (avg log-prob, no-speech prob, agreement), slot-token ROVER, or ASR2 only as fallback when W-PM is empty/very short. Ceiling = C1.3.
2. **Contextual biasing at decode time**: Whisper `prompt_ids`/prefix built at runtime from allowed context (previous turns' transcripts and assistant replies of the same sample; names/enums from the installed apps' spec), optional hotword boosting of those tokens.
3. **Post-ASR normalization and runtime snapping**: number words ↔ digits, times, dates, money, codes; snap a near-miss token to a value present in the sample's runtime context when edit distance is small. Rules written from train/spec only.
4. **Decode settings**: beam size, length penalty, temperature fallback, no-repeat, compression-ratio/log-prob thresholds, silence trimming (E7/E8). Tune on ASR_DEV only.
5. **Targeted data for B**: synthetic speech of sentences generated from train templates + spec vocabulary of all apps, weighted to the C1 classes; or upweighting train clips rich in those classes. B decides and trains; only worth it if it can be public-tested before Sun 18:00.
→ `[C]` message: the ranked list, one line each.

### C5. Implement and test the top 2 fixes (3rd if time allows) → `DONE-C5`
For each fix, stop at the first failed gate:
1. **CPU**: code in `.worktrees/c-asr`, feature flag off by default, leak check pass, latency estimate fits 30 s on A30 (keep the 50 s T4 watchdog).
2. **Dev gate (ASR_DEV 534; also the 5,036 cross-fit set when the fix only needs text)**: CER not worse **and** broken arguments (E1+E2+E3) drop ≥ 10 % relative vs W-PM e4 (or vs the current `asr_final`), empty outputs not up.
3. **Public, subset splice**: rerun ASR on public with the flag; rerun the LLM (same C2-c1178 α1, same code) **only for samples whose transcript changed**; splice those rows into the 45.98 file, every other row byte-identical. Validate with the kit, hand the file to the user (one line: path, changed-sample count, empty count vs 65).
GPU: only accounts in `released_to_C` (`A2C.json`, `B2C.json`); otherwise exact requests in `C2B.json` (ASR runs: job, commit on `c-asr`, flag, clip list, est. GPU-h, priority) and `C2A.json` (LLM subset rerun). Keep rule: public ≥ **45.98 + 0.3** (or the current best + 0.3). You do not edit `PUBLIC.md`; put the score in `C2A.json → public_scores_to_log` and the adoption request in `C2B.json → asr_flags`.
Deliverable per fix: `C/c5-<fix>.md` (flag, diff summary, dev numbers, changed-sample count, public file path, score when reported).

### C6. Hand-off and stop → `DONE-C6`
Stop when **any** is true: top 2–3 fixes tested on public; **Sun 15/11 18:00 VN** (B freezes the ASR then); two fixes in a row fail the dev gate and no remaining candidate has expected gain ≥ 1 point. Then `C/C-FINAL.md` (clusters, fixes tried, kept/dropped, numbers), `C2B.json → asr_flags` with kept settings, `dataset_proposals` if family 5 was built, final leak check, delete temp files, final `[C]` message.

---

## 4. Hand-off files (the only channel to A and B; A and B read them every 15 minutes)
- `outputs/handoff/v22/C2B.json` (you write, B reads): `gpu_requests`, `asr_flags`, `dataset_proposals`, `questions`.
- `B2C.json` (B writes): `released_to_C`, answers, paths of finished runs.
- `C2A.json` (you write, A reads): LLM subset-rerun requests, `public_scores_to_log`. `A2C.json` (A writes): `released_to_C`, results.
- Every entry: timestamp + `leak_check`. If a request is urgent and unanswered after 30 min, ask the user in one `[C]` line to paste "đọc C2B.json" (or C2A) into that session.

## 5. Calendar (VN)
| Time | Must be true |
|---|---|
| Fri 23:30 | C1 on ASR_DEV done (cross-fit extension when READY) |
| Sat 04:00 | C2, C3 done; `[C]` cluster message sent |
| Sat 06:00 | C4 ranked list sent; first GPU requests in C2B/C2A |
| Sat 18:00 | Fix 1 through the dev gate; public subset file handed over or running |
| Sun 18:00 | Stop (C6) |

## 6. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[C]`)
Only at: end of C3, end of C4, each public file ready, a blocker, the end. Then keep working in the same turn.
