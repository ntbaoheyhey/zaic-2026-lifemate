> **[mới 10/11 06:15 VN] SUPERSEDED: everything v17–v18.4 is replaced by ONE prompt `research/lifemate/codex-v19.md`. Read it now and do its first action (V19-NOW.md, schedule).**

# LifeMate v18.4 — GAP-90: find why top teams score > 90 and we score 32.65

Addendum (10/11 ~06:00 VN). **Overrides v18.3 §4d and becomes the top priority.** Gates (§4b), "no packaging before 14/11", research-first order and the ≤ 4 concurrent GPU jobs rule stay. Messages to the user in Vietnamese.

## 0. Fact
User: **top 10 on the public leaderboard are all above 90.** We are at 32.65. A 3× gap is not closed by tweaks; something in our approach is structurally wrong or weak. Target set by the user: **90**. First find the cause (mostly CPU), then commit GPU to the one or two causes that explain the gap.

What our own numbers already say:
- Gold transcripts (perfect ASR) give only H150 43.7 and **T100 56.2 on samples the model was trained on**. A tool-calling model that cannot reproduce its own training samples is under-trained or mis-trained: this is the first suspect.
- Teacher-forced exact-call accuracy (S1) is only 61 % even with gold history.
- ASR CER 12.9 % (TTS-like audio should allow far lower).
- Training used ~2,272 gold pairs from ~800 sources, LoRA on the last 16 layers only, token caps 6144/8072 while inference prompts are ~8k tokens with MMR demos; base Qwen3.5-4B with α 0.35 beats the full fine-tune on public.
- Prompt ≈ 8k tokens → ~8 s prefill on T4, many samples hit the time budget.

## 1. Investigation (CPU first, start now, write `outputs/handoff/v18/GAP-90.md`)
Answer each with numbers, ≤ 15 lines each:
1. **Leaderboard category** — ask the user once: is the top 10 > 90 in the same "small models (< 6B)" group we submit to? (Do not block on the answer.)
2. **Scorer sanity** — re-derive the official score from the kit (`zaic_tools` README/utils/validate + sample_submission) and compare with `src/lifemate/evaluate.py`: state canon, fuzzy fields (token F1 > 0.6?), rejected calls counted, `sys.ask_missing_info` handling, order of calls, history calls not re-submitted. Check that our submission writer emits exactly `env.get_tool_calls()` and the final `env.get_state_hash()` and nothing from history. Any mismatch here could explain a large gap — check first.
3. **Why T100 (seen samples) scores only 56:** take the T100 failures; for each, compare the training target vs the inference prompt render (same system prompt? same tools subset? demos present at inference but not in training? truncated in training? same chat template/tool format?). Count failures by cause: prompt/format mismatch, truncation, controller (repeat guard, soft deadline, call budget, ask/finish rules), decoding, genuine model error.
4. **Is the task deterministic enough for 90?** Read 40 H150 gold-text failures by hand: is the gold derivable from transcript + context + tool results? Classify: model reasoning error, controller cut-off, ambiguous gold, needs info we drop (e.g. history, user_profile, location, current_time).
5. **Controller audit:** how often do soft deadline, min-generation budget, repeat guard, call budget, C1/C19 rules or the "ask terminates" rule end a sample early on gold text (no time pressure on gold?). Simulate on recorded traces.
6. **ASR ceiling:** CER per sample type; are errors concentrated in names/numbers? What CER do Qwen3-ASR-0.6B full fine-tune recipes reach on synthetic/TTS Vietnamese? (paper/code check).
7. **What a > 90 system likely looks like** (literature + reasoning, 45 min): small models reaching > 90 on narrow tool-calling domains do it with large synthetic, domain-matched training data (APIGen/xLAM, ToolACE, Hammer), full or all-layer fine-tuning, short prompts (only the installed tools, no long demos), and an executor loop that feeds tool results back. Compare item by item with ours.

Deliver GAP-90.md with a ranked table: cause | evidence | points it explains | fix | cost | first cheap test.

## 2. Likely fix tracks (only after §1 confirms them; each goes through the R0–R5 ladder and §4b gates)
- **F-A Scorer/format bug fix** (if §1.2 or §1.3 finds one): highest priority, usually CPU only.
- **F-B Train/inference alignment:** same prompt at train and inference (installed tools only, no or fixed demos), no truncation, all-layer LoRA (r ≥ 64) or full fine-tune, 2–3 epochs with early stopping on H150; pilot ≤ 4 GPU-h on a subset first.
- **F-C Synthetic data at scale:** generate thousands of tasks over the **train catalog and the public catalog's tool schemas/apps code (`public_test/zaic_tools`)**, executed in the real zaic_tools with generated states, teacher = largest model that fits Kaggle (e.g. Qwen3-14B/32B 4-bit) offline; verify trajectories by execution. **Never use public_test.jsonl utterances, public audio, public_test_environment states or public predictions.** Rule check first: write what the competition rules say about using the public tool catalog/code and teacher models for training data; if unclear, stop and ask the user before generating.
- **F-D Short-prompt inference:** installed tools only + 0–2 demos → prefill 8k → ~2–3k tokens, removes most time-budget stops.
- **F-E ASR:** stronger ASR fine-tune (all 1545 + history audio, more epochs, augmentation) if §1.6 shows CER can drop a lot.

## 3. Reporting
Tell the user (Vietnamese, ≤ 8 lines) when GAP-90.md is ready: the top 3 causes with the points they explain and the fix you propose to run first. Then proceed on the top fix through the ladder without waiting, unless it needs a rule decision (F-C) — then ask.
