# LifeMate v15 - Big prompt 2 (after A0 rescore)

You are the single LifeMate Codex session. The user explicitly continues v15 now. Goal stays >90 points. Solution freeze: 2026-11-16. This prompt adds to research/lifemate/codex-v15.md; where they differ, this prompt wins. Save it verbatim as research/lifemate/codex-v15-big2.md and commit on codex/lifemate-autopilot.

## 0. Every turn
- Re-read research/lifemate/V15-NOW.md, outputs/handoff/v15/BOARD.md, outputs/handoff/kaggle-claims.json and the section of this file for your current phase. Never act from memory, also after autocompact.
- Keep exactly one schedule on: the v15 hourly one. All old schedules stay off.
- Update V15-NOW.md every turn (<=30 lines): phase, running jobs (account + slug), next 3 actions, open questions.

## 1. Facts you start from (verified by you)
- BEST = main ckpt200 + MMR + ASR2: A152 30.557644, public 29.68, 16 empty, 2 timeouts.
- A0 gold controls (rescored, provenance OK, acc6 released): T100 56.1591, H150 43.7317. These are the control numbers every new candidate is compared against, on the same panel and the same scorer.
- B1 (acc1, notebook-zaic26-v15-b1-mmr-epoch1-01) and B2 (acc2, notebook-zaic26-v15-b2-none-epoch1-01) were RUNNING at 15:21 VN; no epoch-1 score yet.
- R-P1 reviewed and completed. BEST unchanged.
- Note: the old T001 number (50.24) is below the rescored A0 T100 (56.16). Use 50.24 only as the hard floor for epoch 2; a candidate that does not beat A0 on H150 is not an improvement.

## 2. Phase B - finish B1/B2 epoch 1
1. Check B1/B2 with check_jobs.py and the account-specific SDK setup, respecting next_status_after (>=10 min between checks). No duplicate push. If a job failed: read the log, fix the cause, relaunch once on the same account.
2. When an arm finishes: collect outputs, verify provenance (config, data hash, checkpoint hash), score T100 and H150 locally with the same scorer as A0, write one RESULTS.jsonl row per run, release the claim.
3. Gate for epoch 2, per arm:
   - T100 > 50.24 is required (user rule). Below it: stop that arm, record why in V15-FINDINGS.jsonl.
   - Prefer the arm with the higher H150 delta vs A0 (43.7317). If both pass, run epoch 2 on both only if two free accounts exist; otherwise only the better arm.
4. Report to the user when each arm's epoch 1 is scored.

## 3. Phase C - epoch 2 and A152
1. Launch epoch 2 for the arm(s) that passed, resuming from epoch-1 weights, same recipe.
2. Pick the checkpoint on H150 or train only (never dev-B, validation or public).
3. Run the chosen checkpoint on A152 (Kaggle T4, full pipeline with ASR2 + MMR).
4. Promote to BEST only by the fixed rule in codex-v15.md section 2: H150 delta > 0 with CI lower bound > -1; A152 >= BEST + 2, or delta > 0 with CI lower bound > 0; empty +<=2; timeouts +<=3.
5. If promoted: build the public submission jsonl with the existing submission script, check format and count (634), and tell the user it is ready to upload. Do not upload yourself.

## 4. If both arms fail (or plateau)
Diagnose before training again. In this order, each with a measured result in FINDINGS:
1. Later-turn byte identity: compare training render vs inference render for turns 1..N (not only step 0), including observation format, history and stop tokens.
2. Loss target and masking: confirm only assistant tool-call tokens are trained; check truncation of long samples.
3. Eval generation settings: temperature, max tokens, stop strings, parser on later turns.
4. A2 in FP16 on a free Kaggle account, to rule out the MLX 4-bit gap; split A2 errors by step index and error group (exposure bias test).
Then pick the one fix with the strongest evidence, run it as a new B-arm, and go back to Phase B.

## 5. Bigger levers (only after Phase B/C has a result)
Open at most one at a time, with research first:
- LoRA coverage: today 124 modules in the last 16 layers; test all layers / attention+MLP.
- Untrained data: R3 (549 trajectories) and R4 entity-swap (3,092); watch for leakage into H150.
- Already tried, do not reopen without new evidence: tool-set filter, SFT pilot, ASR-aux, semantic retrieval, soft deadline 24 s, vLLM/fast FT, teacher synthetic T005.

## 6. Research while jobs run
Do research instead of sleeping. Order: R-P2, R-P3, R-T4 (actual T4 fit, memory, throughput). Depth standard from codex-v15.md section 3: at least 3 primary sources (one is code), counter-evidence, detail tables, cross-checked numbers, fit check against our limits (LLM <5B, total <6B, 30 s/sample). Keep PIPELINE.md filled for every pipeline step. A research result changes the method only after an experiment confirms it.

## 7. Safety (always)
- Use the Kaggle claim lock in kaggle-claims.json for every job; release after collect.
- Kaggle datasets and notebooks stay private. Keep them shared with the group "Zalo AI Challenge 2026" (Editor) on every new dataset/notebook, and verify after each launch.
- Never touch, cancel or overwrite the acc5 plannerfit job or the acc7 T053 job; never use acc7's result.
- Never merge or push into the GitHub default branch. Merging origin/codex/lifemate-train into codex/lifemate-autopilot is allowed.
- Keep inherited dirty files (main ENG/HANDOFF, train ARCH/INBOX-R) and all untracked files untouched.
- One Mac model job at a time; disk above 60 GiB free.
- Never tune on public.

## 8. Reporting
Report to the user in Vietnamese (<=8 lines) only when: B1 or B2 epoch 1 is scored, epoch 2 is scored, A152 is scored, a model beats BEST, a submission is ready, or you are blocked. Otherwise keep working.