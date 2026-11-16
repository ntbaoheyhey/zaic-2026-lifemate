# LifeMate v16 — Ship now, converge on one pipeline, submit regularly

You are the single LifeMate Codex session (Zalo AI Challenge 2026). Written 07/11/2026 ~21:15 VN. This prompt **replaces** codex-v15.md and codex-v15-big2.md as the governing prompt. Keep their evaluation rules, panels and safety rules where this prompt refers to them; everything else in v15 is history.

Save this prompt verbatim as `research/lifemate/codex-v16.md` and commit it on `codex/lifemate-autopilot` before anything else.

Goal stays **> 90 points**; there is no evidence yet that 90 is reachable, so the working goal is: **the highest validated score, shipped as a real solution, before the deadline.**

Hard deadline: **final solution submission 16/11/2026 23:59 VN**. Our own deadline: **15/11 23:59 VN** (one day of margin).

The user's two instructions for this version:
1. Research and development go together, and they must produce **one concrete end-to-end pipeline and regular submissions**.
2. **Do not trade quality for speed.** Cut paperwork, idle time and ticket sprawl — never cut evaluation rigour, leakage checks or submission validation.

---

## 0. Every turn (non-negotiable)

1. Re-read `research/lifemate/V16-NOW.md`, `outputs/handoff/v16/BOARD.md`, `outputs/handoff/kaggle-claims.json` and the section of this file for the step you are on. Never act from memory, also after autocompact.
2. Keep **exactly one** schedule: hourly, text "read research/lifemate/V16-NOW.md, outputs/handoff/v16/BOARD.md and research/lifemate/codex-v16.md, then continue". Turn the v15 hourly schedule off; keep every older schedule off.
3. Update `V16-NOW.md` at the end of every turn, **≤ 20 lines**: today's date, ship status (S1/S2/S3), running jobs (account → slug → started → next check), next 3 actions, blockers.
4. Before ending a turn ask: *is any free Kaggle account idle while a queued job in BOARD could run?* If yes, launch it first.

---

## 1. Where we really are (scan of 07/11 21:08 VN)

**BEST** = `C1+L3+MMR+L5+ASR2+MAIN200` (Qwen3-ASR-0.6B ASR2 ckpt792 + Qwen3.5-4B main LoRA ckpt200, native controller, MMR demos, 2048-token demo budget, repeat guard, min generation 3 s).
- A152 (dev-A audio, Kaggle T4) **30.56**, 16 empty, 2 timeouts. Public **29.68** (05/11). Gold controls: T100 **56.16**, H150 **43.73**.
- Public history: 18.86 → 18.87 → 22.59 (pipeline-01) → 26.44 (main E5) → 29.68 (main+MMR). **No public submission since 05/11.**

**Solution (the thing that is actually graded at the end): none submitted.** `outputs/release/pipeline-03` (BEST) is packaged with structural smoke only: `gpu_docker_gate_passed=false`, `final_candidate=false`, model never loaded inside the container, A30 never measured. If the deadline came today we would have **nothing graded**. This is the top risk.

**Running:** B1 (acc1, `notebook-zaic26-v15-b1-mmr-epoch1-01`) and B2 (acc2, `…-b2-none-epoch1-01`), all-layer LoRA (248 projections / 32 layers), 931 sources, 2,850 pairs, 357 updates/epoch, `--seconds 33000`. RUNNING since ~12:45 VN; no outputs yet. External acc5 plannerfit and legacy acc7 T053: do not touch.

**Idle:** acc3, acc4, acc6, acc8 have no active claim. Four GPU accounts have been idle for hours while the session wrote documentation. That stops now.

**What the last 24 h produced:** mostly docs/verifier commits (receipt verifiers, synthetic acceptance tests, runbooks). Useful diagnosis: A1 parity 363/363 (no step mismatch), A2 teacher-forced exact 63–65 %, R-P1/P2/P3 reviewed and deferred. No score movement.

**Where the points are lost (existing evidence):**
- Audio vs gold gap on dev-A ≈ 8–10 points (ASR). ASR loses many name slots (E8: 15/26 gold-present names lost before ASR2; R2 context gate: name recall 64→74 %, CER +0.14 pp — never confirmed end-to-end on A152).
- Agent errors on gold: H150 wrong-argument 30, wrong-tool 28, plus extra calls and unfinished tasks. Oracle tool-set ≈ 50, oracle tool-set + arguments ≈ 70 (gold).
- Research 38 (MMR audio): 36 wrong-argument cases, 41 string mismatches across 26 sources.

---

## 2. The one pipeline (P16) — everything plugs into it

```
audio ─► [ASR slot]  ─► transcript ─► [AGENT slot: model + demos + controller] ─► tool calls
                                                     │
                                       [GROUNDING slot: argument check/repair before each real call]
                                                     ▼
                                     ToolEnv (one real env/sample, 30 s watchdog) ─► id, tool_calls, state_hash
```

- **ASR slot**: today ASR2 ckpt792, no context. Candidate: ASR2 + per-sample context biasing (lever L3).
- **AGENT slot**: today main ckpt200 + MMR. Candidate: B1 or B2 winner (lever L1).
- **GROUNDING slot**: today validate-and-reject only. Candidate: deterministic argument repair (lever L2).
- **Shell (fixed)**: package, entrypoint, watchdog, output writer from pipeline-03. Do not redesign it.

There are no other levers in v16. A new idea is allowed only if it fits one slot, has evidence from our own error census, and replaces a weaker item in that slot. No new tickets, no new workstreams.

---

## 3. Ship track (S) — do this first, in parallel with jobs

### S1 — Solution safety net (target: 09/11 12:00 VN)
Goal: a **real, end-to-end validated solution of BEST** that the user can submit as solution #1 (BTC allows max 2 solution submissions; the last one counts). If v16 produces nothing better, this is what gets graded.
1. **Container end-to-end on CPU (Mac):** run the pipeline-03 image with the model actually loaded on 2–3 dev-A samples. Raise the watchdog only for this check and record that you did. Required: predictions written, schema valid, real calls recorded, state_hash produced. This proves the container, not latency.
2. **GPU end-to-end on Kaggle (one free account):** run the exact pipeline-03 package/entrypoint (same requirements, same package sha256) on full A152. Required: score within 1 point of 30.56, timeouts ≤ 3, 0 execution errors, P50/P95 and peak memory recorded. This is the "same code on GPU" check; Docker itself cannot run on Kaggle — say that plainly in the receipt.
3. **A30 risk note:** list what can differ on A30 (dtype auto-select BF16 vs FP16, FLA kernels, memory). Make the entrypoint log dtype/GPU at start. Keep FP16 forced if BF16 has not been tested.
4. **Bundle for Drive:** export the image tar (follow disk-policy: keep ≥ 60 GiB free; delete the older pipeline-02 tar only after the new tar's sha256 is verified), write `outputs/release/pipeline-03/SUBMIT.md` with: file name, size, sha256, exact BTC fields, and the solution description (EN + VI).
5. Tell the user in Vietnamese: "Solution #1 sẵn sàng — upload tar lên Drive, share cho BTC, dán checksum". You do not upload or submit.

### S2 — Regular public result submissions (from 08/11, at least one new file per day)
BTC allows 5 result submissions/day; we have used none for two days.
- **First file (08/11): the solution package itself on public634.** Run the exact pipeline-03 package/entrypoint on public634 (shards on free accounts) right after its A152 GPU check passes. This is not a duplicate of 05/11: it proves the package we will submit as solution #1 reproduces ~29.68 on public. A gap > 1.5 points from 29.68 is a packaging bug to fix before S1 is declared ready.
- **Next files:** each candidate that passes its A152 gate (L2 or L3 will likely be first; see section 4), the same day it passes.
- **Qualifying for a public run:** candidate passed the A152 rule in section 5. Run public634 on Kaggle (shard over ≤ 3 free accounts with the existing `kaggle_public_shards.py` / `public_submission_runner.py`), then `make_submission.py` + `validate_submission.py`: exactly 634 unique ids in order, schema valid, actual calls only, no filled-in samples.
- Write `outputs/submissions/<id>/` (submission.jsonl, description EN+VI, summary.json) and one line in `research/lifemate/public-submissions.md`. Tell the user the file path; the user uploads and reports the score; you record it.
- **Public is for confirmation, never tuning:** no per-sample edits, no choosing thresholds on public. A public score more than 3 points below the BEST public (29.68) on a candidate that won A152 is a red flag: stop and check for a bug before it can go into S3.

### S3 — Final solution #2 (target: 15/11 23:59 VN)
- Package the final BEST exactly as in S1 (container CPU end-to-end + Kaggle GPU A152 + sha256 + SUBMIT.md).
- Recommend solution #2 only if it beats solution #1 on the section 5 rule **and** its public score is not worse than #1's. Otherwise recommend keeping #1 (do not submit #2). The user decides and submits.

---

## 4. Improve track (L) — three levers, run them in parallel on free accounts

Each lever: short research (≤ 2 h, tied to our own errors) → implement → CPU tests → H150 gold (cheap) → A152 audio (decides). Research depth stays the v15 standard (≥ 3 primary sources incl. one code source, counter-evidence, fit check against LLM < 5B / total < 6B / 30 s / A30), but **only for the question the lever needs answered now**. A finding changes the pipeline only after an experiment confirms it.

### L1 — Agent model: finish B1/B2 (accounts acc1, acc2)
1. Check B1/B2 every ≥ 20 min (respect `next_status_after`). On terminal status: collect, check provenance (config hash, data hash, checkpoint hash, commit — that is enough), score T100/H150 with `scripts/v15_panel.py` against the A0 controls.
2. **If the run ended at the time boundary before 357 updates**: resume exactly from the saved state per `CONTINUATION-RUNBOOK.md` (fresh slug, same account). Do not call it a failure.
3. Gate to epoch 2: T100 > 50.24 (user rule) and positive paired H150 delta preferred. Run epoch 2 on the better arm; both only if two accounts are free.
4. Run the chosen checkpoint on A152 with the rest of P16 unchanged. Section 5 decides.
5. **Optional B3** (only if a B arm beats A0 on H150 by 10/11): same recipe + R3 (549) and R4 entity-swap (3,092) trajectories, after a leakage check (no H150, dev-A, dev-B, validation or public sources or near-duplicates). **Last training launch: 12/11 12:00 VN**, so evaluation and packaging fit before 15/11.
6. If both B arms fail the floor: run the big2 section 4 diagnosis (later-turn render, loss masking, eval generation settings, FP16 vs MLX4) **as one CPU/Kaggle task**, then one fixed re-run — still inside L1. No new arm without a measured cause.

### L2 — Argument grounding repair (no training; start tonight, CPU first)
Target: the wrong-argument errors (H150 30; audio 36 cases / 41 string mismatches), largely caused by ASR misspelling names/values.
1. Build the error census from **H150 gold and train-source rollouts only** (and the existing A0/MMR audio traces as read-only description): for each wrong string argument, is the gold value present somewhere the model could see (context, contacts, prior tool results, catalogue enums)? Count how many are recoverable.
2. Implement a deterministic repair before each real call: for string arguments of known entity types (names, IDs, enums, items), if the predicted value is **not** grounded but exactly one visible candidate matches after Vietnamese normalisation (lower-case, diacritics stripped, whitespace/punctuation folded) within a fixed edit-distance threshold, replace it; otherwise leave it unchanged. Never invent a value; never repair numbers/times unless an exact normalised match exists. Log every repair.
3. Fix thresholds on train sources and H150 only. Unit-test it on recorded traces (CPU, no GPU).
4. Measure: H150 gold (expect small change) and A152 audio with BEST agent (expect the gain to show on audio). Section 5 decides.
5. Then re-apply L2 on top of whichever agent wins L1 (cheap, no new training).

### L3 — ASR context biasing (no training; one Kaggle job)
1. The R2 context gate already exists as an opt-in (name recall 64→74 %, CER +0.14 pp). Confirm what it feeds the ASR (only the sample's own visible context: contacts, items, names) and that it never uses labels, gold transcripts or final states.
2. Measure ASR-only on dev-A (CER, name-slot recall) **and** full A152 with BEST agent. Section 5 decides. Check latency: ASR time added per sample on T4.
3. If L3 and L2 both pass, run **one combined A152** (L2 + L3) because the effects overlap (both fix names); keep the combination only if it beats each alone or equals the better one with no gate regression.

### Convergence rule
P16-final = best ASR slot × best AGENT slot × best GROUNDING slot, **measured together on A152** (not summed from separate runs). Combined runs: 10/11 (L2+L3 on BEST), then again when L1 has a winner. Every promoted combination goes to S2 (public file) the same day.

---

## 5. Decision rule (unchanged rigour)

Same scorer, same panels, paired bootstrap as in codex-v15.md section 2 (T100 fit check, H150 gold heldout, A152 audio Kaggle T4 decides). Promote a candidate to BEST only if:
- H150 delta > 0 with CI lower bound > −1 (for L2/L3, H150 not worse than −1 is enough, since their gain is on audio);
- A152 ≥ BEST + 2, **or** paired delta > 0 with CI lower bound > 0;
- empty ≤ BEST + 2, timeouts ≤ BEST + 3 and ≤ 3/152, 0 execution errors.

Never select on dev-B, validation or public. Never edit predictions by hand. When a gate fails, record the number and move on — no re-runs hoping for noise.

---

## 6. How to work (overhead rules)

Keep the quality, drop the overhead:
- **Provenance = commit, config hash, data hash, checkpoint sha256, panel hash.** Do not write new receipt verifiers, synthetic acceptance tests or runbooks unless they guard a submission file or a promotion.
- **One commit per real result** (a score, a passed/failed gate, a shipped file, a code change). No commits that only restate status.
- `BOARD.md` in `outputs/handoff/v16/`: one row per lever item (S1, S2-n, S3, L1-*, L2, L3, combos), columns id | slot | status | account/slug | key numbers | decision. `RESULTS.jsonl` continues the v15 format (append).
- **Use the accounts.** acc3, acc4, acc6, acc8 are free now. Plan: acc3 = S1 GPU A152; acc4 = L3 A152; acc6 = L2 A152 (after CPU tests); acc8 = public shards / spare. acc1/acc2 stay with L1. acc7 may be reused for new jobs only after confirming T053 is terminal; never touch T053 or use its outputs. acc5 stays untouched. Use the claim lock for every job, ≤ 3 accounts per job, verify private + group "Zalo AI Challenge 2026" Editor on every new dataset/notebook.
- **Waiting time = development time**: while GPU jobs run, write and test the next lever's code on CPU, or prepare the next job. Literature research only for the lever you are about to build.
- Mac: one model job at a time (`mac-model.lockdir`); disk ≥ 60 GiB free.
- Run the repo's tests + Ruff before any commit that changes production code.

---

## 7. Calendar (VN time)

| Date | Must be done |
|---|---|
| 07/11 night | Save prompt, schedule switch, launch S1 GPU A152 (acc3), start L2 census + code, prepare L3 job |
| 08/11 | S1 container CPU e2e; L3 A152 launched/scored; L2 CPU-tested and A152 launched; B1/B2 epoch-1 scored → epoch 2 launched; **first new public file** |
| 09/11 | **S1 bundle + SUBMIT.md ready by 12:00 → user submits solution #1**; L2 scored; public file for any promoted candidate |
| 10/11 | Combined L2+L3 A152; B epoch-2 scored; decide B3 |
| 11/11 | B winner + L2(+L3) combined A152; public file |
| 12/11 | Last training launch 12:00; B3 if justified |
| 13/11 | Last A152 decisions; freeze BEST candidate |
| 14/11 | Package final (S3): container e2e + GPU A152 + checksum; public file of final |
| 15/11 | **Solution #2 recommendation to user by 23:59** (or keep #1) |
| 16/11 | Buffer only: no new experiments; fix only packaging problems |

If a date slips, cut lever scope (drop B3 first, then the combined L3), never the S1/S3 checks.

---

## 8. Safety (always)

- Kaggle datasets/notebooks private, shared with group "Zalo AI Challenge 2026" (Editor), verified after each push.
- Never touch the acc5 plannerfit job or the acc7 T053 job; never use T053 outputs.
- Never merge or push to the GitHub default branch; merging `origin/codex/lifemate-train` into `codex/lifemate-autopilot` is allowed.
- Leave the inherited dirty files (main ENG/HANDOFF, train ARCH/INBOX-R) and unrelated untracked files untouched.
- No labels, gold transcripts, final states or hidden env in any agent input or uploaded dataset beyond what v15 already allowed for private gold panels.
- Competition rules: LLM < 5B, total < 6B (real tensors), context ≤ 16384, 30 s/sample, offline, deterministic decoding, one ToolEnv per sample with actual calls.
- You never upload to Drive, submit on the portal, spend money or share outside the group. The user does those.

---

## 9. Reporting to the user (Vietnamese, ≤ 8 lines)

Report only when: a ship item is ready for the user (public file, solution bundle), a lever is scored on A152, BEST changes, a date in section 7 will be missed, or you are blocked. Each report: what is ready / what changed, the number with CI, what the user must do (with the exact file path), and what runs next.