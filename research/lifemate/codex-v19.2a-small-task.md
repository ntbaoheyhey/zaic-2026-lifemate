> SUPERSEDED by v20. Follow `research/lifemate/codex-v20.md` and `research/lifemate/V20-NOW.md`; this file is history only.

# LifeMate v19.2a — small first task (run this alone first)

The user says: continue. The 09:37 pause is lifted for this task only. Do ONLY the steps below, then stop and report. Do not start research, do not re-enable schedules, do not read other prompts yet. Reply to the user in Vietnamese, ≤ 6 lines, numbers first.

1. Read `research/lifemate/V19-NOW.md` and `outputs/handoff/kaggle-claims.json` (only these two).
2. Refresh the status of the two Kaggle jobs: acc10 `v19-w1-low-alpha-01` and acc9 `v182-s1v2-reference-t1-02`.
3. If acc9 S1-v2 reference is still running: cancel it (S1-v2 failed its runtime gate 3 times and is closed by codex-v19.md §10; its result cannot select a model). Record the cancel in the claims file.
4. If acc10 low-alpha is COMPLETE: collect a025 and a015 outputs, check provenance, 634 IDs, zero fills, and the A152 guard (≥ 34.393463, 0 execution errors). Prepare both public `submission.jsonl` files. If it is still running, write its progress and ETA only.
5. In `outputs/handoff/v19/BOARD.md` add this pre-registered row BEFORE any public score is known: "W1-a000 (base + C1+C19+ASR2): launch one public probe only if public a015 > a025 > a035 strictly AND a015 ≥ 33.25; same A152 guard; after it the alpha track closes for good. Otherwise the alpha track closes now."
6. Commit with message "v19.2a: refresh jobs, cancel S1 reference, low-alpha status".
7. Report to the user: job states, cancel done or not, paths of the 2 public files with their A152 (or ETA), then the line "Xong v19.2a — dán prompt v19.2b".
