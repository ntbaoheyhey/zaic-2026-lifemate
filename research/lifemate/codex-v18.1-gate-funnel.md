> **[mới 10/11 06:15 VN] SUPERSEDED: everything v17–v18.4 is replaced by ONE prompt `research/lifemate/codex-v19.md`. Read it now and do its first action (V19-NOW.md, schedule).**

> **[mới 09/11 20:45 VN] Read `research/lifemate/codex-v18.2-unblock.md` NOW: it overrides v18/v18.1 (W1 public files tonight, cancel W1/soup S1, S2 = disaster switch, S1 v2 rewrite, no idle accounts).**

# LifeMate v18.1 — Screening funnel: kill bad ideas cheaply, train full only for winners

Addendum to `research/lifemate/codex-v18.md` (user request 09/11 ~09:05 VN). Where they differ, **this file wins**. Messages to the user in Vietnamese.

## 0. Why
07/11–09/11 used ~108 Kaggle GPU-h: B1+B2 ~69 h with no BEST change, 19 v17 variants ~23 h for public +0.13. Every idea went straight to a 1.5–2 h A152 or a 3–4 h public run, or to a 20 h training. From now on an idea must pass cheap gates before it gets expensive compute.

## 1. New finding to act on first: the empty outputs are an immediate-EOS behaviour
C19 public: **71/73 empty outputs are a single generated token (EOS) at step 0**, model_output `""`; 52 of them have an unseen app installed. On A152, 8 of 16 empties are correct (gold empty) and 8 are wrong. Some public empties are true no-action requests (self-cancellation, "giữ nguyên lịch"), many are actionable. This is a decision threshold problem, not a prompt problem.

**E1 — Calibrated first-token decision (no training).** At step 0 only: compute p_eos = P(EOS as first token) and p_call = P(`<tool_call>` as first token). Stop with zero calls only if p_eos > τ; otherwise start the turn with `<tool_call>` forced and decode normally (`sys.ask_missing_info` remains a valid call). Calibrate τ with the S1 scorer below on train gold (gold-empty vs non-empty first decisions, H150 + T100 + A152 gold text), choose τ at the point where wrongly removed true empties ≤ 1 per 150. One global τ only.

## 2. The funnel (every candidate goes through it in order; stop at the first failure)

| Gate | What | Cost | Pass rule |
|---|---|---|---|
| **S0 CPU replay** | Post-processing / grounding rules replayed on recorded traces of BEST (existing practice) | minutes, no GPU | changed-correct > changed-wrong on gold panels |
| **S1 Teacher-forced scorer** (new, build today) | No ToolEnv, no generation loop. For each gold step of each trajectory (prefix = system + tools + demos + history + previous gold calls/results), score the model: (a) next tool name argmax correct, (b) exact arguments under greedy decoding of that single call, (c) first-token EOS decision vs gold empty. Panels: **ORIG** = H150 + A152 gold text; **RN** = the same samples with app, tool and parameter names consistently renamed (e.g. `contacts.search` → `addr_book.lookup`, enum values untouched, descriptions untouched) to simulate unseen apps. | ~15–25 min on one T4 per model | vs main200: RN tool-acc +2 pp or better (or exact-arg +2 pp), ORIG not worse than −1 pp |
| **S2 Label-free public slice** (new) | Fixed slice of 160 public ids, 110 with an unseen app installed (choose once, by id hash, before looking at outputs). Full pipeline. Report only label-free numbers: empty count, ask count, unseen-tool call rate, schema rejections, timeouts. | ~35 min on one account | empty ≤ BEST's on the same slice, rejections and timeouts not worse |
| **S3 A152 audio** | existing | ~1.5–2 h | v18 regression guard (A152 ≥ BEST −1.5, empty ≤ BEST +2, timeouts ≤ 3) |
| **S4 Public634** | existing 2 × 317 | ~2 × 1.7 h | v18 promote rule (public ≥ best +0.4) |

Which gates apply:
- Weight changes (W1 α, soups, T1 checkpoints): S1 → S2 → S3+S4 in parallel.
- Inference policy (E1, D1): S1 (E1 calibration) or S2 (D1) → S3+S4.
- ASR (A3): CER + name-slot screen on A152 audio (existing, cheap) → S3 → S4.
- W1 runs already launched may finish; also score their weights with S1 so the funnel is validated against real public numbers (S1/S2 should rank W1 variants in the same order as public; report this agreement once).

## 3. Training rule (replaces T1/F1 in v18)
- **No training job above 4 GPU-h unless a pilot passed S1.** Pilot = 60 updates with the candidate recipe (T1 function-masking + ASR-text inputs), compared with main200 on S1 ORIG and RN. If the pilot is not ahead on RN, T1 is closed.
- A pilot that passes → train to the ckpt200-equivalent step count once (no extra epochs), then S2 → S3 → S4.
- **Full-data retraining (all 1545 sources) only for a component that already passed S4.** ASR full retrain is allowed once A3 passes S3. LLM full retrain only if a T1 checkpoint passed S4 and quota ≥ 20 h remains; deadline to launch 13/11 08:00.
- B1: stop now. No further GPU for B1/B2 lines.
- **Checkpoint policy (user request, every training job incl. pilots, ASR and full-data runs):** save the LoRA adapter (+ optimizer state for resume) at **50 %, 75 %, 100 % and 125 %** of the planned step count (for a full-data LLM run the 100 % mark = ckpt200 × 1545/911 source ratio), plus every 12 h boundary. Copy every adapter to the Mac under `models/ckpt/<run-id>/step-<n>/` with a manifest line (run, step, data, sha256) before the Kaggle session ends; never delete one before the final submission. Selection among checkpoints: S1 on all of them (cheap), then S2/S4 only on the best two. If the 100 % checkpoint of a full-data run underperforms, fall back to 75 %, or to the split-data model, or apply W1 α < 1 to it — no retraining.

## 4. Order of work today
1. Build S1 (reuse existing renderer `prompt_render.py`/`native_agent.build_messages` and the gold trajectories already used for training; the RN rename must apply identically to schema, demos, history calls and targets). Unit test that RN renaming keeps gold trajectories valid against a renamed catalog.
2. S1 on main200, base (α=0), W1 α variants → compare with W1 public when it arrives.
3. E1 calibration with S1, then S2 → S3 + S4.
4. Fix the S2 slice ids and run BEST on it once as the reference.
5. Keep ≥ 3 accounts busy; S1 jobs are short — batch several models in one notebook.

**Accounts (09/11 09:30 VN):** acc7 joins the launch pool now (T053 ended in ERROR, no running job, 18.0 h quota left per `outputs/handoff/v18/live-acc7-20261109-091720.json`); do not touch or delete old T053/T048 notebooks. **User decision 09/11 09:26 VN: all accounts acc1–acc8 belong to the team and may be used, including acc5 (20.4 h left) and acc7.** This overrides every earlier "never touch acc5 / acc7" rule. Still use the claim lock, never cancel or delete a job/notebook someone else started (check the account has no RUNNING job before launching), and keep notebooks private + shared with the group.

BOARD gets two new columns: S1 (ORIG / RN) and S2 (empty / unseen-tool rate).
