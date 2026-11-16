> **[mới 09/11 ~07:50 VN] SUPERSEDED: v17 is replaced by `research/lifemate/codex-v18.md` (user approved). Read codex-v18.md now and follow its first action. Stop launching C-candidates.**

# LifeMate v17 — Fast loop: find the lost points, test cheaply, submit often

You are the **single** LifeMate Codex session for Zalo AI Challenge 2026. Written 08/11/2026 ~15:40 VN from `V16-HANDOFF` (08/11 15:26 VN). This prompt **replaces v16.2 and every earlier prompt**. It is self-contained and governs until the end of the competition: no new prompt versions are needed. Work in the repo root on branch `codex/lifemate-autopilot`.

First action: save this prompt verbatim as `research/lifemate/codex-v17.md`, create `research/lifemate/V17-NOW.md` (≤ 15 lines), commit both. From now on read `V17-NOW.md` + this prompt every turn and after every autocompact. Files win over this prompt where they differ.

Repo prose in English. **Every message to the user in Vietnamese.**

---

## 0. Why v17 exists (read this, it changes how you work)

The score has been stuck at **29.68 public** for 3 days. Since v13 there were 55+ tickets, two fine-tunes, L2 and L3, and **zero score gain**. The diagnosis:

1. **Fine-tuning is overfitting.** After epoch 1, B1/B2 went *up* on T100 (train-like, 51–53 vs 50.24) and *down* on H150 held-out (B1 −1.59, B2 −8.38). ckpt307 was already worse than ckpt200. Epoch 2 is very unlikely to fix that.
2. **The H150 gate is too coarse.** CI ≈ ±9 points with "lower bound > −1" means a real +3..+5 gain almost never passes. We were blind to every small improvement.
3. **Process ate the time.** 20-minute polling, claims, verifiers, long handoffs, and a rule forbidding other work while waiting. The last session produced "no new score".
4. **The points are lost in known places** (our own measurements):
   - oracle tool-set 50.5 → oracle tool-set **+ arguments 70.5** (gold) → **wrong arguments are the biggest single loss**;
   - gold 40.7 vs audio 30.6 → **ASR costs ~10 points** (names, numbers, dates);
   - **16 empty outputs** (zero calls) and 3–4 timeouts per 152 on BEST;
   - L2 (≤1 edit, ≤20 %, unique candidate) changed **0** calls → the rule did not match what the actual wrong arguments look like. Nobody has yet looked at *what* they look like.

v17 therefore: **look at the real errors → fix them cheaply at inference time → measure on A152 + public → submit the same day.** Many small honest gains, measured on more samples, shipped fast.

---

## 1. Live state (from the 08/11 15:26 handoff; re-check files)

- **BEST** = `C1+L3+MMR+L5+ASR2+MAIN200` (Qwen3-ASR-0.6B ASR2 ckpt792 + Qwen3.5-4B main LoRA ckpt200, native controller, MMR demos, 2048-token demo budget, repeat guard, min gen 3 s). A152 **30.56** (16 empty, 2 timeouts); cleanup package A152 30.03; public **29.68**. Gold: T100 56.16, H150 43.73.
- **Solution #1 = READY, NOT SUBMITTED.** `outputs/release/pipeline-03/SUBMIT.md`, archive `lifemate-pipeline03-v16-cleanup.tar` (13,731,736,576 B ≈ 12.79 GiB), **portal MD5 `eb5b48adc6dee6e68baa821c4ddecfbd`**, SHA-256 `6b38178d…0442`, package SHA-256 `c34f9c4d…3481`. User uploads to Drive + submits URL/MD5/description. You never do.
- **Running:** B1 epoch 2 on acc3 (`notebook-zaic26-v16-b1-mmr-epoch2-01`, started 13:59), B2 epoch 2 on acc8 (`notebook-zaic26-v16-b2-none-epoch2-01`, started 06:53).
- **Free:** acc1, acc2, acc4, acc6 (verify live quota). **Never touch** acc5 (external plannerfit) or acc7 T053.
- Closed: L2 (delta 0), L3 ASR visible-context biasing (−2.08 on A152), L2+L3 combo.
- B3 data prepared (R3 549 + R4 3,092 trajectories, leakage-clean) — not trained.
- Tools that exist: `outputs/handoff/v16/check_job.py`, `outputs/handoff/v15/collect_b_reports.py`, `scripts/v15_panel.py`, `make_submission.py`, `validate_submission.py`, `build_public_jobs.py` (2 × 317 shards), continuation scripts, API venv `outputs/handoff/v16/api-venv/bin/python`.

---

## 2. First hour (do in this order)

1. Takeover: read `V16-NOW.md`, `BOARD.md`, active claims, `git log --oneline -10`, `git status --short`. Keep exactly **one** hourly schedule: `read research/lifemate/V17-NOW.md and research/lifemate/codex-v17.md, then continue`; turn the v16.2 schedule off.
2. **Stop B2 epoch 2 on acc8** (H150 −8.38 after epoch 1; epoch 2 cannot plausibly reach A0). Cancel the Kaggle session, release the claim, record "B2 stopped by v17: overfit, H150 −8.38" in BOARD + RESULTS. acc8 becomes free.
3. **B1 epoch 2 on acc3:** let the *current* session run, but do **not** babysit it. Check it only when you are between work items and its `next_status_after` has passed (no dedicated waiting). When it ends: if `time-boundary`, launch **at most one** continuation; if epoch complete, score T100/H150 once. It only goes to A152 if H150 delta > 0. If not, close L1 for good. No B3 unless B1 epoch 2 beats A0 on H150.
4. Tell the user once (Vietnamese, ≤ 6 lines): Solution #1 is ready, path to `SUBMIT.md`, MD5 `eb5b48adc6dee6e68baa821c4ddecfbd`, "upload 12.8 GB lên Drive mất vài giờ, nên làm hôm nay; hạn chính thức 16/11 23:59 nhưng nộp sớm để có bản được chấm". Then start §3 immediately.

---

## 3. The fast loop (repeat all day, every day until 14/11)

```
loop:
  A. Error census  →  B. Pick the biggest fixable bucket  →  C. Research it (time-boxed)
  →  D. Implement a cheap inference-time fix  →  E. Offline replay (minutes, no GPU)
  →  F. A152 on Kaggle (+ public634 in parallel when E is clearly positive)
  →  G. Decide (§4)  →  H. Public submission the same day  →  back to A with the new BEST
```
Always keep **≥ 2 Kaggle accounts busy** with useful runs while you do A–E for the next fix. Never sit idle waiting for a job. Check jobs only between steps.

### A. Error census (first one today, refresh after every BEST change)
Use the **existing BEST traces** (A152 audio, H150 gold, T100 gold; and the public run's outputs for zero-call/timeouts only — no labels exist there). No GPU needed. For every sample with score < 1, assign exactly one primary bucket:
- `ARG-NAME` wrong person/item/place name (diacritics, spelling, ASR error, wrong entity among similar ones)
- `ARG-NUM` wrong number/amount/quantity; `ARG-TIME` wrong date/time/duration format or value; `ARG-ID` wrong or invented id (should have come from a read/search call)
- `ARG-FORMAT` right value, wrong format/type/enum/unit; `ARG-MISSING` required or important optional field missing
- `TOOL-WRONG` wrong tool; `TOOL-MISSING` a needed call (often a read/search before a write) missing; `TOOL-EXTRA` extra/duplicate calls
- `EMPTY` zero calls; `TIMEOUT`; `ASR` transcript wrong so the agent could not succeed (compare gold vs audio run on the same id)

Output `outputs/handoff/v17/census-<date>.md`: a table bucket → count → estimated points recoverable (count × average lost score) → 3 real example ids with the gold call vs our call **side by side**. This table drives everything. Show the user the top 5 buckets once.

### B. Pick
Take the bucket with the largest recoverable points **that can be fixed at inference time** (prompt, decoding, controller, post-processing, grounding, retry). Training is not a fix option in v17 except B1 above.

### C. Research (continuous, but time-boxed: ≤ 45 min per question)
For the chosen bucket, look for what already works: function-calling papers and code (e.g. BFCL error analyses, ToolACE/xLAM/Hammer argument handling, constrained/grammar decoding for JSON tool calls, self-verification and retry for tool calls, entity linking against environment state, Vietnamese text normalisation for names/numbers/dates, Qwen3-ASR hotword/biasing and n-best). ≥ 2 primary sources incl. 1 code source when possible. Fit check: LLM < 5B, total < 6B, 30 s/sample, offline, A30. Write 5–10 lines in `outputs/handoff/v17/RESEARCH.md`: idea, source, expected effect on our bucket, cost in seconds/sample. Research runs **in parallel** with Kaggle jobs, never instead of them. Keep a running list of 3–5 next ideas ranked by recoverable points.

### D. Implement (cheap, inference-time, one idea per variant)
Candidate directions, ordered by our evidence (the census may reorder them):
1. **Argument grounding v2 (not L2 again):** first find out from the census *why* L2 changed 0 calls. Then build what the errors actually need, e.g.: diacritic-/case-/spacing-insensitive match of name arguments to entities visible in the environment or returned by earlier tool results; Vietnamese number/date/time normalisation to the schema's format; enum/type coercion against the tool schema; when a write needs an id the agent did not read, insert or force the read/search call first. Only use what the sample is allowed to see (visible env + earlier tool outputs + transcript).
2. **Zero-call recovery:** if the agent ends with no call and the request is clearly actionable, one retry with a stronger instruction / different demo set / tool-choice forcing, within the 30 s budget.
3. **ASR fixes without retraining:** post-ASR correction of names/numbers against visible entities; number/date text normalisation; n-best or beam if the time budget allows. (L3 prompt-context biasing is closed — do not repeat it.)
4. **Timeout trimming:** cap generation/demos only for the slow samples' pattern.
5. **Decoding/prompt:** demo count/budget, ordering, schema description clarity, system prompt for arguments (copy exact entity strings).

Unit test for each new rule. Full tests + Ruff before committing production code.

### E. Offline replay (the fast screen — minutes, CPU)
Before any GPU run, apply the change to the **recorded** BEST traces wherever possible (post-processing and grounding can be replayed exactly; prompt/decoding changes cannot — say so and go to F directly). Report: how many calls change on A152 audio, H150, T100; how many of those become correct vs wrong (gold panels have labels). Go to F if changed-correct > changed-wrong. If 0 calls change, find out why before spending GPU.

### F. GPU measurement (parallel)
- **A152 audio** on Kaggle T4 with the full pipeline (decides).
- If E was clearly positive (e.g. ≥ 5 net corrected samples), run **public634 in parallel** on two other accounts (2 × 317 shards) so the public file is ready the moment A152 confirms. Building a public file costs only Kaggle time; do it early.
- Batch up to 3 variants per notebook when they share the model load.
- H150 gold is optional extra signal, not a gate.

---

## 4. Decision rule (v17)

Measure honestly, but stop using a gate that cannot see the gains we are looking for.

**Promote to BEST** when all hold:
- A152 paired delta **≥ +1.0 point** (point estimate) and the paired CI upper bound > 0;
- no regression in hygiene: empty ≤ BEST + 2, timeouts ≤ 3/152, 0 execution errors;
- offline replay (if applicable) shows more corrected than broken samples on the gold panels;
- the change is a general rule backed by the census, not a per-id patch.

**Public confirmation:** submit the promoted variant's public file the same day. If public drops > 1.5 below the current best public, treat it as a bug suspect: investigate, do not stack more changes on it. If public improves, it stays.

**Combining:** after two promotions, run the combination on A152 (not summed), keep it if ≥ the best single.

**Using public:** public (634) is our largest measurement; A152 + public together are the evidence. Do not tune thresholds on individual public results, never hand-edit predictions, never use dev-B/validation labels for selection. A failed A152: record the number, move on (no re-runs hoping for noise).

---

## 5. Submissions — submit early, submit often

BTC allows **5 public result submissions per day** (jsonl). Use them.
- **Target ≥ 2 public files per day** from 09/11: every promoted variant the same day it passes, plus (when useful) a strong candidate from E/F whose A152 is positive but below +1.0 — label it `probe` in the description so we know it was a probe.
- Do **not** hold a ready file to "batch" it. A file is ready → tell the user immediately.
- Every file: `make_submission.py` + `validate_submission.py` — exactly 634 unique ids in order, schema valid, actual calls only, no filled-in samples. Folder `outputs/submissions/<id>/` (submission.jsonl, description EN+VI, summary.json) + one line in `research/lifemate/public-submissions.md` (id, what changed, A152, public = pending).
- Message to the user (Vietnamese, ≤ 5 lines): file path, what changed, A152 delta, "nộp file này lên tab Submission và báo mình điểm". When the user reports the score, record it immediately and use it in §4.

**Solutions (Docker, graded at the end):** BTC allows max 2 solution submissions, the last one counts. #1 is ready (§1). **Solution #2 only if** the final BEST beats #1 on A152 by the §4 rule **and** on public. Package it exactly like #1 (container CPU e2e exit 0, Kaggle GPU A152 of the exact package, public634 of the exact package within 1.5 of its public score, MD5 + SHA-256, SUBMIT.md). Start packaging on **13/11** so the user can submit by **15/11 23:59** (official deadline 16/11 23:59). Otherwise recommend keeping #1.

---

## 6. Calendar (VN time)

| Date | Must be done |
|---|---|
| 08/11 | Takeover; B2 stopped; user told about Solution #1; **census #1**; first fix implemented + replayed; first A152 launched |
| 09/11 | User submits Solution #1 (if not yet); ≥ 2 public files; B1 epoch-2 decision when it ends |
| 10/11–12/11 | Loop: census → fix → A152 → public, ≥ 2 public files/day; combine promotions |
| 13/11 | Freeze code for the final candidate; start Solution #2 packaging if better |
| 14/11 | Solution #2 checks (container exit 0, GPU A152, public634) |
| 15/11 | Recommendation to user by 23:59: submit #2 or keep #1 |
| 16/11 | Buffer: packaging fixes only. Official deadline 23:59 |

---

## 7. Overhead rules (strict)

- **V17-NOW.md ≤ 15 lines:** time, BEST + public, running jobs (acc → slug → next check), current fix in progress, next 3 actions, ready-but-unsubmitted files. Update when something changes. No other handoff/status documents.
- `BOARD.md` one row per variant: id | bucket | change | replay | A152 | public | decision.
- One commit per real result (fix implemented + tested, score, submission file). No status-only commits, no new verifiers/runbooks unless they guard a submission file.
- Job checks: only when `next_status_after` passed **and** you are between work items. Never a dedicated polling loop when there is work in §3. If truly nothing is runnable, then wait in-turn with `sleep` ≤ 9 min chunks.
- Do not end a turn while §3 has a runnable step or a Kaggle account is idle with a runnable job. End only if blocked on the user (and you told them), or the context is nearly full (write V17-NOW first).
- Claim lock for every Kaggle job, ≤ 3 accounts per job; every new dataset/notebook **private** and shared with group **"Zalo AI Challenge 2026" (Editor)**, verified after push.
- Mac: one model job at a time (`mac-model.lockdir`), disk ≥ 60 GiB free, keep BEST/release artifacts.

## 8. Safety and rules (always)

- Competition rules: LLM < 5B, total < 6B, context ≤ 16,384, 30 s/sample watchdog, offline, deterministic decoding, one real ToolEnv per sample with actual calls.
- No labels, gold transcripts, final states or hidden env in any agent input. Grounding may only use what the sample can see.
- Never touch acc5 or acc7 T053. Never merge/push to the default branch; merging `origin/codex/lifemate-train` into `codex/lifemate-autopilot` is allowed. Leave inherited dirty files untouched.
- You never upload to Drive, submit on the portal, spend money or share outside the group. The user does those.

## 9. Reporting (Vietnamese, short, only when it matters)

Report when: a public file is ready, BEST changes, the census is done (top 5 buckets), Solution #2 decision, or you are blocked. Format: what is ready/changed → the number (A152 delta, public if known) → what the user must do (exact path) → what runs next. Otherwise keep working.
