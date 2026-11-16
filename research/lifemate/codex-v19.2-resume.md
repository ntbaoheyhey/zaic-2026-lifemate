> SUPERSEDED by v20. Follow `research/lifemate/codex-v20.md` and `research/lifemate/V20-NOW.md`; this file is history only.

# LifeMate v19.2 — Resume after pause: collect, cut waste, start the unseen-app data track

Add-on to `research/lifemate/codex-v19.md` (+ §10) and `codex-v19.1-research-loop.md`. Written 10/11/2026 ~12:40 VN after an independent audit. **Where they differ, this file wins.** This message is the user's explicit "continue": the 09:37 pause is lifted. Save this file verbatim as `research/lifemate/codex-v19.2-resume.md`, also commit `codex-v19.1-research-loop.md` (it is still untracked), put one line at the top of V19-NOW (`v19.2 resume governs; v19.1 research loop governs idle time`), re-enable ONLY the single v19 schedule (every 15 min if possible; keep the 14 legacy schedules paused), point it to `read V19-NOW.md, codex-v19.md, codex-v19.1-research-loop.md, codex-v19.2-resume.md, then continue`. Messages to the user: Vietnamese, ≤ 8 lines, numbers first.

Principles unchanged: research → direction → short experiment → long training only after strict gates (public ≥ BEST+0.6, pre-registration, attempt caps). No packaging before 14/11 12:00. Do not burn GPU. Prefer large-ceiling directions.

---

## 0. Audit result (independent check, 10/11 12:30 VN) — do not re-litigate

- Since the 09:37 pause **nothing ran on the Mac side**: v19.1 was never ingested, no RESEARCH-QUEUE.md exists, ~3 hours lost. The two Kaggle jobs were left running unmonitored.
- Verified correct: BEST a035 public 32.65 / A152 35.093463; public alpha curve 1.0→29.81, 0.85→30.10, 0.7→30.10, 0.6→31.42, 0.5→31.51, 0.35→32.65 (monotone: less fine-tune = better public); F-C44-grounded `local-audit.json` = 34/44 accepted, 11/11 apps, 44 replays, 0.39 GPU-h; failure mix 6 missing_required_read, 5 intent_write_mismatch, 4 effect_mismatch (overlapping; 10 tasks).
- 05:44–09:37 spent five GPU launches and most wall time on closed-value diagnostics (S1-v2 runtime/stage/bmm probes, NF4 export, contrast15). Useful outputs: GAP-90, timeout diagnostic, F-C pilot, low-alpha launch. §10 closures stand; nothing in this list may be reopened.
- **F-C reference convention needs one check:** in train gold, `sys.ask_missing_info` is the FIRST call in 60/217 asking samples and comes after ≥1 read in 157/217. So "ask without a read" is not always wrong. 6/10 grounded rejections are exactly this. Derive the rule from train gold (when is a read done before asking? e.g. a read is done when its result is needed to know what is missing) and encode that rule in the verifier and in program-generated golds. Do not guess.

## 1. First 45 minutes, in this order

1. Refresh acc10 (`v19-w1-low-alpha-01`) and acc9 (`v182-s1v2-reference-t1-02`).
2. **Cancel acc9 S1-v2 reference if still running.** S1-v2 already failed its runtime gate three times and is closed by §10; its result cannot select a model. Record the cancel; free the account.
3. If low-alpha is complete: collect a025/a015, verify provenance, 634 IDs, zero fills, A152 guard; prepare both public files and send the user ONE message: paths + A152 + "nộp 2 file và báo điểm".
4. **Pre-registered conditional (write in BOARD now, before the scores arrive):** if public is strictly monotone a015 > a025 > a035 and a015 ≥ 33.25, that is new evidence for one more public probe **a000 = base + current pipeline (C1+C19+ASR2)**, same A152 guard, one file, no further alpha after it. Otherwise the alpha track closes for good.
5. Create `research/lifemate/RESEARCH-QUEUE.md` from v19.1 §3 with the priorities in §2 below, then run the v19.1 loop continuously.

## 2. Priorities for the research loop (highest first)

The alpha curve is the strongest signal we have: training on the 1,545 train samples hurts the unseen-app public set. The big ceiling is **data that covers the 11 public-only apps (410/634 public samples) with correct behaviour**, not more knobs.

**P1. U2 teacher-free program-generated tasks (main bet, start now).** Per app in the 11 public-only apps: typed generator over the tool schemas + generated states + Vietnamese templates; gold calls built by program, executed for verification; clarification/read-before-ask conventions copied from the train-gold rule in §0. No teacher yield problem. Pilot ≤ 50 tasks (already authorised): pass = 50/50 execute, all 11 apps, manual audit 18/20 natural & correct. Also generate templates for ask vs act and multi-step (B3/B5 buckets).

**P2. U3 "U11" held-out panel (needed to save public files).** 120 program-verified tasks on the 11 apps, never trained on. First use: does it rank a100 < a050 < a035 like public? If yes, it becomes the cheap R1 screen for every unseen-app experiment. Cost: CPU + ≤ 0.5 GPU-h inference.

**P3. F-C teacher track (U1) as a complement to U2,** under the v19.1 §1.1 yield gate: harden verifier with the §0 read-before-ask rule + invented values + unrequested writes, re-verify the existing 44, then the hash-selected 20-of-accepted audit (≥ 18/20). Teacher output is used for utterance diversity/paraphrase; program/verifier decides gold.

**P4. B1 train-gold augmentation** (entity/value swaps + Hammer-style consistent renaming, re-executed). Cheap, CPU, combines with P1 in the same pilot.

**Scaling (P1/P3 beyond 50 tasks):** check V19-NOW for the user's decision (the planner will record it there as `USER-DECISION scale:`). If it is not there, ask once together with E2 rules text and keep working on P1/P2 pilots meanwhile.

**R2 pilot (first long-ish GPU use, ≤ 4 GPU-h, pre-registered):** base model + LoRA all layers on {train complete trajectories + P1/P3 verified synthetic + P4 augments}, then WiSE-FT at α ∈ {0.35, best-from-§1.4}. Pass to R3 only if: U11 panel ≥ a035 + 10 points, A152 ≥ 34.39, then public ≥ 33.25 (+ replication rule for +0.6..1.2). Target: R2 launched by 11/11 18:00 VN so that R3 can launch before 12/11 12:00.

## 3. Hard stops

- No new S1/runtime/kernel/export/contrast diagnostics. No per-ID rules. No public file without a pre-registered reason.
- ≤ 4 GPU jobs; each justified by cheap evidence in BOARD.
- Never end a turn just to wait for Kaggle (v19.1 §0).
- Commit only real results; V19-NOW ≤ 12 lines with the next 3 actions.

## 4. User decision (recorded 10/11 12:28 VN)

USER-DECISION scale: 10/11 12:28 VN user chose YES up to 2,000 synthetic tasks (U2+U1 combined) for the 11 public-only apps, conditional on 50-task pilot audit >=18/20 and E2 rules text recorded. (via planner, codex-v19.2-resume.md)
