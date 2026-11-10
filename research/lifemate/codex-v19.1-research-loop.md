> SUPERSEDED by v20. Follow `research/lifemate/codex-v20.md` and `research/lifemate/V20-NOW.md`; this file is history only.

# LifeMate v19.1 — Research loop: never idle, always one step closer to 90

Add-on to `research/lifemate/codex-v19.md` (including §10). Written 10/11/2026 ~09:40 VN. **Where they differ, this file wins.** Save it verbatim as `research/lifemate/codex-v19.1-research-loop.md`, add one line to the top of V19-NOW (`v19.1 research loop governs idle time`), point the schedule to `read research/lifemate/V19-NOW.md, codex-v19.md and codex-v19.1-research-loop.md, then continue`, set the schedule to **every 15 min** if you can, commit. Messages to the user in Vietnamese, ≤ 8 lines, numbers first.

User request (10/11): *"mình muốn liên tục research"* — research must never stop: research → find a direction → short experiment → develop long only after the strict gates pass. No packaging before 14/11 12:00. Do not waste GPU.

---

## 0. Why you keep stopping, and the rule that fixes it

V19-NOW at 09:31 says "Track X cannot scale", "other slots have no preregistered eligible GPU work", and the next actions are all *wait for low-alpha*. That is an empty research queue, not a finished job. A turn that ends only to wait is a bug.

**Rule:** a turn ends only when (a) context is near its limit, or (b) the user must decide something and *every* item in RESEARCH-QUEUE is blocked. Otherwise run the loop in §2 again. Waiting for Kaggle is never a reason to end a turn.

## 1. Re-read of the current state (do not re-litigate)

- BEST a035, public 32.65, A152 35.09. Low-alpha a025/a015 running on acc10 (Track Y).
- GAP-90 conclusion stands: the LLM is the bottleneck (gold text gives only H150 43.7, T100 56.2; 38/40 reviewed failures are model behaviour: missing clarifications, incomplete tasks, argument errors, wrong tools). 11 public-only apps appear in 410/634 public samples. ASR is a secondary ~11-point bucket. Scorer/controller are fine.
- **To get from ~33 to 90 the text model must become ~2× better on behaviour and must know the 11 unseen apps.** Every research item must say how it attacks one of these two.
- Closed list from v19 §1 and §10 stays closed (S1 v2 speed work, NF4/export, contrast15/first-token studies, single-clause prompt rules, PhoWhisper, ASR3, soups, LLM swap, thinking mode, latency-only work).

### 1.1 Correction on F-C44 (planner decision, not a post-hoc gate change by you)

The 40/44 gate measured **teacher yield**, but synthetic-data pipelines (APIGen, ToolACE) never train on raw teacher output: they **keep only trajectories that pass execution + semantic verification and drop the rest**. 34/44 accepted (77 %) is a normal yield. What matters for training is the **precision of the accepted set** and the cost per accepted task.

New pre-registered scale gate for Track X (write it in BOARD before any new run):
1. Accepted-set precision: you manually audit 20 accepted trajectories (hash-selected) against the task text; ≥ 18/20 must be fully correct (right tools, args, clarification behaviour, no unrequested writes).
2. Yield ≥ 60 % after verification (cost control only).
3. All 11 public-only apps represented among accepted tasks.
4. Strengthen the verifier with the 3 observed failure types before scaling: missing retrieval before write, invented values not present in the task/state (e.g. delivery times), unrequested writes.

If 1–3 pass on the existing 34 (after the stronger verifier), Track X may scale **once the user has said yes** to 2,000–5,000 tasks (check V19-NOW / the user's messages; if no yes is recorded, ask once in one short Vietnamese message and keep working on §3 items while waiting — never idle).

## 2. The research loop (run continuously inside one turn)

Keep `research/lifemate/RESEARCH-QUEUE.md`: one line per item = `id | track (B=behaviour, U=unseen apps, A=ASR) | ceiling (pts) | cost | status | next action`. Seed it from §3. Then loop:

1. **Jobs check (≤ 3 min):** poll running Kaggle jobs; collect finished outputs; validate; tell the user if a public file is ready. If a GPU slot is free **and** a queue item has a pre-registered GPU step whose R0/R1 evidence exists, launch it (≤ 4 GPU jobs total). Otherwise launch nothing.
2. **Pick** the top unblocked queue item by ceiling, then by cost.
3. **Work one cycle on it (20–45 min, time-boxed):** read ≥ 2 primary sources (paper + code) or do the CPU analysis/implementation the item needs. No micro-diagnostics that cannot change a decision.
4. **Write the outcome:** 5–10 lines in RESEARCH.md + one line in V19-FINDINGS.jsonl: what you learned, estimated ceiling, and **either** a concrete next experiment with a pre-registered pass rule (§4) **or** "closed because …".
5. **Refill:** if fewer than 6 open items remain, add new ones derived from the latest failure buckets or papers you just read. Every new item must name the bucket it attacks and its ceiling.
6. Update V19-NOW (≤ 12 lines, next 3 concrete actions). Commit only when a real result exists. **Go back to step 1.**

Housekeeping limits: no new verifiers/runbooks beyond what an experiment needs; tests + Ruff for production code only.

## 3. Seed research queue (ranked by ceiling; refill keeps the same spirit)

**U — unseen-app coverage (ceiling ≥ +10)**
- U1. Track X scale-up per §1.1 (verifier hardening → audit → user yes → generate on 3–4 accounts → one ≤ 4 GPU-h pilot: synthetic + train gold complete trajectories, all layers, mixed with base at α ∈ {best α, 0.5}).
- U2. **Teacher-free augmentation on the 11 public-only apps:** read each app's code in `public_test/zaic_tools`, write a small typed task generator per app (templates over the tool schemas + generated states + Vietnamese utterance templates paraphrased by the offline teacher), gold calls built **by program, not by a teacher**, verified by execution. This avoids the teacher-yield problem entirely. Same exclusions as F-C (no public utterances, audio, states, predictions, scores). Covered by the existing ≤ 50-task authorisation for a pilot; scaling needs the same user yes as U1.
- U3. **Held-out unseen-app screen "U11":** 100–150 invented, program-verified tasks on the 11 public-only apps (never trained on) + a renamed-train panel. This becomes the cheap R1 proxy for anything targeting unseen apps (does a035 vs a050 vs a100 rank like public? if yes, use it to pre-screen and save public files).

**B — behaviour (ceiling ≥ +10)**
- B1. **Train-gold augmentation without a teacher:** consistent entity/value swaps in utterance + gold calls + states, re-executed for verification; Hammer-style consistent renaming of apps/tools/params; multiply complete trajectories 5–10×. Explain why this differs from the v15 B1/B2 negative control (more distinct trajectories, not more epochs).
- B2. **Self-training / rejection sampling (STaR, ReST-style):** sample the current model k times on train + synthetic tasks in a sandbox copy of the env, keep only execution-verified complete trajectories, fine-tune on them. Research first: cost on Kaggle T4/P100, expected gain for 3–4B models in tool calling.
- B3. **Clarification & completion behaviour** (largest reviewed sub-buckets: 10 missing/incorrect asks, 9 incomplete tasks): targeted data (contrastive pairs: info present → act; info missing → `sys.ask_missing_info`), and a check whether a loss weight on the final EOS/ask decision helps. Literature: ask-vs-act in tool agents, ToolACE/xLAM clarification data.
- B4. **Preference training on verified pairs (DPO/KTO) from B2 rollouts:** only after B2 has data; one pilot.
- B5. **Plan-then-act / state tracking for multi-call samples** (score 0.53 → 0.09 from 1 to 5 gold calls): inference-only prompt scaffold first on gold text H150; training only if the scaffold helps.

**A — ASR (ceiling ~+5–10, lower priority)**
- A1. Entity/number correction from visible history/tool results showed 0 repairs on A152 — closed. Instead: research n-best / lattice passing (top-k ASR hypotheses into the LLM prompt) and Vietnamese number/date normalisation; CPU estimate first.

**Evidence questions (cheap, answer early because they steer everything)**
- E1. What do top small-model tool-calling systems report as the data size needed to go from ~45 to ~90 on a narrow domain? (APIGen/xLAM, ToolACE, Hammer, BFCL v3 multi-turn, τ-bench small-model results.) Output: a data-size target for U1/U2/B1.
- E2. Is a sandbox copy of the env (for rollouts at training time) and program-generated tasks over the public catalog code clearly within the competition rules? Write the exact rule text; if unclear, put it in the single user question together with the U1 scale request.

## 4. Short experiments → long development (v19 §5 gates unchanged)

- Every experiment is pre-registered in BOARD (hypothesis, bucket, expected direction, pass rule) before launch.
- Cheap screens first: gold-text H150/T100 (behaviour), U3 U11 panel (unseen apps), S2 160-id public slice (disaster switch). A GPU pilot is ≤ 4 GPU-h with checkpoints.
- Promotion to R3/R4 only per v19 §5 (public ≥ BEST + 0.6, replication for +0.6..1.2, knob budgets). Hard dates unchanged: last R3 launch 12/11 12:00, last R4 13/11 12:00, freeze 14/11 12:00.
- GPU discipline: ≤ 4 jobs; each with a one-line justification pointing to cheap evidence; never "because a slot is free". A free slot with nothing pre-registered is fine — the CPU research loop is the work.

## 5. Reporting (Vietnamese, ≤ 8 lines)

Only: a public file is ready (path, what changed, A152, "nộp và báo điểm"); a new BEST; the single user question (U1/U2 scale + E2 rules) with the audit numbers; blocked. Every ~4 hours of research, one short digest is allowed if it contains a new direction with a ceiling ≥ +3 and its first experiment.
