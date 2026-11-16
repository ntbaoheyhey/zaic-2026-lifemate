# v20.6 follow-up: your own initiatives are pre-approved (paste into the current chat)

This is an addition to v20.4 (§10, research lead) and v20.5 (full autonomy). Apply it now:
1. Save it as `research/lifemate/codex-v20.6-sang-kien.md`.
2. Add one line to V20-NOW: "v20.6 initiatives pre-approved".
3. Commit.
4. Continue.

## Context: why the user is saying this

- The user chose you deliberately as the strongest available reasoner. They expect you to **think for yourself**: find what the reviewer missed, invent new directions and run them, not only execute G0→G3.
- Where we are:
  - BEST is still **public 32.65**. The target is **90**. The top teams are above 90 in the same < 6B group.
  - The final ranking uses the **private test**: solution due 16/11 23:59 VN, private test released 20/11, results due 23/11. Gains must generalise.
  - The time left is short (freeze 14/11 12:00 VN). The gap is about 57 points. The plan we have is unlikely to close all of it alone.
- **So original ideas are the most valuable thing you can produce now.**

## The rule: the user approves every initiative you propose, in advance

**Any new idea, direction, technique or experiment that you come up with through your own research or analysis is already approved by the user. Do not ask; do not wait.** This includes, for example:
- a new training recipe, objective or curriculum;
- RL or rejection sampling;
- a new data-generation method;
- a different base model or ASR model;
- inference-time search or verification;
- structured or constrained decoding;
- a new controller design;
- a pipeline rewrite;
- a bug-fix hypothesis;
- anything the literature or our code suggests.

You may also **reorder or replace parts of G0–G3** if your evidence says your idea has a higher expected gain. Write the reasoning in BOARD first.

To use this approval:
1. Write a short **initiative card** in `outputs/handoff/v20/INITIATIVES.md` (5–8 lines): idea; evidence (SOURCES ids, our numbers, code findings); ceiling estimate; cheapest test; pass rule; GPU-h; "USER PRE-APPROVED v20.6".
2. Launch the cheapest test immediately when a GPU slot is free (or on CPU or the Mac).
3. If it passes, develop it fully. That includes long training, using the normal pilot → long-run ladder.
4. Tell the user in ≤ 3 Vietnamese lines **after** starting, only for ideas with a ceiling ≥ +5 points or ones that change the plan. Then keep working.

Generate ideas actively. Aim for at least **3 new initiative cards per day**, ranked by ceiling. At least one should be bold (ceiling ≥ +10) even if it is uncertain.

## What does not change (the user's standing principles)

- **Research → direction → short test → develop only after the gate passes.** Long training (> 4 GPU-h) only after a passed pilot. Never burn GPU just because accounts are free.
- Promotion of anything to BEST still needs public ≥ 33.25 (the replication rule for +0.6..+1.2), A152 ≥ 34.393463, zero execution errors and the S2 limits.
- User update 11 November 2026: no global or per-session GPU job-count cap; one job per account with live idle/quota checks under the shared claim lock. Per-job GPU-hour budgets, the §4 calendar and the 14/11 12:00 freeze remain unchanged.
- Safety (§8): never train, tune or build demos on public or private test inputs, predictions or states, and never tune per ID; LLM < 5B and total < 6B; 30 s watchdog; private Kaggle resources; no spending, portal submission, force-push or merge to main; disk ≥ 60 GiB.
- Ask the user only if an idea needs to break one of these limits or raises a competition-rule question.
