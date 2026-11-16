# LifeMate v24-A: LLM final stretch (lane A of 4)

> **v25.2 (Sun 15/11/2026 00:20 VN):** after F4-final 54.46 and F4syn-final 53.99, one bullet added in §4 (marked **[v25.2]**): make soup(F4-final, F4syn-final); CN-4 conditional on F5-final.
>
> **v25.1 merged (Sat 14/11/2026 21:30 VN, user-approved slot plan).** §4 rewritten: Sunday = the four finals unconditionally (2×2) + one continuation; Monday = four files on waking + one held back; duplicate launch for the queued F5 jobs; tie band 1.0; a tool-cards model needs + 1.0; never an unscored model. Every change is marked **[v25.1]** below. Nothing that is running restarts. Plan (Vietnamese): `research/lifemate/ke-hoach-10-luot-nop.md`.
>
> **v25 merged (Sat 14/11/2026 16:00 VN, user request).** Lane D added; four accounts go to D; two GPU sessions per account once measured; arm and file caps removed; slots CN-4, CN-5, T2-3 open to D's files; `final_llm` chosen among A's and D's files; late-challenger rule. Every change is marked **[v25]** below. Nothing that is running restarts. Reasoning: `research/lifemate/kiem-chung-huong-rl-v25.md`.

Written by the reviewer on **Sat 14/11/2026 13:00 VN**, after a full read-only audit of the three lanes on the Mac and after the user approved the v24 direction (plan: `research/lifemate/ke-hoach-v24.md`). This file **replaces `codex-v23-A.md` and every earlier A prompt**; everything still valid from them is restated here, so read nothing older. You may be a new Codex session with no history: §0 is your onboarding. The user re-pastes this same file (or "read research/lifemate/codex-v24-A.md and follow it") after every restart; §R tells you where to continue. Every future change is edited into this file.

**Lanes.** A (you) = LLM training, evaluation, public files, `PUBLIC.md`, the ranked upload list. B = ASR close-out, then **Docker packaging** (the user ordered it on 14/11 12:21). C = Docker rehearsal tests, label-free comparison of public files, leak reviews, reproduction dossier. **[v25] D = per-tool documentation in the prompt ("tool cards", option `tool_cards`, default off so your contract is unchanged) and environment-reward self-training (`research/lifemate/codex-v25-D.md`); do not duplicate either, and do not treat them as the closed "prompt tweaks".** Nobody touches another lane's files, jobs or accounts.

Repo `~/Documents/ChatGPT/zaic`, branch `codex/lifemate-autopilot`; training code in worktree `.worktrees/train` (branch `codex/lifemate-train`). Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[A]`.**

## What changed from v23 (read once)

| Change | Why |
|---|---|
| Public files are made from each arm's **final** checkpoint tonight (F5, F4, F4syn, F5syn, soup) | Three questions have no public answer yet: does more training help (Q1), does synthetic data help (Q2), F4 or F5 recipe (Q3) |
| **Continuation wave W2a starts tonight without waiting for scores** | GPU hours are plentiful (≈ 300 left), wall-clock and portal slots are not; first checkpoint of each arm is its pilot |
| Final wave **W2b** Sunday ≤ 12:00, chosen from Sunday's scores | Last runs that can finish and be scored before the freeze |
| `final_llm` moves to **Mon 16/11 09:00** (latest 10:00) | B needs 4 h to build and verify the final Docker |
| `solution1_llm` = **F5-c1646 α1, written now** | B builds safety Docker S1 from the 52.35 stack tonight |
| No public files for D arms, no D continuations, F3 dropped | D arms never ship; F3 has no new-app data |
| 10 portal slots, schedule in §4 (**[v25.1]** rewritten Sat 21:30) | User: 10 uploads left through 16/11, 0 today; 5 Sunday + 5 Monday |

Unchanged: α1 only; no test data in training; pilot before any long run; no idle account; one 15-minute schedule; target 90 stays the user's goal (no measurement supports it before 16/11, the honest expectation is 55–60, so every step is chosen for the largest public gain that can still ship). **[v25] When polish and a chance of a higher score conflict, take the chance. The only floors: B's safety Docker S1, no test data in training, α1, the freeze times.**

> ## ⛔ Packaging
> You build nothing: no Docker, image, tar or release snapshot. B packages. Your part is `A2B.json` (`solution1_llm` now, `final_llm` Monday), the inference contract (§3 V0) and the parity answers B asks for, each within 30 minutes.

---

## R. Resume (every start, every restart, after every autocompact)

1. Save this file verbatim as `research/lifemate/codex-v24-A.md`; add one line to `outputs/handoff/v22/A-NOW.md`: "v24-A active, replaces v23-A".
2. Read in this order, nothing else: this file → `outputs/handoff/v22/A-NOW.md` → `B2A.json` (`asr_final`, `asr_ship`, `released_to_A`, `eval_request`, `parity_request`) → `C2A.json` (`public_diffs`, `synth_batches`, `hard_examples`) → **[v25]** `D2A.json` (`candidates`, `account_request`, `released_to_A`) and `outputs/handoff/kaggle-concurrency.json` → your open claims (`session` `V23A`/`V24A`) in `outputs/handoff/kaggle-claims.json` → last 20 lines of `RESULTS.jsonl` → the bottom of `PUBLIC.md`.
3. Check every open claim on Kaggle (`scripts/job_status.py`), collect what finished, then continue with the **first step in §3 whose DONE file is missing** (`outputs/handoff/v22/v24A-<step>.done`). Never redo a step with its DONE file. All v23 work that is running keeps running untouched (same data pins, exact optimizer state, cosine). Do not re-audit old scores.
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/A-NOW.md and research/lifemate/codex-v24-A.md §R, then continue". Pause any other schedule.

---

## 0. Onboarding (facts; do not re-derive)

### 0.1 Competition
- Zalo AI Challenge 2026, LifeMate: Vietnamese voice → ASR → LLM tool calls on an app environment (ToolEnv). A sample scores only if the final app state matches; then F1 of the calls. Final ranking = **private test** (20–23/11) run from our Docker. Docker **frozen Mon 16/11/2026 23:59 VN**.
- Data kit v3.2.0 at `~/Downloads/train+public_test` (`LIFEMATE_DATA_ROOT`): train 1,545 labelled samples / 5,036 clips; public 634 samples / 1,933 clips, no labels. 410/634 public samples install one of 11 apps absent from train (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker; 34 tools).
- Limits: LLM < 5B, total < 6B params, offline, context 16,384 tokens, **30 s per sample on the grader (1× RTX 5090 32 GB)**. Our public files are measured on a Kaggle T4 with a 50 s watchdog; always also report the count of samples over 30 s.
- **Rule: no public/private test data, transcripts, labels or corrections in any training input. Ever.**

### 0.2 Where things are
| What | Where |
|---|---|
| Bus | `outputs/handoff/v22/`: `A-NOW.md` (yours, ≤ 14 lines, overwrite, write before you act), `RESULTS.jsonl` (append, `session:"A"`), `PUBLIC.md` (yours), `A2B.json`, `B2A.json`, `A2C.json`, `C2A.json`, `datasets.json` |
| Kaggle | `kaggle/accounts.local.json` → `~/.kaggle-accN`. Claim lock `outputs/handoff/kaggle-claims.lockdir` + `kaggle-claims.json` before every push; new claims `"session": "V24A"`. Helpers: `scripts/kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`, `v22_training.py` + `configs/v22-arms.json` (arms are data), `v21_selected.py`, `v208_public.py`, the tested soup path (`v23A-soup-code-ready.json`). Read `--help` before writing code. |
| Public files | `outputs/public/<name>.jsonl`; validator `python -m zaic_tools --split public_test --root .. --validate <file>` |
| Checkpoints | on Kaggle only (private, shared with group "Zalo AI Challenge 2026") |
| Mac | shared machine, 253 GiB free, floor 80 GiB. Delete your own `kaggle/jobs/v2*a-*` staging after each successful push. B will use ~40 GiB for Docker tonight. |

### 0.3 State at Sat 14/11 12:30 VN
- **BEST public 52.35** = F5-c1646 α1 + W-PL all5036 e4 (`outputs/public/v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl`; 53 empty, 60 final asks, 0 timeouts@50 s, 14 T4 samples > 30 s).
- Ladder: C2-c1178 + ASR2 35.50 → + W-PM e4 45.98 → + W-PM e6 47.06 → + W-PL e4 47.54 → + W-PL all 49.06; F5-c1646 + W-PM e4 49.68. ASR gave ≈ +13.6, LLM ≈ +3.5.
- `asr_final` = **W-PL all5036 e4** (B). Every public run uses `B2A.json → asr_final` at launch **with B's memory fix (commit 4166941f)**.
- **Portal: 0 uploads left today, 10 through 16/11** (plan: 5 Sunday + 5 Monday).
- Running (all v23, leave untouched):

| Arm | What | Account | Ends (VN) |
|---|---|---|---|
| F4syn | F4-seg1 + SYNTH ≤ 30 % | acc10 | 16:34 |
| D1, D5, D2 | dev-held-out controls | acc1, acc5, acc2 | 17:11–17:21 |
| F4-lr-half | F4 at LR 1.25e-5 | acc7 | 17:23 |
| F4, D4, F3, D3, F5 | segment 2 | acc15, acc16, acc12, acc14, acc11 | 18:23–18:27 |
| F4s | F4 seed 2, segment 2 | acc21 | 18:42 |
| D1-seed2, D5-seed2 | control seeds | acc9, acc18 (B's, lent) | 21:24, 21:37 |
| **F5syn** | F5-c1646 + SYNTH ≤ 30 % (43-batch snapshot, 3,860 rows) | acc8 | 21:31 |
| P-D2-seed2 | pilot | acc6 | 12:54 |

- Recipes: F3 = gold + ASR-noisy copies; F4 = F3 + 700 program rows for new apps / masked tools, LR 2.5e-5; F5 = F4 data, LR 5e-5; F4s = F4 seed 2. F5syn pilot vs matched control: SYNTH_HOLD 95.5 vs 92.0, A152 76.2 vs 71.3, empties 11 vs 13 (in-sample signals, no public score yet).
- Eval pairs: acc3+acc4, acc6+acc17 (≈ 1.6 h per 634-sample file). acc19/acc20 are B's. **acc13 is excluded by the user: never use it.**
- Synthetic data from C: 49 pinned private batches, 111,588 rows (all 34 tools); C stops mass generation after batch c52 and now only fills targeted requests. The teammate delivered nothing.
- **Self-check without labels:** A152/H150/H20 do not predict public (F arms and W-PL all were trained on the dev, their A152 is inflated). They are collapse alarms and parent-vs-child comparisons only. Empty-count is a valid signal only when the LLM is fixed and the ASR changes. **Rank LLMs by public only.**
- Remaining loss is in the LLM: wrong arguments, missing steps, wrong tool, mostly on new-app samples. Empties (53/634 = 8.4 %) are near the natural rate of train (7.2 %); many are correct.

### 0.4 Closed (do not reopen)
Qwen3.5 base; controller/prompt tweaks; inference entity repair; WiSE α sweeps (α1 only); DPO; rationale; F4w (failed pilot); D4i; F3 line; new D arms or D public files; any ASR work; new numeric gates. **[v25]** Tool cards and environment-reward self-training are **lane D's** open work, not closed items.

---

## 1. Rules

- **Autonomy, no stopping.** You decide launches, accounts, retries (≤ 3 diagnosed attempts per job). Ask the user only for: uploading public files and reporting scores, money, sharing outside the group, a rule question, a safety block. A message is never the end of a turn. "Waiting" is not a valid state while an account you may use has ≥ 1.5 GPU-h and a §3 step is runnable; if nothing is runnable, sleep ≤ 15 min and re-check. Collect finished jobs within 30 minutes.
- **No idle account** ≥ 1 h (acc13 excluded). Order of use: (1) public file of the next model in §4; (2) the next W2a/W2b arm; (3) hard-example inference (§3 V7); (4) lend to B for Docker parity runs (`A2B.json → released_to_B`) when B asks in `B2A.json → eval_request`/`parity_request`.
- **Pilot first (user rule).** Every new arm's first checkpoint is its pilot with the criterion written in `A-NOW.md` before launch; a failed pilot stops the arm and frees the account. Verdict = RESULTS line `metric:"pilot_verdict"`.
- **Public files are measurements.** Every complete, kit-valid 634-line file gets a `PUBLIC.md` row: path, LLM, ASR, empties (vs 53), final asks (vs 60), timeouts@50, count > 30 s, sha256, and C's diff vs BEST when `C2A.json → public_diffs` has it. A file ≥ 97 % identical to an already-scored file is not worth a slot.
- **Each portal slot answers one open question (§4).** A slot unused at the end of a day is lost: if the user still has slots that day, offer the next file in rank order.
- **Leak check before any new training input** (a new synthetic batch, a re-sample, the hard-example pack): the C2A entry has `leak_check: "pass"` and audit ≥ 18/20, sha256 matches, 0 ids starting `public_`/`private_`, 0 normalised-text duplicates with train and REPLAY, 5 rows rendered with the training renderer look right, over-length rows dropped and counted. Record pins in `datasets.json`.
- Live quota (Kaggle API) + claim lock before every push; a training account needs the run's hours + 0.7 h.
- **[v25] Two sessions per account.** When `outputs/handoff/kaggle-concurrency.json` (written by D ≈ Sat 17:45) records `gpu_batch_concurrent: 2`, you may run two GPU sessions on any of **your** accounts when live quota ≥ remaining hours of what runs there + the new job + 1.0 h and both end before your next deadline. Patch `eligible_accounts` in your worktree's `scripts/kaggle_claims.py` (busy claims < limit; the old `+ 3` margin becomes `+ 1.0`) and add one line to your worktree's `AGENTS.md` that the one-job-per-account lines are superseded. Use both T4s of a session whenever you have two shards. Until the file exists: one session per account. Two sessions spend an account's quota twice as fast: the gain is earlier results, not more GPU hours.
- **[v25] Lane D.** After each new score write `A2D.json → top_llm` (highest-scoring checkpoint: slug, version, exact-state path, score). Record every contested slot decision in `A2D.json → slot_decisions`. Lend D more accounts on `D2A.json → account_request` when it delays no §3 step.
- One RESULTS line per measurement: `{session:"A", time, checkpoint, arm, sources_seen, metric, value, timeouts, empty, asr, watchdog, job}`.
- Tests: targeted tests for changed code on every commit; full suite + Ruff once before W2b and once before the final merge.
- Safety: Kaggle resources private + group-shared; no test data in training; never commit data, audio, weights, predictions, secrets, account ids or absolute paths; never cancel another lane's job; no merge to main, no force-push, no portal upload.

---

## 2. Accounts

| Use | Accounts |
|---|---|
| W2a tonight | each child on its parent's account: acc10 (F4syn-c), acc11 (F5-c), acc15 (F4-c), acc8 (F5syn-c); F5-S50 on acc12 (free 18:26) |
| Public files | acc3+acc4, acc6+acc17; from ~17:30 also acc1+acc2 (**[v25]** acc5+acc7 is no longer a pair) |
| W2b Sunday | **[v25]** pick from acc1, 2, 21 and the W2a parents' accounts by live quota, plus second sessions (§1) |
| **[v25] Lane D** | **acc5** (after the D5 control, ≈ 17:20; it carries D's arm KB, the full recipe from the base model with tool cards, a user request), **acc7** (after F4-lr-half, ≈ 17:30), **acc14 + acc16** (after D3, D4, ≈ 18:30), **acc9** (after D1-seed2, ≈ 21:30). Collect your job first, then write `A2D.json → released_to_D` (`{account, time}`) and never use the account again |
| B | acc19, acc20; **acc18 returns to B at 21:40** when D5-seed2 ends (do not start anything on it) |
| Never | acc13 |

---

## 3. The work (DONE files `outputs/handoff/v22/v24A-<step>.done`)

### V0. Now (≤ 30 min): hand B what it needs → `v24A-V0.done`
Write `A2B.json → solution1_llm` = F5-c1646 α1: Kaggle slug/version of the adapter, base model revision, α, sha256, the public file it produced (52.35) with its sha256. Add `inference_contract`: the exact commit, prompt/renderer version, generation settings, max turns, watchdog behaviour and tool-execution path used for that file, and where the retained traces are. B rebuilds exactly this inside Docker and compares sample by sample; anything missing costs B hours. One `[A]` line to the user.

### V1. Tonight: collect and make public files from **final** checkpoints → `v24A-V1.done`
Collect each job within 30 min of its end; record its final in-notebook lines; confirm exact state is saved.
Public files (ASR = `asr_final` + memory fix, 50 s watchdog, p0+p1), in this priority when pairs are short:

| Model | Parent ends | File expected |
|---|---|---|
| F4syn-final | 16:34 | 18:30 |
| F5-final | 18:27 | 20:30 |
| F4-final | 18:23 | 20:30 |
| soup(F4-final, F4s-final), uniform | 18:42 | 21:15 |
| F5syn-final | 21:31 | 23:30 |

**[v25.1] Queued F5 jobs.** The F5-final public file is on the critical path (cell CN-3) and has been QUEUED on acc4 since 18:37. Launch one identical copy (same checkpoint c00004554, same pins, p0+p1) on any eval account that is free, under the normal claim lock and live quota check, without cancelling the queued one; use whichever completes first and cancel the other only after the first file is validated. This is a duplicate, not a restart, and is an explicit exception to "no queued/running restart". If F5-c or F5-S50 is still QUEUED at 22:00, do the same for each (first to start wins; cancel the other only after the first is confirmed RUNNING). Launch the F5syn-final public file within 30 min of collecting its parent.

D arms, F3 and F4-lr-half: collect and record only (D-twin A152 is the honest recipe comparison: D4 vs D3 vs D1/D2/D5). F4-lr-half-final gets a public file only if an eval pair would otherwise sit idle ≥ 1 h. D seeds finish and stop; no D continuations.

### V2. Tonight: continuation wave **W2a**, launched within 30 min of each parent's collection → `v24A-V2.done`
Do not wait for any public score. Each child: init = parent's final checkpoint, **same data pools and pins as the parent** (noise pools unchanged: the W-PM-noise variant failed its pilot), fresh cosine to zero with peak LR = **half the parent's**, short warm-up, ≤ 9 h, checkpoints every 720 sources, exact state saved.

| Arm | Init | Data | Account | Window |
|---|---|---|---|---|
| F4syn-c | F4syn-final | as F4syn, SYNTH re-sampled from all 49 pinned batches, ≤ 30 % | acc10 | 16:50 → ≤ 02:00 |
| F5-c | F5-final | as F5 | acc11 | 18:45 → ≤ 04:00 |
| F4-c | F4-final | as F4 | acc15 | 18:45 → ≤ 04:00 |
| **F5-S50** (new) | F5-final | F5 data + SYNTH re-sampled to **50 %** of rows per epoch | acc12 | 19:00 → ≤ 04:15 |
| F5syn-c | F5syn-final | as F5syn, SYNTH re-sampled, ≤ 30 % | acc8 | 21:45 → ≤ 07:00 |

**Pilot = first checkpoint (≈ 1.5 h), measured exactly like the parent's final:** A152@50 ≥ parent − 1.0, empties ≤ parent + 2, SYNTH_HOLD ≥ parent − 2.0 (≥ 91.8 for SYNTH arms), 0 new timeouts. Fail → stop, free the account, one line in RESULTS. Stop rules otherwise: loss NaN/inf, timeouts ≥ 8/20 on H20, time cap.

### V3. Sat 23:45: Sunday upload list to the user → `v24A-V3.done`
One `[A]` message with the ranked list for Sunday's 5 slots (paths, what each answers, empties, C's diff). **[v25.1]** The list = every final that is ready, in order of readiness (**F4-final, F4syn-final, F5-final, F5syn-final**, §4), to upload from 00:05 if the user is awake, otherwise on waking (≤ 08:00); then CN-5 by the rule in §4. Repeat the current list at Sun 07:30 with the finals that arrived overnight.

### V4. Sunday morning: read the scores, finish W2a → `v24A-V4.done`
When scores arrive, write them to `PUBLIC.md`, recompute BEST, and write the answers in `A-NOW.md`:
- **Q1** more training: F5-final vs 52.35, and how many of the four finals are above 52.35. **[v25.1]** **Q2** synthetic data = mean(F4syn, F5syn) − mean(F4, F5). **Q3** recipe = mean(F4, F4syn) − mean(F5, F5syn). Two pairs each; a single pair has a standard error of about 2 points. Apply the evidence table in §4.
- **Winning line** = the family (F5 / F5+SYNTH / F4 / F4+SYNTH) of the highest-scoring file (the "top cell"); **[v25.1]** it is trusted only under the §4 evidence table, otherwise W2b runs both lines.
- W2a children end 02:00–07:00. **[v25]** Make public files first for children of the winning line (ready by ≈ 10:30; if scores are not in by 08:30, start with F5syn-c and F5-c), then for **any other child that passed its pilot** whenever an eval pair or a second session is free: files are measurements and GPU is plentiful; only slots are scarce.
- **[v25]** If a lane-D cards file beats its no-cards twin by ≥ 1.0 public, every W2b arm renders with D's cards (commit and cards file from `D2B.json → tool_cards_hook`, card dropout 0.3).
- If the best public changes hands, write `A2B.json → best_llm_now` (B may pre-build with it Sunday night).

### V5. Sunday ≤ 12:00: final wave **W2b** (**[v25]** no cap on the number of arms: one written hypothesis per arm, limited only by quota; ≤ 10.5 h, all end ≤ 23:00) → `v24A-V5.done`
Start from the **checkpoint with the highest public score at launch time** (call it TOP). **[v25.1]** Whether SYNTH goes into the arms and whether one or two lines run follows the §4 evidence table (main effects, thresholds ± 1.5 and + 3.0). Choose by the measured answers:

| Evidence | W2b arms |
|---|---|
| A final or W2a child beats 52.35 (more training helps) | (i) TOP's recipe continued once more at half LR; (ii) the same with **seed 2** (for a soup); (iii) if Q2 was won: TOP + SYNTH at the winning share, re-sampled from all pinned batches plus `C2A.json → hard_examples` if delivered; (iv) the runner-up line continued |
| No final beats 52.35 but SYNTH ≥ its twin | (i) F5-c1646 + SYNTH 50 % for ≤ 6 h at F5's LR ÷ 2; (ii) the same, seed 2 |
| Nothing beats 52.35 and SYNTH does not help | No W2b training. Use the accounts for soups (below) |

Every W2b arm obeys the V2 pilot gate at its first checkpoint.
**Soups cost no training:** whenever two scored checkpoints of the same lineage are within 1.0 public of each other, make `soup(a, b)` (uniform) as a public file; candidates in order: soup(TOP, runner-up of the same line), soup(F5-c1646, F5-final), soup(F4-final, F4s-final) if not yet scored.

### V6. Sunday 23:00 → Monday 10:00: last files and the choice → `v24A-V6.done`
- Sun 23:00–Mon 01:30: public files for W2b finals and the best soup; Monday list to the user by Mon 00:15 and again 07:00. **[v25.1]** Four files to upload on waking (≤ 07:30): **T2-1 best W2b final, T2-2 lane D's `KB` (else next in rank), T2-3 best soup, T2-4 the most different remaining candidate**; T2-5 is held back (§4). Every score that should count for `final_llm` must be in before 09:00.
- **Mon 09:00 (latest 10:00): `A2B.json → final_llm`** (slug, version, adapter path, α, ASR used, public score, sha256, inference contract as in V0). **[v25]** Candidates = your files **and lane D's** (`D2A.json → candidates[]`); if the choice is a cards model, copy D's contract delta (`tool_cards` path, sha256, commit) into `final_llm`. Choice: highest public score. **[v25.1]** Files within **1.0** of the highest count as equal (the noise of one 634-sample comparison is larger than that); inside the band prefer, in order: a line with at least two files above the previous BEST, a soup, a model trained with new-app data (SYNTH), fewer samples > 30 s. A tool-cards model is chosen only if it is **≥ 1.0 above the best no-cards file** (it changes the Docker inference path, and the portal gives one Docker test per day). **Never choose a model without a public score.** If nothing beats the earlier best, the earlier best stays. A score missing at 10:00 does not delay the choice. One `[A]` line to the user.
- **[v25] Late challenger:** after `final_llm`, if any file (yours or D's) scores ≥ `final_llm` + 1.0 public before **Mon 12:30**, write `A2B.json → final_llm_late` at once (same fields). B swaps only if it can seal and verify by Mon 18:00.

### V7. Optional, time-boxed: hard-example mining → no marker
Tonight, on an eval pair that would otherwise idle: run F5-c1646 α1 with **gold text** on ≈ 5,000 synthetic sources from C's pinned batches (never public data), write per-row pass/fail to `A2C.json → hard_example_run` (path, sha256). C filters the failed rows into a pack (`C2A.json → hard_examples`). Use it in W2b only if it is delivered by **Sun 09:00**; otherwise drop it without comment.

### V8. Monday after `final_llm`: support only → `v24A-V8.done`
No new training. Answer B within 30 min (checkpoint access, flags, parity reruns on your eval accounts). Merge `codex/lifemate-train` into autopilot with the full suite green. Final Vietnamese summary to the user: table of every arm (final A152@50, public) and the final choice.

---

## 4. The 10 portal slots (you own this list; keep it in `PUBLIC.md → "upload next"`)

**[v25.1] This section is rewritten** (user-approved plan `research/lifemate/ke-hoach-10-luot-nop.md`). Why: one public sample is worth 0.16 points; two files that differ on half the samples (F4-final vs the 52.35 file: 45.9 % identical) have a standard error of about 2 points on their score difference, files ≈ 70 % identical about 1.5. So a single pair cannot settle a question, near-duplicate files do not deserve two slots, and a score that arrives after Mon 09:00 cannot enter `final_llm`. ASR is frozen (B closed every ASR experiment), K0 and K1 are closed: all ten slots go to LLM files.

### Sunday: 5 slots

| Slot | File | Answers |
|---|---|---|
| CN-1 | F4-final + `asr_final` (ready Sat 20:24) | 2×2 cell F4 / no SYNTH |
| CN-2 | F4syn-final + `asr_final` | cell F4 / SYNTH |
| CN-3 | F5-final + `asr_final` | cell F5 / no SYNTH; more training vs 52.35 |
| CN-4 | F5syn-final + `asr_final` | cell F5 / SYNTH |
| CN-5 | by the rule below, aim 10:30–11:30 | continuation, or the last cheap test |

- **All four finals are unconditional.** Upload order = order of readiness (the F4 pair first). The user uploads at 00:05 only if awake, otherwise on waking (≤ 08:00). A final whose file is not ready by **Sun 10:30** loses its slot to the reserve list.
- **Read the four scores as two main effects, not as single pairs** (write them to `A-NOW.md` and `PUBLIC.md`): line = mean(F4, F4syn) − mean(F5, F5syn); SYNTH = mean(F4syn, F5syn) − mean(F4, F5); more training = F5-final − 52.35 and how many of the four are above 52.35. With three scores only, use the one complete pair and say so.

| Evidence | Conclusion for W2b (V5) |
|---|---|
| a cell ≥ 52.35 + 3.0 | trusted alone: TOP = that cell; write `A2B.best_llm_now` |
| top cell above 52.35 by < 3.0 **and** its same-line sibling also above 52.35 | trust that line: TOP = top cell |
| top cell above 52.35 by < 3.0, sibling below 52.35 | undecided: W2b runs both lines |
| all four below 52.35 | no more continuation; V5 rows 2–3 apply |
| SYNTH effect ≥ + 1.5 / ≤ − 1.5 / in between | every W2b arm uses SYNTH / none does / one arm with and one without |

- **CN-5:** top cell > 52.35 → the W2a child of the top cell (its public file first, as soon as the top cell is known); no final > 52.35 and SYNTH effect > 0 → F5-S50; otherwise → soup(F4, F4s) (ready Sat 20:57), or soup(F5-c1646, F5-final) if it can be made in time. If CN-5 is late, W2b still launches at 12:00 from the best scored file and CN-5 is uploaded later that day as a Monday candidate.
- soup(F4, F4s) has no fixed Sunday slot: it is 71.6 % identical to F4-final, so its score would sit inside F4-final's noise.
- **[v25.2] After the first two scores (Sun 00:07: F4-final 54.46, F4syn-final 53.99; both above 52.35, so the F4 line is trusted and F4-final is TOP).** (a) Make `soup(F4-final, F4syn-final)` (uniform) as a public file now: same lineage, both scored, 0.47 apart, only 56 % identical to each other, so it has more room than soup(F4, F4s); it needs no Docker change. (b) **CN-4 becomes conditional on CN-3:** if F5-final ≥ 53.46 (within 1.0 of F4-final) → F5syn-final as planned; if F5-final < 53.46 → CN-4 goes to the best ready F4 soup (soup(F4-final, F4syn-final) if its file is ready by Sun 10:30, else soup(F4, F4s)), because the F5 line is then behind and a scored soup on Sunday lets B pre-build S2 with it Sunday night. So the user uploads F5-final first and reads its score before CN-4. (c) CN-5 stays F4-c if its pilot passed. (d) Write `A2B.json → best_llm_now` = F4-final now (54.46 ≥ 52.85), and update it if a soup or F4-c scores higher. (e) Not adopted: a fallback or voting ensemble of several models at inference (of F4-final's 34 empties only 3 are non-empty in any other file; a three-model vote needs three LLM passes inside the 30 s limit and the parameter cap, with one Docker test left on Monday).
- **Sunday reserve list** (a cell without a file, or a slot still unused at 21:00): child of the runner-up cell → soup(F4, F4s) → F5-S50 → any other child that passed its pilot → F4-lr-half. At **Sun 21:00** tell the user how many slots are left and what to upload. No slot may expire.

### Monday: 5 slots

Four files on the list at **Mon 00:15 and 07:00**, uploaded on waking (≤ 07:30):

| Slot | File | Answers |
|---|---|---|
| T2-1 | best W2b final (TOP continued once more) | main `final_llm` candidate |
| T2-2 | lane D's `KB` if registered by Mon 00:00 with its gates and C's pass; otherwise the next file in rank | from scratch with cards vs continue (user's request) |
| T2-3 | **best soup** of the winning line: soup of the two W2b seeds, else soup of the two highest-scored files of one line | the most stable candidate |
| T2-4 | the most *different* remaining candidate: W2b arm with SYNTH, lane D's R1/K2 file (registered by Mon 07:30), or the runner-up line continued; among eligible files the one least identical to T2-1..3 (`C2A.json → public_pairwise`) | one more independent direction |
| T2-5 | **held back**: (1) before 12:30, a late file that could plausibly reach `final_llm` + 1.0 (KB may use it if registered before 11:30); (2) B's Docker-source file, only if it differs from its scored file on **more than 3 samples**; (3) if unused at 20:00, the unscored file the user is most curious about (changes nothing in Docker) | |

When candidates outnumber slots: keep the soup, drop the single file of the same line.

**Contested slot:** the file with the largest plausible gain over BEST wins; on a tie, the one least identical to files already scored or listed; then the one whose answer changes what is trained or packaged next. A lane-D file needs C's "pass" (`C2D.json`) before it gets a slot. Record each contested decision in `A2D.json → slot_decisions` (`policy: "v25.1"`).

If the user cannot upload at night, nothing in §3 waits: W2a already runs, and only W2b needs scores (by Sun 10:00; at 12:00 launch W2b from the best evidence available).

## 5. Calendar (VN). A missed line = one Vietnamese line to the user, then keep working.

| Time | Must be true |
|---|---|
| Sat 13:30 | `solution1_llm` + inference contract in `A2B.json` |
| Sat 17:00 | F4syn-c running; F4syn-final public run launched |
| Sat 19:15 | F5-c, F4-c, F5-S50 running; F5-final and F4-final public runs launched |
| Sat 22:00 | F5syn-c running; F5syn-final public run launched; acc18 back with B |
| Sat 23:45 | Sunday list sent (**[v25.1]** every final that is ready; the F4 pair at least) |
| Sun 10:30 | W2a files of the winning line ready |
| Sun 12:00 | W2b running (or "no W2b" written with the reason) |
| Mon 01:30 | W2b finals + soup files ready |
| **Mon 09:00** | `final_llm` written (latest 10:00) |

## 6. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[A]`)
Only for: a public file ready; the daily upload lists (Sat 23:45, Sun 07:30, Mon 00:15, Mon 07:00); a new best public; the answers to Q1–Q3; pilot verdicts of a wave (one line per wave); `solution1_llm` / `final_llm`; a missed calendar line; a blocker. Then keep working in the same turn.
