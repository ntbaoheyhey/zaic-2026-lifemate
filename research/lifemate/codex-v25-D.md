# LifeMate v25-D: tool cards + environment-reward self-training (lane D of 4)

> **v25.1 merged (Sat 14/11/2026 21:30 VN, user-approved slot plan).** §4 rewritten: KB keeps T2-2; R1/K2 compete for T2-4; Sunday slots closed to D; a tool-cards model ships only if ≥ 1.0 above the best no-cards file; scores after Mon 09:00 do not count. Marked **[v25.1]**. Nothing that is running restarts. Plan (Vietnamese): `research/lifemate/ke-hoach-10-luot-nop.md`.

Written by the reviewer on **Sat 14/11/2026 15:45 VN** after the user asked for a fourth lane; **updated 16:20 VN: arm KB added (user request: also try the full recipe from the base model with cards, no pilot gate before launch); acc5 added.** Evidence and reasoning (Vietnamese): `research/lifemate/kiem-chung-huong-rl-v25.md`. You are a **new Codex session with no history**: §0 is your onboarding, do not re-derive it. The user re-pastes this same file (or "read research/lifemate/codex-v25-D.md and follow it") after every restart; §R tells you where to continue. Every future change is edited into this file.

**Lanes.** A = LLM training, public files, `PUBLIC.md`, the ranked upload list, the final LLM choice. B = ASR close-out and **Docker packaging** (S1 = the 52.35 stack tonight, S2 = the final stack Monday). C = Docker rehearsal tests, label-free comparison of public files, leak reviews, reproduction dossier. **D (you) = two new LLM levers that nobody has tried: (K) detailed per-tool documentation ("tool cards") in the prompt, (R) self-training on rewards from the tool environment.** Nobody touches another lane's files, jobs or accounts. A, B and C keep running; nothing of theirs restarts.

Repo `~/Documents/ChatGPT/zaic`. Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[D]`.**

**Goal.** The user's target is public > 90; BEST is 52.35. Nothing measured supports 90 by Monday, so aim for the largest public gain that can still ship. **When polish and a chance of a higher score conflict, take the chance.** Only four floors hold: never weaken B's safety Docker S1; no test data in any training input or prompt; α1 only; the freeze (final choice Mon 09:00, no Docker rebuild after Mon 18:00).

## Why these two levers (read once; do not redo the literature search)

| Lever | Evidence | What it means here |
|---|---|---|
| **K. Tool cards** | Hsieh 2023 (arXiv 2308.00675): documentation alone lets a model use unseen tools, worth more than demonstrations. DRAFT, ICLR 2025 (arXiv 2410.08197): documentation rewritten **from what the tool actually does when called** lifts ToolBench 37 → 51 and RestBench-Spotify 28 → 70, and transfers across models. EasyTool (arXiv 2401.06201). | Our prompt = one generic rule block + the organisers' schema, whose descriptions are a few words (`grocery.add_to_cart`: "Thêm vào giỏ"). 410/634 public samples install an app absent from train; the private test may add more. Per-tool documentation has never been tried here (the closed "prompt tweaks" were single generic clauses). Largest error bucket on dev with gold text: wrong arguments, then extra calls, wrong tool, missing read. |
| **R. Environment-reward self-training** | ReST-EM (arXiv 2312.06585): sample → keep what passes a binary check → fine-tune → repeat beats fine-tuning on human data alone. ToolRL (2504.13958) and Tool-N1 (2505.00024) show RL > SFT, **but** from the base model on 8–32 large GPUs. The controlled study on Qwen3 0.6–32B (arXiv 2609.17848, 9/2026): SFT+LoRA best in-distribution 15/18; GRPO < 1 point better on transfer; **SFT→GRPO no consistent benefit**. Unsloth: GRPO on a T4 only with short prompts. | Our metric is machine-checkable (state hash, then call F1), so rewards are free on train and synthetic tasks. **Do not build GRPO**: no evidence it helps after SFT, and it does not fit a T4 with our prompt lengths. Do the cheap form: sample in ToolEnv, keep rewarded trajectories, continue SFT. Expect 0 to +2. K is the main bet; R is second. |

---

## R. Resume (every start, every restart, after every autocompact)

1. Save this file verbatim as `research/lifemate/codex-v25-D.md`; first line of `outputs/handoff/v22/D-NOW.md`: "v25-D active".
2. Read in this order, nothing else: this file → `outputs/handoff/v22/D-NOW.md` → `A2D.json` (`released_to_D`, `top_llm`, `slot_decisions`) → `C2D.json` (`cards_review`, `data_review`, `hard_examples`) → `outputs/handoff/kaggle-concurrency.json` → your open claims (`session` `V25D`) in `outputs/handoff/kaggle-claims.json` → last 15 lines of `RESULTS.jsonl` → the bottom of `PUBLIC.md` (read only).
3. Check every open claim on Kaggle (`scripts/job_status.py`), collect what finished, then continue with the **first step in §3 whose DONE file is missing** (`outputs/handoff/v22/v25D-<step>.done`). Never redo a step with its DONE file.
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/D-NOW.md and research/lifemate/codex-v25-D.md §R, then continue". Pause any other schedule.

---

## 0. Onboarding (facts; do not re-derive)

### 0.1 Competition
- Zalo AI Challenge 2026, LifeMate: Vietnamese voice → ASR → LLM agent → tool calls executed on a simulated app environment (`ToolEnv` from the kit's `zaic_tools`). Output per sample: the executed calls + `env.get_state_hash()`. **A sample with a non-empty gold scores 0 unless the final state hash matches; then it scores the F1 of the calls** (unordered one-to-one matching; fuzzy text fields need token-F1 > 0.6). Gold empty → only an empty call list scores. `sys.ask_missing_info(tool_name, params)` is a scored call that changes no state.
- Final ranking = **private test** (20–23/11) run by the organisers from our Docker; Docker frozen **Mon 16/11/2026 23:59 VN**. The catalog arrives with the test and may contain apps and tools nobody has seen.
- Data kit at `~/Downloads/train+public_test` (`LIFEMATE_DATA_ROOT`): train 1,545 labelled samples (46 apps, 147 tools); public 634 unlabelled samples (36 apps, 122 tools), 410 of them install one of 11 apps absent from train (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker; 34 tools).
- Limits: LLM < 5B, total < 6B params, offline, context 16,384 tokens, **30 s per sample on the grader (1× RTX 5090)**. Public files are made on Kaggle T4 with a 50 s watchdog; always report the count of samples > 30 s.

### 0.2 The stack you build on
- **BEST public 52.35** = LLM **F5-c1646 α1** (Qwen3-4B-Instruct-2507 + LoRA r64) + ASR **W-PL all5036 e4** + ASR memory fix `4166941f`. File `outputs/public/v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl`: 53 empty, 60 final asks, 0 timeouts@50 s, 14 T4 samples > 30 s.
- **The exact inference contract of that file is `outputs/handoff/v22/A2B.json → inference_contract`** (commit `742a8687`, renderer `src/lifemate/prompt_render.py`, agent `src/lifemate/native_agent.py`, greedy, seed 2026, 256 new tokens per turn, 10 turns, native controller flags, tool execution path, pinned packages). `A2B.json → solution1_llm` has the adapter slug and hashes. **Everything you make keeps this contract except the one new option in K1.**
- Prompt today: system = `baseline_agent.SYSTEM` (edited in `native_agent.SYSTEM`) + `CURRENT CONTEXT` JSON; history turns; the user turn "YÊU CẦU CUỐI CẦN THỰC HIỆN:" + transcript; the installed apps' tool schemas go through the chat template's `tools=`. Thinking is off.
- Recipes (A's, as data in `configs/v22-arms.json`, trainer `scripts/v22_training.py`): F3 = gold + ASR-noisy copies; F4 = F3 + 700 program rows for new apps + masked tool names, LR 2.5e-5; **F5 = F4 data at LR 5e-5**; F5syn = F5 + synthetic rows ≤ 30 % (C's 49–50 pinned batches, 114k rows for the 34 new tools, replayed on ToolEnv, ≈ 30 % with ASR-noise copies; pins in `outputs/handoff/v22/datasets.json`).
- A is running tonight: finals of F5, F4, F4s, F5syn, then continuations (F5-c, F4-c, F5-S50, F4syn-c, F5syn-c). **F5syn-c and F5-c are your no-cards twins.** A's hard-example run (F5-c1646, gold text, 5,000 synthetic sources; `A2C.json → hard_example_run`) gives per-row pass/fail for free.
- Self-checks (collapse alarms only, they do **not** rank models; only public does): A152@50 (152 dev sources with audio), H20@50 (gold text), SYNTH_HOLD@50. Measure them exactly as A does (`scripts/v21_selected.py`, A's eval kernels; read `--help` and one of A's recent launch plans under `outputs/kaggle/v23a-*/launch/`).
- **Rule of the house: evaluation labels and final states are never uploaded to Kaggle.** Kaggle produces predictions/trajectories; scoring happens on the Mac CPU by replaying in ToolEnv. Training targets (train gold, synthetic gold) are on Kaggle as A already does.

### 0.3 Where things are
| What | Where |
|---|---|
| Bus | `outputs/handoff/v22/`: `D-NOW.md` (yours, ≤ 14 lines, overwrite, write before you act), `D2A.json`, `D2B.json`, `D2C.json` (yours), `A2D.json`, `C2D.json` (theirs, read only), `RESULTS.jsonl` (append, `session:"D"`), `PUBLIC.md` (A's; append rows only for your own files), `datasets.json` (record your pins) |
| Code | new worktree `.worktrees/laneD`, branch `codex/lifemate-v25-d` created **from the current head of `codex/lifemate-train`** (A's training code; `git worktree list`). Mirror how `.worktrees/train` links `outputs`, `models`, `.venv`. Commit only there. Never edit files in A's, B's or C's worktrees |
| Kaggle | `kaggle/accounts.local.json` → `~/.kaggle-accN`; claim lock `outputs/handoff/kaggle-claims.lockdir` + `kaggle-claims.json` before every push, claims `"session": "V25D"`; helpers `scripts/kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`, `v22_training.py`, `v208_public.py` (public runner), `v21_selected.py`. Read `--help` before writing code; arms are data |
| Catalogs | `<LIFEMATE_DATA_ROOT>/train/train_tools_catalog.json`, `…/public_test/public_test_tools_catalog.json` |
| Synthetic data | `outputs/handoff/v22/synth/` + C's generator, fixtures and banks (C's worktree, read only); pins in `datasets.json`, `C2A.json → synth_batches` |
| Mac | shared, ≈ 250 GiB free, floor 80 GiB; B builds Docker tonight (≈ 40 GiB). Your new files ≤ 5 GB; delete your own `kaggle/jobs/v25d-*` staging after each successful push; no local checkpoints |

---

## 1. Rules

- **Autonomy, no stopping.** You decide launches, retries (≤ 3 diagnosed attempts per job) and order. Ask the user only for: money, sharing outside the group, a rule question, a safety block. A message is never the end of a turn. "Waiting" is not a state while a §3 step is runnable; otherwise sleep ≤ 15 min and re-check. Collect finished jobs within 30 minutes.
- **No test data, ever.** Training rows, tool cards, examples, word lists and rules are built only from: the two tool catalogs (schemas and the organisers' descriptions, as the synthetic generator already uses them), `ToolEnv` behaviour on **program-invented fixtures**, and **train** labels. Never from public/private requests, audio, transcripts, environment states, our public predictions, or anything under `C/analysis-public/`. Run `scripts/c_check_no_public_leak.py` (C's script, read `--help`) on every cards file and every training pack; record the receipt.
- **Pilot first (user rule).** Every arm's first checkpoint is its pilot with the criterion written in `D-NOW.md` before launch; fail → stop, free the account, one RESULTS line `metric:"pilot_verdict"`. No separate pilot jobs when the first checkpoint can serve.
- **Kaggle sessions.** After D0 writes `outputs/handoff/kaggle-concurrency.json`, you may run as many concurrent GPU sessions per account as it records (expected 2), **only on your own accounts**, when live quota ≥ the remaining hours of everything running on that account + the new job + 1.0 h and all of it ends before your next deadline. Use both T4s of a session whenever you have two shards. Until the file exists: one session per account.
- **Public files are measurements, slots are A's.** Make a file whenever it answers a question; register it in `D2A.json → candidates[]`; A assigns portal slots (§4). Every file: kit-validated 634 lines, a `PUBLIC.md` row (path, LLM, ASR, cards version, empties vs 53, final asks vs 60, timeouts@50, count > 30 s, sha256), and its twin named.
- One RESULTS line per measurement `{session:"D", time, checkpoint, arm, metric, value, empty, asr, job}`.
- Tests: targeted tests for changed code on every commit; the full suite once before you hand the hook to B.
- Safety: Kaggle resources private + shared with the group "Zalo AI Challenge 2026"; never commit data, audio, weights, predictions, secrets, account ids or absolute paths; never cancel or overwrite another lane's job; no merge to main, no force-push, no Docker, no upload to the portal or Drive.

---

## 2. Accounts (yours once A writes the release in `A2D.json → released_to_D`; A must collect its own job first)

| Account | Free from (VN) | Quota left (approx.) |
|---|---|---|
| acc7 | Sat ≈ 17:30 (after F4-lr-half) | ≈ 19 h |
| acc14, acc16 | Sat ≈ 18:30 (after D3, D4) | ≈ 18.5 h each |
| acc9 | Sat ≈ 21:30 (after D1-seed2) | ≈ 18 h |
| acc5 | Sat ≈ 17:30 (after D5 control) | ≈ 19 h, **reserved for KB segment 1** |

If a release is missing 30 min after the job's end time, write `D2A.json → account_request` and one `[D]` line to the user ("nhờ dán vào phiên A: đọc D2A.json"). Need more? Ask A the same way; A has ≈ 250 GPU-h on 14 accounts. **acc13 never.** Budget ≈ 92 GPU-h on five accounts: K-P1 1.5, K-P2 1.5, each public file 3.2, each continuation arm ≤ 8–10, KB ≈ 21, R sampling ≤ 8. **If accounts or hours collide, the order is K1 > KB > K0 > R.**

---

## 3. The work (DONE files `outputs/handoff/v22/v25D-<step>.done`)

### D0. Start (≤ 45 min, CPU; the Kaggle probe as soon as acc7 is released) → `v25D-D0.done`
1. Worktree, bus files, `D-NOW.md`, the schedule. Add to the `AGENTS.md` of **your** worktree: "v25 (user, 14/11): the one-job-per-account lines below are superseded by research/lifemate/codex-v25-D.md §1".
2. **Kaggle concurrency probe** (on acc7, the first minutes you hold it): push two tiny GPU kernels one after the other (`nvidia-smi`, sleep 240 s). Record in `outputs/handoff/kaggle-concurrency.json`: `{gpu_batch_concurrent: 1|2, evidence: push responses and statuses, quota_before, quota_after, measured_at}`: was the second push accepted, did both reach RUNNING with a GPU, how does the quota API count them. If the second push is rejected the limit is 1: write that; nothing else changes. One `[D]` line with the result (A and B wait for this file).
3. Patch **your worktree's** `scripts/kaggle_claims.py → eligible_accounts`: an account is eligible while its busy claims < `gpu_batch_concurrent`, and quota ≥ remaining estimates of its busy claims + the new hours + 1.0 (the old `+ 3` margin is dropped). Targeted test. A and B make the same patch in their own worktrees.

### K1. Tool cards v1 (Sat 16:15 → 20:30, CPU) → `v25D-K1.done`
**Mechanism (small, option-gated, shared by training and inference):** one function `apply_tool_cards(tools, cards)` in `src/lifemate/` that returns the tool specs with the card text merged into the tool's `description` and into parameter `description`s. It is called at the single place where the tool list for a sample is built, so the training renderer and the agent see identical text (`render_pair` parity must keep passing). New option `tool_cards` (path + sha256) in the run spec; **`None` = byte-identical prompts to commit `742a8687`** (test this on 50 train samples). A card applies only if the tool name **and** the sha256 of its canonical `parameters` schema match what the card was written for; otherwise the organisers' text is used unchanged (unknown private tools therefore behave exactly as today). If a sample would exceed 16,384 tokens, drop cards (largest first) before anything else is truncated.

**Card content** (Vietnamese, same register as the organisers' descriptions; ≤ 400 characters of tool text + ≤ 80 per parameter; ≤ 2,000 added tokens for the p95 sample: measure and report p50/p95/max prompt tokens with and without cards):
- when to use it: the user intents and typical spoken phrasings; what it is **not** for and which sibling tool is (search vs add vs checkout; get vs set);
- flow: reads required first and which returned field feeds which argument (`product_id` ← `grocery.search`), calls that normally follow;
- arguments: where each value comes from (user words, a context field, a read result), exact format (ISO-8601 with offset, integer without separators, enum meaning), units, what to do when the user did not say it (omit the optional argument; never invent);
- when to call `sys.ask_missing_info` instead (which required arguments cannot be inferred) and when the right answer is no call;
- at most one tiny invented example for tools whose use is not obvious from the above. **Examples use invented entities and are never a train row verbatim.**

**How to write them (DRAFT-style: facts, not guesses):**
1. New-app tools (34): call each tool in `ToolEnv` on C's invented fixtures; record what it returns, which inputs validation rejects, which calls are no-ops; read the solvers in C's generator for the intended flows. Write only what you observed or what the schema states.
2. Old tools: mine **train** gold labels (exclude the 152 dev sources, see K-P1): per tool, how often each optional argument is present and under which wording, value formats, the read that precedes it, ask patterns. Put a convention in a card only if it holds in ≥ 90 % of its train occurrences (≥ 5 occurrences).
3. Order of writing: (a) the ≈ 10 train apps most frequent in the dev-152 gold calls, enough to launch K-P1 by 17:30; (b) the 34 new-app tools; (c) the remaining old tools present in the public catalog (88 old tools in total there); (d) train-only tools if time remains (not required: card dropout covers them).
4. File `data/tool_cards/cards-v1.json` (`{tool, schema_sha256, text, params{…}, sources[]}`) + `scripts/v25_check_cards.py`: every tool exists in a catalog, hashes match, every example call passes the kit validator, length budgets hold, the leak script passes. Freeze v1 by **20:30** with its sha256; later edits are v2, never in place.
5. `D2C.json → cards_review_request` (path, sha256, your leak receipt). C answers in `C2D.json → cards_review` within 45 min. **No portal slot is requested for a cards file before C's verdict is "pass"**; GPU work does not wait for it.

### K-P1. Does documentation help on tools the model was never trained on? (launch Sat ≈ 17:30 on acc7, ≤ 1.5 GPU-h) → `v25D-KP1.done`
The clean test of the idea, with labels, without spending a portal slot: **base model** (Qwen3-4B-Instruct-2507, no adapter, same agent and contract), **gold text**, the 152 dev sources; run A = organisers' descriptions, run B = cards (from step 3a). Score on the Mac.
**Pass: B ≥ A + 3.0 points, empties not higher by more than 5.** Report the split by error type if cheap. Fail → the idea has no support even where it should be strongest: close K0, K1 and the cards part of the Sunday wave (one `[D]` line) and put their hours on R. **KB still runs: the user decided on 14/11 to try it without waiting for a test.** Pass → continue.

### K-P2 + K0. Cards at inference on the BEST model (Sat 20:30 → 23:30) → `v25D-K0.done`
- **K-P2** (≤ 1.5 GPU-h): F5-c1646 α1 with cards-v1 at inference only: A152@50, H20@50, SYNTH_HOLD@50 vs the same checkpoint without cards (A's recorded numbers; re-measure the parent only if its panel pins differ). **Pass: A152 ≥ parent − 1.0, SYNTH_HOLD ≥ parent − 1.0, empties ≤ parent + 3, no new timeouts.**
- **K0 public file** (launch at 20:30 in parallel, do not wait for K-P2: GPU is plentiful): F5-c1646 α1 + cards-v1 + `B2A.json → asr_final` + memory fix, public runner, 50 s watchdog, two shards. Twin = the 52.35 file. Ready ≈ 22:30–23:30.
- K-P2 pass + C's review pass → `D2A.json → candidates[]` entry `K0` asking for **CN-4**. K-P2 fail → keep the file as a measurement, do not ask for a slot.

### K1-train. Continue the BEST model with cards (launch Sat ≤ 21:00, ≤ 8 h, ends ≤ Sun 05:00) → `v25D-K1train.done`
- Arm **K1**: init = F5-c1646 α1 exact state (or `A2D.json → top_llm` if A names a better-scored one by then; do not wait for it); data = **exactly the F5syn recipe** (F5 pools + SYNTH re-sample ≤ 30 % from the pinned batches; same noise pools, same pins as A's W2a) **rendered with cards-v1 and card dropout 0.3** (each tool's card is dropped independently with probability 0.3 per row, fixed seed, so the model stays able to work from the organisers' text alone); fresh cosine, peak LR 2.5e-5 (half of F5's), short warm-up, checkpoints every 720 sources, exact state saved. Leak check and 5 rendered rows inspected before launch; pins in `datasets.json`.
- **Pilot = first checkpoint (≈ 1.5 h), measured with cards on:** A152@50 ≥ parent − 1.0, empties ≤ parent + 2, SYNTH_HOLD ≥ parent − 2.0 and ≥ 91.8, 0 new timeouts. Also measure it once with cards off (robustness to unknown tools): A152 ≥ parent − 3.0. Fail → stop.
- Public file from the **final** checkpoint (cards on), ready ≈ Sun 07:30; also from the first passing checkpoint if an account would otherwise idle. Twin = A's F5syn-c / F5-c files. `D2A.json → candidates[]` entry `K1` asking for **CN-5**.

### KB. The full recipe from the base model with cards (user request; launch Sat ≤ 21:00, ≈ 21 h in two segments, ends Sun ≈ 18:30) → `v25D-KB.done`
The user wants the brother's order tried literally: start from the untouched base model with the tool cards in the prompt from the first step. It launches as soon as cards-v1 is frozen, **whatever K-P1 says**, and never delays K1.
- **Arm KB**: init = Qwen3-4B-Instruct-2507 (base revision pinned in `A2B.json`), new LoRA r64 with the same target modules and merge path as the shipped adapter; data = **one stage with the complete F5syn mix** (gold + ASR-noisy copies + the 700 program rows + masked tool names + SYNTH ≤ 30 %, same pins as K1), rendered with cards-v1 and card dropout 0.3; one cosine schedule over the whole budget with the peak LR and warm-up of the recorded stage that started from the base model (read it from `A2B.json → A_training_reproduction` / C's dossier chain; do not invent a new one); total budget = the number of sources the chain base → F5-c1646 consumed if that fits, capped at ≈ 10,000 sources (≈ 21 h at the current ≈ 480 sources/h). Checkpoints every 720 sources, exact state saved.
- **Segments** (a Kaggle session ends at 12 h): segment 1 on **acc5**, Sat ≤ 21:00 → Sun ≈ 08:30 (≤ 11.5 h); collect, then segment 2 on **acc7** (or any account of yours with ≥ 11 h) from exact state, Sun ≈ 09:00 → 18:30. The cosine is defined over both segments at launch.
- **Alarms, not gates** (there is no parent to compare a from-scratch run with): stop only on NaN/inf loss, or if at the end of segment 1 A152@50 (cards on) is below F5-c1646's A152 − 20. Record A152@50, H20@50, SYNTH_HOLD@50 at the end of each segment, cards on and cards off.
- **Public file** from the final checkpoint (cards on, `asr_final` + memory fix), ready Sun ≈ 21:00. Twin = K1 (same data and cards, continued from the 52.35 model): KB vs K1 answers "from scratch or continue". Register `KB` in `D2A.json → candidates[]` for **slot T2-2 (Mon 00:05)** when final A152@50 ≥ F5-c1646's − 5.0 and empties ≤ F5-c1646's + 10; otherwise keep it as a measurement and tell the user in one `[D]` line.
- If KB's public score is the highest of all files Monday morning it is a `final_llm` candidate like any other (contract delta: `tool_cards` only).

### R1. Environment-reward self-training (Sat 21:30 → Sun 12:00) → `v25D-R1.done`
1. **Sampler** (reuse A's hard-example kernel path; add sampling options): checkpoint F5-c1646 α1, per task 1 greedy + 3 samples (temperature 0.8, top-p 0.95, seeds recorded), one fresh ToolEnv per rollout, actual calls and final state hash logged. Tasks:
   - all train sources **with the cross-fit ASR transcripts** (the noisy pool pinned in `datasets.json`: each clip transcribed by an ASR fold that never trained on it) and, for the same sources, gold text;
   - 3,000 synthetic sources stratified over the 34 new tools, **taking first the rows the model failed** in A's hard-example run (`A2C.json → hard_example_run`, or C's pack in `C2D.json → hard_examples`), with gold text and with C's ASR-noise copies.
   Kaggle produces trajectories only; score every rollout on the Mac with the same scorer as A152 (state hash, then F1). Use two sessions per account if D0 allows; cap 8 GPU-h.
2. **Report first** (`outputs/handoff/v22/v25D-R1-rollouts.md`): greedy score per pool; share of tasks where greedy fails but ≥ 1 sample scores 1.0 ("fixable"); share where all four fail; by app and by error type.
3. **Gate: ≥ 300 fixable tasks.** Below that the signal is too small: close R with one `[D]` line and put the accounts on K.
4. **Pack RFT-1:** for fixable tasks the rewarded sampled trajectory (shortest if several) ×3; for all-fail tasks the gold trajectory ×2; nothing for tasks greedy already solves. Rendered exactly like the parent's rows (with cards + dropout if K-P1 passed, else without). Mix 1:1 with the parent's normal F5syn recipe. Leak check; `D2C.json → data_review_request`.
5. **Arm R1:** init = the best-scored checkpoint available at launch (`A2D.json → top_llm`, else F5-c1646), peak LR 2.5e-5, ≤ 6 h, pilot gate as K1. Public file from the final → `D2A.json → candidates[]` entry `R1` (Monday slot).

### W. Sunday wave (launch Sun ≤ 13:00, every arm ends ≤ 23:00) → `v25D-W.done`
Read Sunday's scores in `PUBLIC.md`. TOP = the checkpoint with the highest public score at launch (`A2D.json → top_llm`).

| Evidence | Arms (each ≤ 10 h, pilot gate as K1) |
|---|---|
| K0 or K1 beats its twin by ≥ 0.5 public | **K2** = TOP continued with cards (+ RFT-1 rows if R passed its gate), half TOP's LR; **K2s** = the same, seed 2 (for a soup with K2). If a cards-v2 fixes observed problems (C's diffs, failed dev cases), K2 uses v2 |
| Cards neutral (within ± 0.5) | K2 only, plus an R1 continuation if R1's file is not yet scored |
| Cards lose by > 0.5 and R passed its gate | R2 = TOP + RFT-1 without cards |
| Both closed | No wave. Offer your accounts to A in `D2A.json → released_to_A` |

Public files from finals (and soup(K2, K2s), uniform, same code path as A's soup) ready **Mon ≤ 01:30** → `D2A.json → candidates[]` asking for **T2-4** (**[v25.1]** was T2-3; registered by Mon 07:30, §4).

### H. Hand-over for packaging (Sun ≤ 12:00 if K is alive; final Mon 08:30) → `v25D-H.done`
- `D2B.json → tool_cards_hook`: your commit, the function and call site, the cards file + sha256, the `tool_cards` option, the tests proving (i) option off = byte-identical prompts, (ii) schema-mismatch and unknown tools fall back, (iii) overflow drops cards first. B integrates it default-off on Sunday so a Monday swap is "weights + cards file".
- For every candidate in `D2A.json`: checkpoint slug/version, sha256, α1, ASR used, cards version or `null`, the **inference contract delta** against `A2B.json → inference_contract` (only `tool_cards` may differ), traces path. A copies the chosen one into `A2B.json → final_llm`.
- `D2C.json → dossier_inputs`: how cards were written (sources, scripts, seeds), the RFT sampling and filtering recipe, data pins, leak receipts.
- After `final_llm` (Mon 09:00–10:00): no new training unless a file of yours can still score ≥ `final_llm` + 1.0 before Mon 12:30 (A's late-challenger rule). Answer A, B, C within 30 min. Final Vietnamese summary: each arm, its gates, its public score, what was learned.

---

## 4. Portal slots (A owns the list; 10 left: 5 Sunday, 5 Monday)

**[v25.1] Rewritten** (user-approved plan `research/lifemate/ke-hoach-10-luot-nop.md`). Sunday's five slots go to A's four finals and one continuation: K0 and K1 are closed, so CN-4 and CN-5 are no longer open to you.

| Slot | Your candidate | Condition |
|---|---|---|
| T2-2 (Mon, uploaded on waking ≤ 07:30) | KB = the full recipe from the base model with cards (the user's requested measurement) | final A152@50 ≥ F5-c1646's − 5.0, empties ≤ + 10, C review pass, registered in `D2A.json → candidates[]` by **Mon 00:00**. If late: the held-back slot T2-5, if registered before **Mon 11:30** |
| T2-4 (Mon ≤ 07:30) | best of K2 / soup(K2, K2s) / R1 / R2 | pilot pass, registered by **Mon 07:30**; competes with A's remaining candidates: A picks the file with the largest plausible gain that is least identical to the other Monday files. A late one may take T2-5 before 12:30 |

- **Shipping bar for a tool-cards model:** it becomes `final_llm` only if its public score is **≥ 1.0 above the best no-cards file**: it changes the Docker inference path and the portal gives one Docker test per day. A no-cards file of yours (R1) competes on equal terms with A's.
- A score that arrives after **Mon 09:00** cannot enter `final_llm`; after **12:30** nothing changes Docker. Plan the Sunday wave so every file you want scored is registered by Mon 07:30.

If a condition fails, A keeps its own file for that slot. Never ask the user to upload: A sends the list.

## 5. Calendar (VN). A missed line = one Vietnamese line to the user, then keep working.

| Time | Must be true |
|---|---|
| Sat 16:30 | worktree, bus, schedule; cards for the first ≈ 10 train apps in progress |
| Sat 17:45 | concurrency file written; K-P1 running |
| Sat 19:30 | K-P1 verdict |
| Sat 20:30 | cards-v1 frozen, review requested; K0 public run and K-P2 launched |
| Sat 21:00 | K1 training running; **KB segment 1 running on acc5** |
| Sat 22:00 | R sampler running |
| Sat 23:45 | K0 file ready, K-P2 verdict, candidate registered |
| Sun 04:00 | R rollouts scored, gate decided, R1 launched or R closed |
| Sun 07:30 | K1 final public file ready |
| Sun 09:00 | KB segment 2 running |
| Sun 12:00 | hook handed to B; R1 file running or ready |
| Sun 13:00 | Sunday wave running (or "no wave" with the reason) |
| Sun 21:00 | KB public file ready, candidate registered or the reason written |
| Mon 01:30 | wave files ready |
| Mon 08:30 | candidates complete in `D2A.json` |

If you start later than Sat 16:15, shift only the Saturday lines by the delay; the Sunday and Monday lines do not move.

## 6. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[D]`)
Only for: the concurrency result; K-P1 and K-P2 verdicts; cards frozen; each public file ready (path, twin, empties vs 53); KB's two segment results; the R gate; pilot verdicts of a wave (one line per wave); a missed calendar line; a blocker; the end. Then keep working in the same turn.
