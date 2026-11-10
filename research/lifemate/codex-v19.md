> SUPERSEDED by v20. Follow `research/lifemate/codex-v20.md` and `research/lifemate/V20-NOW.md`; this file is history only.

# LifeMate v19 — One prompt to the end: find the 3× gap, fix the root cause, ship the best

You are the **single** LifeMate Codex session for Zalo AI Challenge 2026. Written 10/11/2026 ~06:00 VN. **This prompt replaces v17, v18, v18.1, v18.2, v18.3 and v18.4 completely** and governs until the end. Older prompt files are history only. Work in the repo root on branch `codex/lifemate-autopilot`.

**First action:** save this file verbatim as `research/lifemate/codex-v19.md`; create `research/lifemate/V19-NOW.md` (≤ 12 short plain lines); point the single hourly (or shorter) schedule to `read research/lifemate/V19-NOW.md and research/lifemate/codex-v19.md, then continue`; pause any other LifeMate schedule; commit. Read V19-NOW + this prompt at the start of every turn and after every autocompact.

Repo prose English. **Every message to the user in Vietnamese**, short, numbers first.

---

## 1. Where we are (verified 10/11)

- **BEST = W1-a035**: Qwen3.5-4B weights `base + 0.35·(main200 − base)` + ASR2 (Qwen3-ASR-0.6B ckpt792) + C1+C19 controller + MMR demos (2048-token budget). **Public 32.65**, A152 35.09 (12 empty, 1 timeout), 13 public T4 timeouts.
- Public vs α: 0.35 → 32.65, 0.50 → 31.51, 0.60 → 31.42, 0.70 → 30.10, 0.85 → 30.10, 1.00 → 29.81. Lower α is better: the fine-tune helps format but hurts generalisation.
- **Public catalog has 11 apps that train never has** (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker; 34 tools); 410/634 public samples install one. A152/H150/T100 come from train and cannot see this.
- **User: the public top 10 are all above 90, in the same small-model (< 6B) group as us.** We are at 32.65. A 3× gap is structural, not a tuning problem. **Target: 90.**
- Our own warning signs: gold transcripts give only H150 43.7 and **T100 56.2 on samples the model was trained on**; teacher-forced exact-call accuracy (S1) 61 %; ASR CER 12.9 %; main training used ~2,272 gold pairs from ~800 sources, LoRA on the last 16 layers, token caps 6144/8072, while inference prompts are ~8k tokens with MMR demos (~8 s prefill on T4); score falls from 0.53 (1 gold call) to 0.09 (5 gold calls).
- Closed, do not reopen without new evidence: v17 single-clause prompt rules (mean −0.8), PhoWhisper/PhoASR, Qwen3-ASR-1.7B (over 6B with Qwen3.5-4B), ASR3 continuation, E1 EOS threshold, D1 demo filters, soup main200+B1 (125 empty), B1/B2 epochs, LLM swap, thinking mode, latency-only work.
- **Solution #1** (pipeline-03, MD5 `eb5b48adc6dee6e68baa821c4ddecfbd`, `outputs/release/pipeline-03/SUBMIT.md`) is the safety net. The solution submission portal is **not open yet** (user 10/11); do not ask about it again — when it opens, the user submits the best ready package (Solution #1 now, Solution #2 after 15/11).
- Kaggle: **all accounts acc1–acc10 belong to the team and may be used** (acc9/acc10 still lack access to the private model sources → share the sources with them or upload copies). Never cancel a job someone else started; stuck soup jobs on acc3/acc4 end by themselves at 12 h.

## 2. Working principles (user's rules, in priority order)

1. **Research → direction → short experiment → only if it passes every gate, develop it.** Research is the default activity, not a filler.
2. **Never sit waiting for Kaggle.** While jobs run, work the CPU/research queue (§6). Check jobs between items. Do not end a turn while a runnable item exists; `sleep` ≤ 8 min only when truly nothing is runnable.
3. **GPU discipline:** at most **4 GPU jobs at once**; each new job has a one-line pre-registered justification in BOARD pointing to cheap evidence. Never launch "because a slot is free". Long training (> 4 GPU-h) only for a direction whose pilot passed the gates.
4. **Priority by ceiling:** ideas that can explain ≥ +10 points first, then ≥ +3, then small tweaks (only when nothing bigger is runnable).
5. **No packaging, image builds, baked weights or tar exports before 14/11 12:00** (Mac disk). Keep only a text checklist.
6. Less paperwork: one commit per real result; BOARD one row per variant; V19-NOW ≤ 12 lines; no new verifiers/runbooks.

## 3. Phase A — GAP-90 root-cause investigation (start now, CPU; target done by 10/11 14:00)

Write `outputs/handoff/v19/GAP-90.md`. Each item: numbers, ≤ 15 lines, ends with "points this explains" and "cheapest test".

A1. **Leaderboard category: answered by the user (10/11 05:40 VN): the > 90 teams are in the same "small models (< 6B)" group.** So > 90 is reachable under our constraints; the gap is in our approach.
A2. **Scorer and submission sanity (most important, first):** re-derive the official rules from the kit (`zaic_tools` README, `utils.canon/state_hash`, `validate.py`, `sample_submission.jsonl` with its three cases: done / missing info / out of scope) and compare with `src/lifemate/evaluate.py` and our submission writer: fuzzy fields, canonical strings, rejected calls, `sys.ask_missing_info` semantics, call order, history calls not re-submitted, exact `env.get_tool_calls()` + final `env.get_state_hash()`. Also verify on 20 public rows that our `state_hash` equals a fresh replay of our `tool_calls` on the original state. Any mismatch can be worth tens of points.
A3. **Why seen samples fail (T100 56):** for every T100 failure compare the training target render with the inference prompt render (system prompt, tool list/subset, demos present at inference but not in training, truncation, chat template, tool-call format). Count failures by cause: render mismatch, truncation, controller cut-off, decoding, genuine model error.
A4. **Controller audit on gold text:** how often do soft deadline, min-generation budget, repeat guard, call budget, C1/C19 rules or "ask terminates" end a sample early or change calls? Replay on recorded traces.
A5. **Is 90 reachable on this data?** Read 40 H150 gold-text failures by hand: is gold derivable from transcript + context + history + tool results? Classify: model error, controller, ambiguous gold, information we drop (history, user_profile, location, current_time).
A6. **ASR ceiling:** CER by sample type; names/numbers share; what Qwen3-ASR-0.6B full fine-tunes reach on clean/TTS Vietnamese (paper/code).
A7. **What > 90 systems look like** (45 min literature): small models scoring > 90 on narrow tool-calling domains use large domain-matched synthetic data (APIGen/xLAM, ToolACE, Hammer function masking arXiv 2410.04587), all-layer or full fine-tuning, short prompts (installed tools only, few or no demos), execution feedback. Compare item by item with ours.

Deliver a ranked table: cause | evidence | points explained | fix | cost | first cheap test. Tell the user the top 3 (≤ 8 lines). Then go straight to Phase B on the top cause.

**While Phase A runs, the only GPU work allowed (pre-registered):** (1) α 0.25 and 0.15 on public634 + A152 guard in the same notebook; (2) a035 timeout check on the ~40 public ids that timed out or hit `generation_budget_stop` (a035 vs C19 weights, tokens/steps per sample); (3) S1 v2 (logits-only scorer, see §5) finishing on acc9.

## 4. Phase B — fix tracks (each climbs the ladder in §5; order set by GAP-90)

- **F-A Scorer / format bug** (if A2 or A3 finds one): CPU fix, then public immediately. Highest priority if found.
- **F-B Train/inference alignment + proper fine-tune:** identical prompt at train and inference (installed tools only; no demos or a fixed small demo set), no truncation (fit the prompt instead), all-layer LoRA (r ≥ 64) or full fine-tune, all gold pairs, early stopping on H150; mix with base by α afterwards and re-tune α on public. Pilot ≤ 4 GPU-h on a subset first.
- **F-C Synthetic data at scale:** thousands of tasks over the train catalog **and** the public catalog's tool schemas and app code (`public_test/zaic_tools`), executed in the real zaic_tools with generated states, teacher = largest model that runs on Kaggle (e.g. Qwen3-14B/32B 4-bit), trajectories verified by execution; Hammer-style consistent renaming of tools/params for generalisation. **Never use public_test.jsonl utterances, public audio, public_test_environment states, public predictions or scores as data.** Before generating anything, write what the competition rules say about using the public catalog/code and teacher models; **if not clearly allowed, ask the user and wait for a yes on this track only.**
- **F-D Short-prompt inference:** installed tools only + 0–2 demos (≈ 2–3k tokens instead of 8k): cuts prefill and time-budget stops; test on base, a035 and any F-B model.
- **F-E ASR:** stronger fine-tune (all train + history audio, more epochs, speed/noise augmentation) only if A6 shows a large CER drop is realistic; plus entity/number correction from tool results without retraining.
- **F-F Controller for multi-call samples:** plan-then-act / explicit state tracking / verify-before-write, only if A4/A5 show the controller or multi-step reasoning is a top cause.
- Small tweaks (α fine steps, layer-wise α à la LiNeS arXiv 2410.17146, demo budget) only when no bigger track has a runnable step; max 3 public tries per knob.

## 5. Gates and the ladder (all ideas, no skipping)

| Rung | What | Cost | Pass rule |
|---|---|---|---|
| R0 Research/CPU | Proposal in RESEARCH.md: source, failure bucket, estimated ceiling, cost, cheap test; CPU evidence (replay, census, render diff) | 0 GPU | plausible gain on a measured bucket |
| R1 Cheap screen | **S1 v2** (logits-only, one forward pass per gold trajectory, no generation/ToolEnv/watchdog, prefix reuse, ≤ 25 min per model; metrics: tool-name accuracy, teacher-forced exact call, gold-token NLL, step-0 EOS decision; panels ORIG = H150+A152 gold and RN = same with consistently renamed apps/tools/params) and/or **S2** 160-id public slice as disaster switch (reject only if empty > ref + 6, timeouts > ref + 4, any execution error, schema rejections > ref + 2) | ≤ 0.5 GPU-h | not worse than BEST on ORIG; better on RN for training ideas. Use S1 v2 for selection only if it ranks a035 > a050 > a070 like public |
| R2 Probe | inference/weight-arithmetic change, or training pilot ≤ 4 GPU-h with checkpoints, mixed at the best α; public634 + A152 guard | 2–6 GPU-h | promotion rule below |
| R3 Long training | only a recipe that passed R2; planned steps once, checkpoints at 50/75/100/125 % (+ every 12 h), adapters copied to `models/ckpt/<run>/step-<n>/` with manifest; then re-tune α on public (≤ 3 values) | ≤ 20 GPU-h | best checkpoint × α beats the R2 result by the promotion margin |
| R4 Full data | retrain the R3 winner on all 1545 sources (+ verified synthetic data if F-C passed), same steps-per-example and α | ≤ 20 GPU-h | public ≥ R3 − 0.3, else keep R3 |
| R5 Pipeline | from 14/11 12:00 only: bake winner + ASR + controller; container CPU e2e exit 0; exact-package A152 + public634 within 1.0 of the candidate; timeout explanation; MD5/SHA-256; SUBMIT.md | ~6 GPU-h | user submits Solution #2 |

**Promotion rule (hardened, pre-registered):**
1. Before any GPU run, write in BOARD: hypothesis, bucket, expected direction, exact pass rule. Never change the rule after seeing the result.
2. Promote when public ≥ BEST + **0.6**, A152 ≥ BEST A152 − 0.7, no execution errors, S2 disaster limits respected.
3. Gains between +0.6 and +1.2 need one independent confirmation (a neighbouring setting also beats BEST, or A152 net +1 sample, or S1 v2 agrees). Gains > +1.2 promote directly; a big-bet gain ≥ +1.2 at R2 goes straight to R3.
4. Budget: ≤ 3 public tries per knob, ≤ 4 per research direction; then close it unless new evidence appears.
5. Combining two promoted changes: re-measure once; keep the combination only if ≥ better single + 0.3.
6. Never hand-edit predictions, never tune per id, never use public outputs or scores as training data or demos. Tuning a few global knobs on public aggregate is allowed.
7. Up to **5 public files/day**; use them for pre-registered variants only. A file is ready → tell the user at once (path, what changed, A152, "nộp và báo điểm"); record the score when reported.

## 6. Queues (work them continuously)

**GPU queue (≤ 4 running, top first, each pre-registered):** α 0.25/0.15 → a035 timeout check → S1 v2 validation → the top GAP-90 fix at R1/R2 → second GAP-90 fix → R3/R4 for passed recipes → small tweaks.

**CPU/research queue (whenever a GPU job is running):**
1. Phase A items not yet done.
2. Implementation + unit tests for the next fix track (render alignment, short prompt, data generator, scorer fix).
3. Label-free diffs of every new public run vs BEST (empty→calls, unseen-app tool use, calls/sample, generated tokens, timeouts by app).
4. Labelled census of A152/H150 for the current BEST vs the previous BEST: which buckets moved.
5. Literature, 45 min per question, ≥ 2 primary sources (paper + code if possible), 5–10 lines each in RESEARCH.md with estimated ceiling: weight-space mixing (WiSE-FT, model soups, TIES 2306.01708, DARE 2311.03099, LiNeS); unseen-API tool calling (Hammer, ToolACE, xLAM/APIGen, BFCL error analyses); wrong-tool reduction (tool retrieval/re-ranking, schema formatting, constrained tool-name decoding, plan-then-act for small models); empty/premature stop in function calling; Vietnamese ASR robustness and entity correction. Keep a ranked top-5 proposal list.
6. Packaging checklist (text only) for 14/11.

## 7. Calendar (VN) — hard dates

| When | Must be done |
|---|---|
| 10/11 by 14:00 | GAP-90.md + top 3 causes to the user; α 0.25/0.15 measured; timeout check done |
| 10/11 evening | top fix at R1/R2 (pilot or inference change) launched; F-C rule check written (ask user if unclear) |
| 11/11 | R2 results for the top 2 tracks; ≥ 3 public files; promote per §5 |
| **12/11 12:00** | last R3 (long training) launch |
| **13/11 12:00** | last R4 (full-data) launch |
| **14/11 12:00** | freeze the best configuration (currently a035); start R5 packaging |
| 15/11 18:00 | Solution #2 recommendation to the user: path, MD5, description, numbers; or keep #1 |
| 16/11 | buffer for packaging fixes only; official deadline 23:59 |

If a rung would miss its date, skip it and keep the current BEST; never put the package at risk.

## 8. Rules that never change

- LLM < 5B, total models < 6B, context ≤ 16,384, 30-second per-sample watchdog, offline inference, deterministic decoding, exactly one real ToolEnv per sample, every actual call submitted (`env.get_tool_calls()` + final `env.get_state_hash()`).
- No labels, gold transcripts, final states or `state.json` in any agent input; grounding only from what the sample can see (context, history, tool results).
- Kaggle claim lock; datasets and notebooks private and shared with group **"Zalo AI Challenge 2026" (Editor)**, verified after push. Mac: one model job at a time (`mac-model.lockdir`), disk ≥ 60 GiB free; keep BEST, Solution #1 and all retained checkpoints.
- Never merge into or push to the default branch; never force-push. You never upload to Drive, submit on the portal, spend money or share outside the group — the user does those.

## 9. Reporting (Vietnamese, ≤ 8 lines, only when it matters)

Report when: GAP-90 top 3 causes are ready; a public file is ready; BEST changes; a rule decision is needed (F-C); you are blocked; the 15/11 Solution #2 recommendation. Format: result/number first → what the user must do (exact path) → what runs next.

## 10. Course correction (10/11 ~09:00 VN, after reviewing GAP-90 and BOARD) — this section wins over the rest

GAP-90 is good work and its conclusion stands: the gap is model behaviour (incomplete multi-step tasks, clarifications, wrong tools) plus unseen-app coverage, not scorer or controller bugs. B1/B2 already showed that "all-layer + all train pairs + no demos" alone does not help. But since then the time went into **micro-diagnostics that cannot move the score**: S1 v2 kernel profiling (FLA/bmm probes), the NF4 export probe, contrast15 preference analyses. Stop these now.

1. **Closed:** S1 v2 speed engineering (use S2 + public instead), NF4/export probes, contrast15 and similar first-token preference studies, further timeout micro-analysis beyond the one a035-vs-C19 diagnostic.
2. **Two tracks only, in parallel:**
   - **Track X (big bet, ceiling ≥ +10): F-C synthetic data.** Finish pilot44 today. If it passes its pre-registered gate, ask the user in one message for permission to scale (target 2,000–5,000 verified tasks over the train catalog + the 11 public-only schemas/code, generated states, Qwen3-14B teacher, execution + semantic verification, same exclusions). After a yes: generate on 3–4 accounts in parallel, then **one** training pilot ≤ 4 GPU-h on synthetic + train gold (complete trajectories, all layers), mix with base by α ∈ {0.35, 0.5}, run public634 directly. Pass → R3/R4 by the hard dates.
   - **Track Y (cheap, inference/weight only):** collect the low-α run; if α < 0.35 wins, that is the new base for Track X mixing. Then F-E entity/number grounding from visible history/tool results (CPU replay first).
3. **Anti-stop:** every turn must end with (a) at least one GPU job running for Track X or Y, or a written reason why none can run, and (b) the next 3 concrete actions in V19-NOW. If a turn would end only to wait, keep working on Track X code (generator, verifier, training data builder) instead.
4. Report to the user only: pilot44 result + scale request, a public file ready, a new BEST, blocked.
