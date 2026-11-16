# LifeMate v26-C: independent checks (lane C of 4)

Written by the reviewer **Sun 15/11/2026 ~02:00 VN** (times updated 02:00: portal closes Mon 23:59; **v26.1 anti-idle items added Sun 10:25, §R 5–9**) after the user stopped all four lanes and approved one all-in direction: **"Grounding chịu nhiễu ASR"** (plan, Vietnamese: `research/lifemate/huong-all-in-v26.md`). This file **replaces `codex-v24-C.md` and all earlier C prompts**. The user re-pastes it after every restart; §R says where to continue.

**Lanes (v26).** A = G1 fine-tune (training data built from train cross-fit ASR errors). D = controller flags (`recover_empty_search`, `date_table`, `untranslated_fallback`). B = Docker (S1 today, final image Monday). **C (you) = the independent checker: leak review of G1 data and D's rules, label-free counters for every public file, Docker GO/NO-GO.** You run no training and own no slots. Repo `~/Documents/ChatGPT/zaic`, your own worktree. Repo prose English. **Messages to the user: Vietnamese, ≤ 8 lines, prefix `[C]`.**

Facts: §0 of `research/lifemate/codex-v24-A.md` (facts only). Stop all mass synthetic generation and old rehearsal work now; keep existing synthetic batches as they are (A may use them for arm G1f).

## R. Resume
1. Save this file verbatim as `research/lifemate/codex-v26-C.md`; one line in `outputs/handoff/v22/C-NOW.md`: "v26-C active, replaces v24-C".
2. Read only: this file → `C-NOW.md` → `A2C.json`, `D2C.json`, `B2C.json` → bottom of `PUBLIC.md`.
3. Continue with the first unfinished step (`outputs/handoff/v22/v26C-<step>.done`); answer any pending request in §1 first, always within its deadline.
4. One schedule: every 15 min "read outputs/handoff/v22/C-NOW.md and research/lifemate/codex-v26-C.md §R, then continue".

**[v26.1, Sun 15/11 10:25 VN — the user asked why the lanes keep idling; these items apply from now on]**
5. **No waiting turns.** A turn may end only after you started or advanced something. If your next step is blocked on another lane, do the next *unblocked* item of §2 (or of item 10) in the same turn; write the blocker in your NOW file and in the bus file of the lane you wait on. "Waiting / no new request / no action" is not a valid heartbeat result while any account you own is idle or any calendar line of yours is open.
6. **Questions to the user.** Ask once (≤ 3 lines, with your recommended option) and keep doing all work the question does not block. A pause or stop the user gave you stays in force until the user lifts it; if you hold one, quote in your NOW file and to the user exactly what it blocks and since when, so the user can decide.
7. **Heartbeat check.** On every turn put the time first in your NOW file. If the previous NOW time is > 30 min old, write `heartbeat_gap` with both times, re-create the single 15-min schedule if it is missing (it can be lost after an autocompact) and tell the user in one line.
8. **Idle accounts.** Every turn, list your owned accounts with 0 running sessions in the NOW file and give each one a job from §2 when one is available (2 sessions per account allowed; respect remaining weekly quota).
9. **C now (v26.1):** answer every request within 15 min (not 30). Do not wait to be asked: when D commits a refinement or A pushes a checkpoint/public file, review it at once (rule review, counters, leak check) and write the verdict to the bus. CN-5 refinement needs your GO by 14:00, so watch D's worktree commits from now on.

## 1. Requests you must answer (deadlines are hard)
| Request | Where | Your answer | Deadline |
|---|---|---|---|
| G1 data ready | `A2C.json → g1_data_ready` | `C2A.json → g1_leak_verdict` GO/NO-GO with reasons | 30 min |
| D's rule diff | `D2C.json → rule_review` | `C2D.json → rule_review` GO/NO-GO | 30 min |
| New public file | any row added to `PUBLIC.md` | counters row in `outputs/handoff/v22/C/v26-counters.md` + `C2A.json → public_diffs` | 45 min |
| Docker tar | `B2C.json → s1_ready` / `final_ready` | `C2B.json → tar_verdict` GO/NO-GO | 60 min |

## 2. Steps

### C0. Label-free counter tool (now → 05:00) → `v26C-C0.done`
`scripts/v26_counters.py <public.jsonl> <traces.jsonl> [--ref <ref traces>]` → JSON + one markdown row:
- empty-read samples; empty-then-ask; read-only stops; final asks; empty predictions;
- recovery fired / recovery produced a non-empty list (from `controller_recovery` trace events);
- **spurious-write proxy**: write calls whose app is not mentioned (by app keyword list from the catalog descriptions, generic, no public strings) in the current request or the history, and write calls following a read that returned empty;
- translator unchanged count; samples > 27.5 s on T4; timeouts@50;
- identity % vs a reference file (overall, new-app samples, seen-app samples).
Baseline = F4-final 54.46 traces (`outputs/kaggle/v25a-f4-0163eab2c0-both-01/collected/p{0,1}`). Publish as `C2A.json → spurious_counter` (path + usage) and send D the same.

### C1. Leak review of G1 data (when A asks) → `v26C-C1.done`
GO only if all hold: (1) every source id is a train id; (2) every error-table entry comes from a train clip (gold vs our cross-fit transcript); (3) no 5-gram of any G1 row occurs in public ASR transcripts of any of our public runs or in any string of `public_test_environment/` (scan with a script; report the count, must be 0 apart from generic phrases you list explicitly); (4) synthetic rows (G1f) come from the pinned private batches with their receipts; (5) rows executed in `ToolEnv` with final state = gold (A's receipts). NO-GO lists the offending rows; A removes them.

### C2. Rule review of D's controller (when D asks, and again at the Sun 21:00 freeze) → `v26C-C2.done`
GO only if: no string literal from public audio/transcripts/environments; rules keyed by tool type/schema only; never emits a write; all-off parity proven; limits (2 per call, 3 per sample) enforced in code with tests.

### C3. Counters for every public file (continuous) → `v26C-C3.done` at Mon 14:00
Run C0 on each new file within 45 min, append to `v26-counters.md`, write `C2A.json → public_diffs`. Flag to A/D (not the user) any file where spurious-write proxy rises by > 10 or timeouts@50 > 0.

### C4. Docker verdicts → `v26C-C4.done` at Mon 21:00
S1 (Sunday morning) per the v24 checklist; S2-pre (Monday ≤ 07:00); final image (Monday by 20:45). Checklist: tar integrity, image id after `docker load`, `--network none` smoke on 3 samples, kit validator, parity report present and ≤ 3 explained differences, config file matches `final_flags`, parameter table < 6B with LLM < 5B, no test data or absolute host paths in the image, offline env vars.

## 3. Calendar (VN)
| Time | Must be true |
|---|---|
| Sun 05:00 | counter tool published |
| Sun 07:00 | G1 leak verdict given (if A asked by 06:30) |
| Sun 09:00 | S1 verdict given |
| Sun 21:30 | rule review of the frozen controller given |
| Mon 07:00 | S2-pre verdict |
| **Mon 20:45** | final image verdict |

## 4. Messages
Vietnamese, ≤ 8 lines, `[C]`. Only for a NO-GO that blocks the user, or a missed calendar line.
