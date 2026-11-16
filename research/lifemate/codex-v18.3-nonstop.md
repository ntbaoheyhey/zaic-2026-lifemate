> **[mới 10/11 06:15 VN] SUPERSEDED: everything v17–v18.4 is replaced by ONE prompt `research/lifemate/codex-v19.md`. Read it now and do its first action (V19-NOW.md, schedule).**

# LifeMate v18.3 — Never idle, but spend GPU only on proven directions

Addendum to v18 / v18.1 / v18.2 (revised 10/11 ~05:40 VN after user feedback). **Where they differ, this file wins.** Messages to the user in Vietnamese. Deadlines: Solution #2 recommendation by 15/11 18:00, official 16/11 23:59.

User intent, verbatim meaning: *while Kaggle runs, do other useful work instead of waiting; keep the old stance that only directions proven feasible get long training; find more papers to optimise the pipeline; do everything possible to raise the score.* GPU is **not** to be burned just because accounts are free.

## 0. What we know (BOARD `6425102`)
Public vs α (base + α·Δmain200): **0.35 → 32.65 (BEST)**, 0.50 → 31.51, 0.60 → 31.42, 0.70 → 30.10, 0.85 → 30.10, 1.00 → 29.81. Lower α is better so far; the peak may be below 0.35. a035 has 13 public T4 timeouts (C19 2–4) that must be explained before the 14/11 packaging. Soup is closed (125 empty).

## 1. Work rules
- **Order of work (user 10/11): research → find a direction/solution → short experiment → only if it passes every gate, focus development on that direction.** Research is the default activity, not a filler.
- **Never sit waiting for Kaggle.** While any job runs, work through the CPU/research queue (§3). Check jobs between items. Do not end a turn while a §3 item is open; `sleep` ≤ 8 min only when §3 is truly empty.
- **GPU budget discipline:** at most **4 GPU jobs running at once** across all accounts. A new GPU job needs a written one-line justification in BOARD that points to cheap evidence (public trend, CPU analysis, paper + S1 v2, or a pilot). No job "because a slot is free".
- **Long training (> 4 GPU-h) only after a pilot or cheap screen shows the direction works** (v18.1 §3 unchanged). Full-data retraining only for a component that already won on public.
- Stuck soup jobs on acc3/acc4: ignore them; they end at Kaggle's 12 h limit (the user may stop them in the Kaggle web UI). Do not guess session IDs.
- Report to the user only: public file ready, new BEST, blocked.

## 2. GPU queue (small, evidence-backed; inference/weight arithmetic only unless a pilot passed)
1. **α 0.25 and 0.15** on public634 with A152 guard in the same notebook (2 jobs). Justification: monotone public trend. If 0.25 beats 0.35, try 0.20 or 0.30 once; stop when the curve turns.
2. **a035 timeout check:** the ~40 public ids that timed out or hit `generation_budget_stop`, run with a035 and C19 weights in one short notebook; compare generated tokens/steps (needed for Solution #2).
3. (No packaging GPU work before 14/11 — see §3.1.)
4. Anything else (layer-wise α, demo budget, T1 at low α, merging methods) only after §3 research produces a concrete proposal with cheap evidence, max 1 such probe at a time.

## 3. CPU / research queue (this is where idle time goes; work it continuously)
1. **No Solution #2 packaging yet (user 10/11):** do not build images, bake weights or export tars before 14/11 12:00 — it wastes Mac disk while the pipeline is still improving. Only keep a short text checklist of packaging steps in RESEARCH.md. Solution #1 stays the safety net.
2. **Label-free analysis a035 vs C19 vs a050 on public:** ids changed empty→calls, unseen-app tool usage, calls per sample, generated tokens, timeouts by app, ask_missing_info rate. 10 lines in RESEARCH.md: what lower α changes and what that suggests next.
3. **Error analysis on A152 for a035 with labels** (census like v17, but compare a035 vs C19 per bucket): which buckets improved, which got worse. This tells which pipeline part to attack next.
4. **Paper research to optimise the pipeline** — time-box 45 min per question, ≥ 2 primary sources (paper + code if possible), write in RESEARCH.md: idea, source, why it fits our failure buckets, expected gain, cost (CPU / inference / GPU-h), and a cheap test. Questions, in order:
   a. choosing the mixing ratio / layer-wise scaling without an OOD labelled set: WiSE-FT, model soups, LiNeS (arXiv 2410.17146), TIES (2306.01708), DARE (2311.03099);
   b. small-LLM tool calling on unseen APIs: Hammer function masking (2410.04587), ToolACE, xLAM/APIGen, Gorilla/BFCL error analyses — what helps zero-shot schema reading at inference time (tool description formatting, schema simplification, tool retrieval/top-k);
   c. reducing wrong tool choice (biggest census bucket) at inference: tool retrieval/re-ranking before generation, plan-then-act prompting for small models, constrained decoding of tool names;
   d. empty/premature-stop behaviour in function-calling models;
   e. Vietnamese ASR error robustness for downstream NLU (n-best, text normalisation, entity correction from tool results) — only ideas runnable without retraining.
   Keep a ranked list of the top 5 proposals in RESEARCH.md; the top one feeds §2.4.
5. **S1 v2**: when it finishes, report minutes per model and whether it ranks a035 > a050 > a070 like public. If yes, use it (cheap) to pre-screen §2.4 ideas; if no, drop it.
6. Unit tests + Ruff for any new production code; one commit per real result.

## 3b. Graduation path: from idea to long training to final pipeline (mandatory, in this order)

Every idea climbs the same ladder; it stops at the first rung it fails. Nothing skips a rung.

| Rung | What | Cost | Pass rule |
|---|---|---|---|
| R0 Paper/CPU | Proposal in RESEARCH.md with source + CPU evidence (replay, census, label-free diff) | 0 GPU | Plausible gain on a measured failure bucket |
| R1 Cheap screen | S1 v2 (if it ranks like public) or S2 160-id slice as disaster switch | ≤ 0.5 GPU-h | Not worse than BEST on ORIG; better on RN for training ideas |
| R2 Probe | Inference-only / weight-arithmetic change, or a **training pilot ≤ 4 GPU-h** with checkpoints, then public634 + A152 guard (pilot weights mixed at the current best α) | 2–6 GPU-h | public ≥ best + 0.4, A152 ≥ BEST − 1.5 |
| R3 Long training | Only for a training recipe whose pilot passed R2. Train to the planned step count once (no extra epochs), checkpoints at 50/75/100/125 %, then **re-tune α on public** (≤ 3 values around the current best) | ≤ 20 GPU-h | best checkpoint × α ≥ R2 public + 0.4 |
| R4 Full-data | Retrain the R3 winner on all 1545 sources with the same steps-per-example ratio and the same α; checkpoints kept | ≤ 20 GPU-h | public ≥ R3 result − 0.3 (else keep the R3 model) |
| R5 Pipeline | Bake the winning weights (α applied) + ASR + controller into Solution #2; container CPU e2e exit 0, exact-package A152 + public634 within 1.0 of the candidate, timeout explanation, MD5/SHA, SUBMIT.md | ~6 GPU-h | user submits |

Hard dates (VN): last R3 launch **12/11 12:00**; last R4 launch **13/11 12:00**; R5 freeze **14/11 12:00** with whatever is best then (currently a035). If a rung would miss its date, skip to R5 with the current BEST — never risk the package.
Each rung's result goes on BOARD in one row (id | rung | change | public | A152 | decision). Inference-only winners (α, prompt, demo policy) go straight from R2 to R5.

## 4b. Hardened gates for continuous testing (user 10/11: "gate phải đủ khó")
Testing many ideas against one public set lets noise through (one public sample = 0.16 points; repeats of near-identical configs differ by ~0.3). Therefore, in addition to §4:
1. **Pre-registration:** before any GPU run, write in BOARD the hypothesis, the failure bucket it targets, the expected direction and the exact pass rule. No changing the rule after seeing the result.
2. **Promotion margin +0.6 public** (was +0.4) **and** A152 ≥ BEST A152 − 0.7 (one sample) **and** no new empty/timeout regression beyond S2's disaster limits.
3. **Replication for small wins:** a gain between +0.6 and +1.2 must be confirmed by one independent signal before it is promoted: either a neighbouring setting in the same direction also beats BEST (e.g. α 0.25 and 0.30 both above 32.65), or A152 delta ≥ +0.66 (one sample net), or S1 v2 agrees. Gains > +1.2 promote directly.
4. **Knob budget:** at most 3 public tries per knob (α, demo budget, layer-wise schedule…) and at most 4 public tries per research direction. A direction that has not passed after its budget is closed and written up; it may only reopen with new evidence (new paper/CPU analysis).
5. **Training gate:** a pilot (R2) passes only if pilot × best α beats BEST by the margin in 2 **and** S1 v2 RN (unseen-tool simulation) is not worse than BEST's. R3/R4 inherit the same margins.
6. **Stacking:** two promoted changes are combined and re-measured once; the combination must beat the better single by ≥ +0.3, else keep the single.
7. **Final pick (14/11):** the candidate must be ≥ BEST on public and must not be below Solution #1 on A152; ties go to the simpler, already-measured configuration.

## 4c. Big-bet priority (user 10/11: tired of +0.1 steps)
The gate is a filter, not a target: raising the pass margin to +5 would only reject everything. Instead, **choose ideas by ceiling**:
- Every research proposal states an estimated ceiling (points recoverable on public, from census bucket sizes / oracle numbers: tool-set oracle ≈ +10 on gold, ASR ≈ +10, unseen-app gap A152 35.1 vs public 32.65).
- **≥ 60 % of GPU and research time goes to ideas with ceiling ≥ +3 public**; small tweaks (α fine steps, demo budget) get the rest.
- Current big bets to research first: (1) tool retrieval / schema re-formatting so a small model reads unseen tools better (inference-only); (2) T1 function-masking training mixed at low α; (3) ASR entity/number correction from tool results and context without retraining; (4) a plan-then-act or verify-before-write controller for multi-call samples (score falls from 0.53 at 1 gold call to 0.09 at 5).
- A big bet that passes R2 with ≥ +1.2 goes straight to R3 development.

## 4. Base decision rule (v18 §1; §4b above tightens it and wins)
Promote at public ≥ best + 0.4 with A152 ≥ BEST − 1.5 and no execution errors. Timeouts on T4 are reported, not gating, except Solution #2 needs the §2.2 explanation. Up to 5 public files/day are available; use them for evidence-backed variants only.
