superseded by codex-v20.md (v20.4)
# v20.1 follow-up: anti-forget rules (add to v20, change nothing else)

This is an addition to the v20 prompt you already have. Apply it now, then continue your current step. It does not change the plan, the gates, the calendar or the GPU budget.

## Do this once

1. The file `research/lifemate/codex-v20-fit-to-90.md` on this Mac is the updated v20, with a new §0.5. Copy it over `research/lifemate/codex-v20.md`. It is identical to what you have, except that §0.5 is added.
2. Add one line to V20-NOW: "v20.1 anti-forget rules active (codex-v20.md §0.5)".
3. Commit with V20-NOW, then continue.

## §0.5 Anti-forget rules (context can be autocompacted at any moment)

Everything that matters must be **in files, not in the chat's memory**.

1. **Write before you act.** Before launching a job or starting a step, write it in V20-NOW: the step, the account and kernel slug, the expected file output, and the time of the next check. After the result, rewrite V20-NOW **before** starting anything else.
2. **V20-NOW format** (≤ 12 lines, overwrite each time):
   - the current gate (G0/G1/G2/G3/A) and its state;
   - running jobs (account, slug, ETA, next check);
   - **one** concrete next step;
   - what is waiting on the user;
   - the last BEST line;
   - the time of the last update.
3. **`research/lifemate/V20-FINDINGS.jsonl`** is append-only, one line per finding: `id`, `time`, `claim`, `evidence` (number, file, command or source link), `status` (`hypothesis` / `confirmed` / `refuted`). Reports to the user may only use facts that appear in this file or in RESULTS.jsonl.
4. **After an autocompact**, or whenever you are unsure what you were doing:
   - stop and reread, in order: codex-v20.md → V20-NOW.md → `outputs/handoff/v20/BOARD.md` → `outputs/handoff/kaggle-claims.json` → the last 20 lines of RESULTS.jsonl and V20-FINDINGS.jsonl;
   - trust the files over the summary. If they disagree, the files win; write one FINDINGS line noting the discrepancy;
   - never redo a step whose output file exists; never relaunch a job that is in kaggle-claims.json as running or done.
5. **Steps are ≤ 45 minutes, and each produces a file.** A step with an output file is done.
6. **Context hygiene:** never paste long logs, JSON or notebooks into the chat. Use `tail -n 20`, `head`, `jq`, `wc`. Summarise in one line, and put details in files.
7. **Commit checkpoints:** commit V20-NOW, BOARD, RESULTS.jsonl and V20-FINDINGS.jsonl after every gate verdict, every launch and every collection, so that a crash loses at most one step.
8. **The schedule text stays short** (every 15 minutes). It says only: "read research/lifemate/V20-NOW.md and research/lifemate/codex-v20.md §0.3, then continue". No details live in the schedule.
9. **Every 2 hours,** check yourself in one line in V20-NOW: "on track with §4 calendar? yes/no + reason". If no, act on it (the decision-value rule in §2).

## If the chat is lost

The user opens a new Codex chat in the repo and types:
"Bạn là phiên LifeMate v20. Đọc research/lifemate/codex-v20.md mục 0 rồi tiếp tục từ V20-NOW."
