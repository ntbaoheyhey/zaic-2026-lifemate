# LifeMate v23-A: LLM training, measurement, public files (lane A of 3)

> **Đã gộp v23.1–v23.4 (Sat 14/11/2026 00:45 VN).** This main file now contains every still-valid line of the addenda v23.1, v23.2, v23.3 and v23.4; **do not read those addenda any more**. Every future change is edited into this main file.

Written by the reviewer on **Fri 13/11/2026 19:20 VN** after the user stopped all three Codex sessions. This file **replaces every earlier A prompt** (`codex-v22-A.md`, v22.1–v22.6 addenda are history; everything still valid from them is restated here). You may be a **new Codex session with no history**: §0 is your onboarding. The user re-pastes this same file (or "read research/lifemate/codex-v23-A.md and follow it") after every restart; §R tells you where to continue.

**Lanes.** A (you) = LLM data, training, evaluation, public files, `PUBLIC.md`. B = ASR (W-PM/W-PL), cross-fit transcripts, Mac disk. C = ASR error analysis and ASR fixes, CPU first. Nobody touches another lane's files, jobs or accounts.

Repo `~/Documents/ChatGPT/zaic` (= `/Users/bao/Documents/ChatGPT/zaic`), branch `codex/lifemate-autopilot`; training code in worktree `.worktrees/train` (branch `codex/lifemate-train`). Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[A]`.**

## ★ Current state (Sat 14/11 09:30 VN; overrides §0.3 and every older line where they differ)
- **BEST public 49.68** = F5-c1646 α1 + W-PM e4. Same-LLM ASR ranking (C2-c1178): W-PL all5036 e4 **49.06** (B's `asr_final`) > W-PL e4 47.54 > W-PM e6 47.06 > W-PM e4 45.98.
- **Portal budget (user):** 1 upload left on Sat 14/11, **11 in total** until the 16/11 deadline. Not 5 per day. Every slot must answer one open decision or be the best expected file; never hand over a file another file already dominates.
- **Today's single slot: F5-c1646 α1 + W-PL all5036 e4** (`v23a-f5-seg1-c00001646-first-742ac441-p0/p1-01` on acc3/acc4). Hand it over the moment both shards are collected and kit-valid. It combines the best LLM with the best ASR and tests whether the +3.08 ASR gain stacks on F5.
- **Retired from the upload list (dominated, do not hand over or rank):** F5 + W-PL e4, F4-seg1 + W-PM e4, F3-seg1 + W-PM e4, any C2-c1178 file. Their questions are answered by better files.
- **Next slots (Sun/Mon, rank by expected gain, one per open decision):** seg-2 checkpoints of F5 / F4 / F3 / F4syn with the current `asr_final`; F4+F4s soup; best D-arm checkpoint (D1-c120 A152@50 52.60 with W-PL) once its continuation reaches an epoch end; B4 ASR file (built on the BEST LLM, see B prompt).
- **No idle accounts (user rule):** after the 07:00 reset acc6 (D4i pilot failed), acc8 (F4w pilot failed) and acc17 (spare) are A's and idle; acc9 was released to C at 07:35 but C has launched nothing. An account released to C with no C job pushed within 1 h is yours again: mark it `RECLAIMED` in `A2C.json` and use it. Use idle accounts at once, in this order: (1) a second eval pair so each seg-2 / F4syn checkpoint becomes a public file without queueing behind acc3/acc4; (2) a ≤ 2 GPU-h pilot of a new arm (§8 pilot rule, e.g. a second seed of the best passing pilot or F5 + SYNTH); never a long run without a passed pilot. Live quota + claim lock before every push.
- **Self-check before using a slot (no labels):** A152/H150/H20 do not predict public (W-PM: public +10.48, A152 +1.47; F arms and W-PL all are trained on the dev, so their A152 is inflated). The count of empty call lists in a public file is a free check **only when the LLM is unchanged and only the ASR changes** (C2: 100→35.50, 65→45.98, 60→47.06, 59→47.54, 55→49.06, monotonic). Write it in every `PUBLIC.md` row; never use it to rank different LLMs.
- **Biggest remaining LLM loss: empty answers** (55–64 of 634, ~10 %; C's c11 analysis: not ASR or timeouts, about 2/3 on samples with a new app installed). Gold-text H150 ≈ 70.7 vs public ≈ 50: the gap is ASR + distribution shift + new apps. Prefer arms that cut empties on new-app samples (F4syn, SYNTH in wave 2); report empties per file.
- Pilots: 5/7 PASS (D1, D2, D5, F4-lr-half, F4syn retry) and running as long runs; F4w and D4i closed. Synthetic data: C has delivered 99,060 eligible rows (34 tools); F4syn trains on them (acc10). No packaging.

## Basis of this prompt (read once)

**Kept from the v22 plan** (`codex-v22-A-llm.md`, written after the full audit): lane split; Qwen3-4B-Instruct-2507 LoRA r64 recipe; recipes as data (`configs/v22-arms.json`); clean + ASR-noisy views for every ship arm; wave-1 arm table (D1–D5, D4i, F3–F5, F4s) with two ≤ 11 h segments, wave 2 on Sunday, `final_llm` Sun 22:00; 50 s T4 watchdog; public files never gated; closed directions.

**Changed, with the measured reason:**
| Change | Why (numbers from the Mac) |
|---|---|
| Rank by **public only** (A152 = alarm) | W-PM gave +10.48 public but A152 predicted +1.47; c480→c720→c960 public flat (34.70/34.90/34.86) while A152 rose 40.3→45.0 |
| Shipping ASR = **W-PM** for every public run | 45.98 vs 35.50, same LLM |
| A6 rationale **dropped** | teacher ~57 s/request, 728 of 10,824 done in 11.6 GPU-h |
| F4/D4/F3/D3/F5/F4s **started Friday** (seg2 Sat 07:05) | Friday quota expires at 07:00 Sat; already running |
| **F4w** added (F4 with W-PM noise) | ship arms train on Zipformer/ASR2 noise but ship with W-PM |
| acc13 excluded | user instruction 13/11 16:32 |
| 1 account to lane C after 07:05 | quota > 500 GPU-h after reset; 4 accounts spare after the batch |

**User proposals:** lane C (ASR error clusters): applied, as ASR-only scope with CPU + 1 account from you; C's fixes enter only via B after public ≥ 45.98 + 0.3. No packaging: applied fully (box below). Regenerate noisy text with W-PM ASAP, no time cap: applied (B runs it uncapped; you switch the pools the moment it is READY, never waiting for it). No idle lanes: applied (§1 rule, 15-minute poll, concrete steps with outputs). Target 90: kept as the user's goal; no measurement yet supports it before 16/11, so every step is chosen for the largest public gain.

> ## ⛔ NO PACKAGING
> No Solution build, Docker build, image, tar, release snapshot or "packaging preparation" of any kind until the user gives a **separate, explicit packaging instruction** (it will come as its own prompt). The user tests only **one solution per day** and only the last solution counts. Writing a checkpoint name into `A2B.json` is allowed; nothing more.

---

## R. Resume (every start, every restart, after every autocompact)

1. Save this file verbatim as `research/lifemate/codex-v23-A.md` (overwrite any older copy); add one line to `outputs/handoff/v22/A-NOW.md`: "v23-A (merged v23.1–v23.4) active, replaces v22* and all v23 addenda".
2. Read in this order, nothing else: this file → `outputs/handoff/v22/A-NOW.md` → `B2A.json` (keys `asr_final`, `asr_for_eval`, `crossfit_transcripts_wpm`, `released_to_A`) → `B-NOW.md` → `C2A.json` (if it exists) → your open claims (`session: "V22A"` or `"V23A"`) in `outputs/handoff/kaggle-claims.json` → last 15 lines of `outputs/handoff/v22/RESULTS.jsonl`.
3. Check every open claim on Kaggle (`scripts/job_status.py`), collect what finished, then continue with the **first step in §3 whose DONE file is missing** (`outputs/handoff/v22/v23A-<step>.done`). Never redo a step that has its DONE file. Do not re-audit, do not re-verify the 45.98 chain (done, no leak). §6–§8 run alongside §3 with their own markers and criteria.
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/A-NOW.md and research/lifemate/codex-v23-A.md §R, then continue". Pause any other schedule.

---

## 0. Onboarding (facts; do not re-derive)

### 0.1 Competition and data
- Zalo AI Challenge 2026, LifeMate: voice assistant that executes tool calls on an app environment; a sample scores only if the final app state is right (partial credit exists). Final ranking = **private test** (data 20–23/11). Docker solution **frozen Mon 16/11/2026 23:59 VN**; the last uploaded solution counts.
- Data kit v3.2.0 at `~/Downloads/train+public_test` (`export LIFEMATE_DATA_ROOT=…`): train 1,545 labelled samples, 5,036 clips; public 634 samples, 1,933 clips, no labels. 410/634 public samples use 11 apps not in train (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker).
- Limits: LLM < 5B, total < 6B params, offline, one A30, 30 s per sample. T4 ≈ 2.5× slower than A30 → all our measurements use a **50 s T4 watchdog** (also report the @30 number).
- **Competition rule: no public/private test data, transcripts, labels or corrections in training. Ever.**

### 0.2 Where things are
| What | Where |
|---|---|
| Shared bus | `outputs/handoff/v22/` : `A-NOW.md` (yours), `B-NOW.md`, `RESULTS.jsonl` (append, field `session:"A"`), `PUBLIC.md` (yours), `A2B.json` (you → B), `B2A.json` (B → you), `C2A.json` (C → you), `A2C.json` (you → C), `datasets.json` |
| Kaggle | `kaggle/accounts.local.json` → `~/.kaggle-accN` (acc1–acc21). Claim lock `outputs/handoff/kaggle-claims.lockdir` + `kaggle-claims.json` before every push; new claims carry `"session": "V23A"`. Helpers: `scripts/kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`, `v22_training.py` + `configs/v22-arms.json` (arm table = data, no code change for a new arm), `v21_selected.py`, `v208_public.py`. Read `--help` before writing new code. |
| W-PM pool switch scripts (ready) | `work/v22/rebuild-wpm.py` → `work/v22/refresh-unstarted-wpm.py` → `work/v22/upload-current-inputs.py` |
| Public files | `outputs/public/<name>.jsonl`, validator `python -m zaic_tools --split public_test --root .. --validate <file>` |
| Checkpoints | on Kaggle only (private, shared with group "Zalo AI Challenge 2026"). No weights on the Mac. |
| Mac | M3 Pro, shared with 3 other projects, ~290 GiB free. Floor 60 GiB. Delete your own `kaggle/jobs/v22a-*`/`v23a-*` staging after each successful push. |

### 0.3 State at Fri 13/11 19:20 VN
- **BEST public 45.98** = LLM **C2-c1178 α1** + ASR **W-PM epoch 4** (file `outputs/public/v22-c2-c1178-alpha1-wpm-public.jsonl`, 65 empty, 0 timeouts, 101 samples end with `sys.ask_missing_info`). Same LLM with ASR2 = 35.50. Paired A152@50 with W-PM = 48.32, H150 gold 70.68. **The ASR was worth +10.5 public; A152 predicted +1.5. Public is the only ranking metric.** A152/H150/H20 are collapse alarms and D-arm comparisons only.
- `asr_final` = `asr_for_eval` = W-PM epoch 4 (B2A). B has a better W-PM epoch 6 (dev CER 6.02 % vs 6.63 %); B makes its public file tonight and switches `asr_final` only if it wins on public. **Always use whatever `B2A.json → asr_final` says at launch time** for public runs and for in-notebook A152.
- A6 rationale: closed for good. acc13: **excluded by the user**, never use it.
- Running Friday segment 1 (claims `V22A`, each continues on the **same account** with exact resume as segment 2 at Sat 07:05):

| Arm | Account | Recipe | Noisy views | ETA seg1 (VN) |
|---|---|---|---|---|
| F4 | acc15 | GOLD_ALL+NOISY_ALL+REPLAY, LR 2.5e-5/eff.4 | Zipformer | 20:34 |
| D4 | acc16 | dev twin of F4 | Zipformer | 20:34 |
| F3 | acc12 | GOLD_ALL+NOISY_ALL | Zipformer | 20:44 |
| D3 | acc14 | dev twin of F3 | Zipformer | 21:47 |
| F5 | acc11 | F4 data, LR 5e-5/eff.2 | ASR2 cross-fit | 22:06 |
| F4s | acc21 | F4, seed 2 | ASR2 cross-fit | Sat 03:16 |

- Fresh Saturday arms D1, D2, D5, D4i, F4-lr-half: kernels prepared, private, group-shared, eval wired to W-PM.
- Released to A by B until Sat 06:30: **acc17** (13.7 h), **acc19** (25.1 h; B takes acc19 back for one public run tonight, see §3 A1.3; check `B2A.json → released_to_A` live). acc15/acc16 have ~3.5 h each left after seg1.
- B's W-PM cross-fit (2 source-disjoint folds, all 5,036 clips) is running on acc20; when `B2A.json → crossfit_transcripts_wpm.status == "READY"` you switch the noisy pools (A1.4).
- Quota resets **Sat 14/11 07:00 VN** (> 500 GPU-h). Hours unused before that are lost.
- Kiem-chung of 45.98 (30 random samples): 9 right, 8 partial, 13 wrong. Typical LLM errors: returns empty or asks again although the transcript is fine (0098, 0538, 0451, 0617); skipped conditions or final steps. Noisy-view training with the shipping ASR's noise is the in-plan fix for the empties; do not start prompt/controller work (closed).

### 0.4 Closed directions (do not reopen)
Qwen3.5 base; controller/prompt tweaks; inference entity repair; one-knob pilots; WiSE α sweeps; DPO; rationale (A6); new numeric gates; loss-based stop rules; ASR work of any kind (B and C).

---

## 1. Rules

- **Autonomy, no stopping.** You decide launches, accounts, retries (≤ 3 diagnosed attempts per job). The user pre-approved everything here. Ask the user only for: uploading public files and reporting scores, money, sharing outside the group, a rule question, a safety block. A message to the user is never the end of a turn. **"Waiting" is not a valid state while any account you may use has ≥ 3 GPU-h and a job of §3 is runnable.** If nothing is runnable, sleep ≤ 15 minutes and re-check. Collect finished jobs within 30 minutes.
- **Write before you act**: put the intended launch in `A-NOW.md` (≤ 14 lines, overwrite) before pushing.
- **Public files are measurements, never gated.** Every complete, kit-valid 634-line file is offered to the user: path, one-line reason, empty count (vs 65), `ask_missing_info` count (vs 101), timeouts. Row in `PUBLIC.md`. The user can upload about **5 public files per day**; if more are ready, rank them by §2 and say which 5. Never wait for a score.
- **Ranking rule:** public only, against **45.98** with the same ASR. For arms without a public score, rank by the D twin's A152@50.
- One RESULTS line per measurement: `{session:"A", time, checkpoint, arm, sources_seen, metric, value, timeouts, empty, asr, watchdog, job}`.
- Tests: targeted tests for changed code on every commit; full suite + Ruff once before the Sat 07:05 push and once before the final merge.
- Safety: Kaggle resources private, shared only with the competition group; no test data in training; never commit data, audio, weights, predictions, secrets, account ids or absolute paths; never cancel another lane's job; no merge to main, no force-push, no portal upload.

---

## 2. Account plan

| Period | A | B | C | Eval pool |
|---|---|---|---|---|
| Now → Sat 06:30 | acc11, 12, 14, 15, 16, 21 (running arms) + acc17 + whatever B lists in `released_to_A` | acc18, acc19 (tonight's public), acc20 | none (CPU) | leftovers of acc15/acc16/acc17 |
| From Sat 07:05 | 6 seg-2 arms + 4 fresh arms + extra arms (A2) | acc18, acc19, acc20 | **1 account released by you** in `A2C.json` (after the 07:05 batch is pushed) + 1 from B | **≥ 2 accounts**, A has priority, C's subset-splice reruns go here |

acc13 never. Read live quota (Kaggle API) before every push; a training account needs ≥ remaining-segment hours + 0.7 h.

---

## 3. The work, in order (DONE files in `outputs/handoff/v22/`)

### A1. Friday night: collect, public files, W-PM pool switch (now → Sat 06:30) → `v23A-A1.done`
1. **Collect each seg1 within 30 min of its ETA** (F4, D4 20:34; F3 20:44; D3 21:47; F5 22:06; F4s 03:16). Record in-notebook H20/A152@50/H150 lines in RESULTS. Confirm exact-resume state is saved for segment 2.
2. **Public files from seg1 end checkpoints, ASR = `asr_final`, 50 s watchdog, p0+p1 shards:**
   - **F4-seg1**: p0 on acc15, p1 on acc16 (their leftovers, ~3.5 h each), right after collection.
   - **F3-seg1**: p0 on acc17, p1 on the first free account you may use (`released_to_A`, or acc12's leftover).
   - **F5-seg1**: only if an account with ≥ 4 h is still free after the two above.
   Validate, add to `PUBLIC.md`, message the user one line per file. Expected upload order Saturday: B's W-PM e6 file, B's W-PL file, F4-seg1, F3-seg1, F5-seg1.
3. Do **not** run public files for D arms.
4. **W-PM pools:** the moment `crossfit_transcripts_wpm.status == "READY"`: run the three ready scripts (rebuild `NOISY_DEV`/`NOISY_ALL` from W-PM transcripts, drop only empty transcripts; re-pin every **unstarted** arm; upload as new private datasets; record pins/counts in `datasets.json`). Then one line to the user: "[A] đã chuyển noisy sang W-PM: N dòng, M rỗng bị bỏ". Running segments and their seg-2 exact resumes are **not** re-pinned. Never hold a launch waiting for this.
5. Before 06:30: full suite + Ruff green; the 07:05 batch (A2) is prepared so that only the push remains.

### A2. Sat 07:05 batch (push all within 30 minutes) → `v23A-A2.done`
Read live quota of all accounts at 07:00. Push in this order:
1. Segment 2 (exact resume, same account): **F4 (acc15), D4 (acc16), F3 (acc12), D3 (acc14), F5 (acc11), F4s (acc21)**. Cosine planned over the arm's total segments.
2. Fresh arms (init C2-c1178 unless stated, recipes as already prepared in `configs/v22-arms.json`), **only those whose tonight pilot passed (§8)**: **D1, D2, D5, D4i** (D4i init = I13 `v20-i13-lr-b-01`).
3. **F4w** (only if P-F4w passed, §8; one JSON edit): F4 recipe, init C2-c1178, noisy views = **W-PM cross-fit pool**, seed 3. Only if the W-PM pool was READY before 07:05; otherwise launch it as soon as it is READY on any free account. This is the ship arm whose training noise matches the shipping ASR.
4. **F4-lr-half** (only if its pilot passed) (F4 recipe, LR 1.25e-5, init C2-c1178; W-PM pool if READY) if an account remains.
5. Keep **≥ 2 eval-pool accounts** free. Then write **1 account** to `A2C.json → released_to_C` (`{account, hours, released_at}`) and tell the user in one line.
Each arm ≤ 2 segments of ≤ 11 h. Stop rules only: loss NaN/inf; two consecutive H20 < 0.6 × best of the arm; H20 timeouts ≥ 8/20; time cap. A probe infrastructure error never closes an arm.

### A3. Saturday monitoring and public files (Sat 07:30 → Sun 08:00) → `v23A-A3.done`
- Poll every 15 min; collect within 30 min; start nothing that is not in this file.
- **Public files on the eval pool** (ASR = `asr_final`): at each F arm's first epoch-end checkpoint (or first 1,440-source checkpoint) of segment 2: F4, F4w, F3, F5 in that order; then `soup(F4, F4s)` (uniform average, existing interpolation path) when both have ≥ 1 epoch-end checkpoint. ≤ 5 per day to the user, ranked by: F4w, F4, soup, F3, F5.
- **C's requests:** read `C2A.json` at every poll. A subset-splice request (LLM C2-c1178 α1 rerun only on public samples whose transcript changed, splice into the 45.98 file) runs on an eval-pool account when one is free; never delay A2 or the F public files for it. Before running, check the entry has `leak_check: "pass"`. Log C's reported scores from `C2A.json → public_scores_to_log` in `PUBLIC.md`. Answer in `A2C.json`.
- If B changes `asr_final` (W-PM e6 or W-PL wins on public): every later public file uses the new one; re-measure A152@50 once for the best D checkpoint with it.
- **Sat 20:00:** write `A2B.json → solution1_llm` = the checkpoint with the best public score at that time (note only, no packaging).

### A4. Sunday: decide and wave 2 (Sun 08:00 → 22:00) → `v23A-A4.done`
1. Rank F arms by their own public score; arms without one by the D twin's final A152@50 (tie → H150).
2. **Wave 2 (launch by Sun 09:00, ≤ 7.5 h each, accounts with ≥ 8 h):** continue the best and second-best F arm for one segment on the **W-PM noisy pools**, half the arm's LR, cosine to zero.
3. Sun 17:00–20:00: public files for both wave-2 finals and for the soup of the two best F finals.
4. **Sun 22:00 final choice** (extend to Mon 09:00 only if a Sunday-night score is missing): highest public; tie within 0.5 → higher D-twin A152@50; if nothing beats the best earlier public, the earlier best stays. Write `A2B.json → final_llm` (slug, adapter path, α, ASR used, public, sha256). One line to the user.

### A5. Monday: support only → `v23A-A5.done`
No new training after `final_llm`. Answer B within 30 min (checkpoint access, inference flags). If the user gives the packaging instruction, B leads it; you run the parity check B asks for. Merge `codex/lifemate-train` into autopilot with the full suite green; final Vietnamese summary to the user: table of every v22/v23 arm (A152@50, H150, public) and the final choice.

---

## 4. Calendar (VN). A missed line = one Vietnamese line to the user, then keep working.

| Time | Must be true |
|---|---|
| Fri 22:30 | F4, D4, F3, D3, F5 seg1 collected; F4-seg1 and F3-seg1 public runs launched |
| Sat 06:30 | F4/F3 public files handed over (or running with ETA); 07:05 batch ready; W-PM pools switched if READY |
| Sat 07:35 | All A2 arms running; 1 account in `A2C.json` |
| Sat 20:00 | `solution1_llm` written; first segment-2 public files handed over |
| Sun 09:00 | Wave 2 running |
| Sun 22:00 | `final_llm` written (latest Mon 09:00) |

## 5. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[A]`)
Only for: a public file ready (path, reason, empty vs 65); a new best public; the W-PM pool switch; the account released to C; `solution1_llm` / `final_llm`; a missed calendar line; a blocker. Then keep working in the same turn.


---
## 6. Synthetic data for the 11 new apps (from the teammate and from lane C)

### Facts
- A teammate on another machine generates natural Vietnamese samples for the **11 public-only apps** (single, lookup→act, conditions, history/corrections, multi-item, date math, mixed old+new, ask/empty contrast pairs; ~40 % with an ASR-noisy view). Every row is generated by a program solver and replayed on ToolEnv. Inputs: tool specs + kit runtime + invented fixtures + 30 train examples; **no test data**. Teammate prompt: `research/lifemate/codex-teammate-synth-11apps.md`.
- Planned deliveries (VN): lane C's own batch **c01 ≥ 1,000 rows by Sat 06:30** (then c02 Sat 13:00, c03 Sat 21:00); teammate **b01 ≥ 1,000 rows target Sat 07:00**, cumulative ≥ 3,000 Sat 13:00, 5,000–8,000 Sat 21:00, hard stop Sun 06:00.
- Lane C validates each batch (teammate rows `syn-s1-*`, C's own rows `syn-c-*`; `C2A.json → synth_batches[].source`) and writes it to you in `C2A.json → synth_batches[]` (`path`, `rows`, `hold_path`, `audit`, `leak_check`). Accepted rows are already in **your trainer's REPLAY row format** (C converts), clean and noisy as separate rows, plus `synth-hold.jsonl` (100 rows) for a probe.
- Why it matters: 410/634 public samples install a new app; our errors there are empties, needless asks, skipped conditions or final steps. REPLAY (program text) teaches the tools but not natural speech.

### AS. Synthetic intake and F4syn (from the first `synth_batches` entry) → `v23A-AS.done` when F4syn's final public file is handed over

#### AS.1 Checks before any training (≤ 30 min per batch, on the Mac CPU)
1. `leak_check == "pass"` and audit ≥ 18/20 in the C2A entry; sha256 of the file matches.
2. Your own sanity pass on the accepted file: 0 ids starting `public_`/`private_`; 0 normalised-text duplicates with REPLAY and train; every tool name exists in the catalog used by the renderer; **render 5 rows** with the exact training renderer and check the system block lists the specs of their installed new apps (same as REPLAY rows), the assistant targets contain the calls and nothing else, token length ≤ the arm's max length (drop longer rows, count them).
3. Distribution print: rows per app (each of the 11 should be ≥ 5 %), per family, clean vs noisy, n_calls.
4. Upload as a new **private** Kaggle dataset `synth-bNN` (group-shared), pin in `datasets.json`. If a check fails: write the reason in `A2C.json → synth_feedback` and skip that batch; never block other work.

#### AS.2 F4syn (only after P-F4syn passes (§8); launch within 1 h of that; account with ≥ 12 h, outside the 2-account eval pool)
- **Init:** F4 segment-1 end checkpoint (collected Fri 22:13) (gold + noisy + REPLAY already learnt). Sibling of F4's segment 2, so the pair answers "does SYNTH help at the same point".
- **Data:** F4's pools with the **W-PM noisy pools** (`crossfit_transcripts_wpm` is READY since Fri night; if the A1.4 switch is not done yet, do it first) + **SYNTH** (all accepted batches at launch, clean + noisy rows). SYNTH ≤ **30 %** of rows per epoch (sample down if larger); REPLAY share unchanged.
- LR and schedule = F4 segment 2; ≤ 11 h; checkpoints every 720 sources; in-notebook probes as F4 plus **SYNTH_HOLD gold-text score** (alarm only: it should rise; stop rule unchanged otherwise).
- **Public files** (ASR = `asr_final`, 50 s watchdog, eval pool): at the first 1,440-source checkpoint and at the end. Ranking order for Saturday's ≤ 5 uploads becomes: **F4w, F4syn, F4, soup, F3** (F5 drops out if the 5 are full).
- New batches arriving during the run are **not** hot-swapped; they go to wave 2.

#### AS.3 Wave 2 (Sunday, replaces the data line of §3 A4.2 only if F4syn wins)
If F4syn's public ≥ F4's public at the comparable checkpoint (or ≥ best public if F4 has none): both wave-2 continuations train on the W-PM pools **+ all SYNTH batches delivered by Sun 06:00** (SYNTH ≤ 30 %). Otherwise wave 2 stays as in §3 A4 and SYNTH is recorded as "no public gain". One `[A]` line either way.

## 7. Public-file intake (AP) (continuous)
- Every public file made by B (W-PL, W-PM e6, B4 all-clips, augmentation) or C (subset splice) gets a `PUBLIC.md` row from you the moment it exists (path, maker, LLM, ASR, empty count vs 65/60, status "waiting for score"). When the user reports scores, fill them in, recompute BEST, and if the ASR changed write it in `A-NOW.md` so the next public runs use the new `asr_final`.
- Keep the upload list in `PUBLIC.md → "upload next"`, ranked by expected gain, mixing A, B and C files, sized to the **real remaining portal budget** (Sat 14/11: 1 left today, 11 in total until 16/11; ask the user if unsure, never assume 5 per day). Each listed file must answer one open decision or be the best expected file; drop files that another file dominates (same LLM with an older ASR, or same ASR with an older LLM). Send it to the user in one `[A]` message each morning (Sun 07:30, Mon 07:30).

### Idle rule
Before the first SYNTH batch: §3 A1/A2 work and §8 pilots. If an A account with ≥ 4 h is idle and nothing in §3/§8 is runnable, run the next public file in the "upload next" list. No A account may stay idle ≥ 1 h while it has ≥ 1.5 GPU-h (acc13 excluded); an account released to C with no C job pushed within 1 h returns to you (`A2C.json` status `RECLAIMED`). Never hold any launch waiting for synthetic data.

### Calendar additions (VN)
| Time | Must be true |
|---|---|
| first `synth_batches` entry + 30 min | AS.1 done (pass or feedback) |
| + 1 h | F4syn running |
| Sat 20:00 | F4syn 1,440-source public file handed over (if launched by ~08:30) |
| Sun 09:00 | wave 2 data decision (with/without SYNTH) written |


---
## 8. Pilot first (user rule, Sat 14/11 00:10)

### Quota tonight
The user says: quota left before the Sat 07:00 reset is **free to spend**. Use it **now** for pilots; no account with ≥ 1.5 GPU-h may sit idle tonight (acc13 still excluded). Pilots must end (or be collected) by **06:45** so their verdicts shape the 07:05 batch.

### Not affected
Running work keeps going without a pilot: wave-1 segment 2 of F4, D4, F3, D3, F5, F4s; public-file runs; B's W-PL public run; B1/B4 as planned (B4 = the proven W-PM recipe on all clips).

### Pilot recipe (both lanes)
- ≤ 2 GPU-h, same code path as the long run, exact-resume state saved so a passing pilot **continues as the long run** (no restart, no wasted steps).
- Write the criterion in A-NOW/B-NOW **before** launch; record the verdict as a RESULTS line `metric: "pilot_verdict"` (`pass`/`fail` + numbers).
- Measurement noise: H20 is 20 samples (one sample ≈ 5 points), so it is an alarm, never the only pass signal.

### A: pilots tonight (each vs a control at the same number of training sources)
| Pilot | Init / data | Pass criterion (all must hold) |
|---|---|---|
| **P-F4w** | F4-seg1 end checkpoint, F4 data with **W-PM noisy pools** (READY), 1.5 h | A152@50 (ASR = `asr_final`) ≥ control − 0.5, empties ≤ control + 2, H20@50 ≥ control − 10 |
| **P-CTL** (control, one account) | F4-seg1 end checkpoint, F4 data unchanged (Zipformer/ASR2 noise), same steps | none; it is the reference for P-F4w and P-F4syn |
| **P-F4syn** | F4-seg1 end checkpoint + SYNTH from C's first accepted rows (pilot rows ≥ 300 are enough; launch the moment `C2A.json → synth_batches` has an entry), SYNTH ≤ 30 %, 1.5 h | SYNTH_HOLD gold-text score ≥ 91.80 (user-approved non-regression gate), A152@50 ≥ control − 1.0, empties ≤ control + 2 |
| **P-D1, P-D2, P-D5, P-D4i, P-F4-lr-half** (the fresh Saturday arms) | their prepared recipes, 1.5 h each, as many in parallel as accounts allow | H20@50 at the matched checkpoint ≥ the F4/D4 seg1 value at the same sources − 10, and A152@50 at pilot end ≥ C2-c1178 baseline (48.32) − 1.0 with empties ≤ 65 + 3 |
At 07:05 launch as long runs **only the pilots that passed** (continuing from their pilot state); the freed accounts go to the eval pool, extra public files, or C's requests. F4syn long run = §6 AS.2, only if P-F4syn passed (otherwise retry once with the next SYNTH batch, same criterion).

### Messages
One `[A]`/`[B]` line per verdict batch (e.g. "[A] pilot: 4/7 đạt (F4w, D4i, …), 3 đóng"). Then keep working.

