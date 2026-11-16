# LifeMate v26-B: Docker (lane B of 4)

Written by the reviewer **Sun 15/11/2026 ~02:00 VN** (times updated 02:00: portal closes Mon 23:59; **v26.1 anti-idle items added Sun 10:25, §R 5–9**) after the user stopped all four lanes and approved one all-in direction: **"Grounding chịu nhiễu ASR"** (plan, Vietnamese: `research/lifemate/huong-all-in-v26.md`). This file **replaces the plan of `codex-v24-B.md` (§3 B13–B14 and §4) and all v25 follow-ups**; B11/B12 (S1) stand as written there. The user re-pastes this file after every restart; §R says where to continue. **Packaging is ordered by the user** (14/11 12:21 and again with v26). Deadline: **portal closes Mon 16/11 23:59 VN; final tar handed to the user by Mon 21:00** (≥ 2 h upload margin).

**Lanes (v26).** A = G1 fine-tune arms + `final_llm`/`final_flags`. D = controller flags (`recover_empty_search`, `date_table`, `untranslated_fallback`), frozen Sun 21:00. **B (you) = S1 today; the final image Monday = chosen weights + D's frozen controller + flags from a config file.** C = independent checks and GO/NO-GO. Repo `~/Documents/ChatGPT/zaic`, worktree `.worktrees/ship`. Repo prose English. **Messages to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[B]`.**

Facts and S1 procedure: `research/lifemate/codex-v24-B.md` §0, §1, §2, B11, B12 (still valid). ASR work is closed: `asr_ship` = W-PL all5036 e4 (frozen).

## R. Resume
1. Save this file verbatim as `research/lifemate/codex-v26-B.md`; one line in `outputs/handoff/v22/B-NOW.md`: "v26-B active; S1 per v24-B B11/B12; final image per v26-B".
2. Read only: this file → `B-NOW.md` → `STATE.md` of the S1 release → `A2B.json`, `D2B.json`, `C2B.json` → your open claims (`V24B`, `V26B`).
3. Continue with the first unfinished step (DONE files `v24B-B11.done`, `v24B-B12.done`, then `v26B-<step>.done`). Never restart running S1 parity jobs.
4. One schedule: every 15 min "read outputs/handoff/v22/B-NOW.md and research/lifemate/codex-v26-B.md §R, then continue".

**[v26.1, Sun 15/11 10:25 VN — the user asked why the lanes keep idling; these items apply from now on]**
5. **No waiting turns.** A turn may end only after you started or advanced something. If your next step is blocked on another lane, do the next *unblocked* item of §2 (or of item 10) in the same turn; write the blocker in your NOW file and in the bus file of the lane you wait on. "Waiting / no new request / no action" is not a valid heartbeat result while any account you own is idle or any calendar line of yours is open.
6. **Questions to the user.** Ask once (≤ 3 lines, with your recommended option) and keep doing all work the question does not block. A pause or stop the user gave you stays in force until the user lifts it; if you hold one, quote in your NOW file and to the user exactly what it blocks and since when, so the user can decide.
7. **Heartbeat check.** On every turn put the time first in your NOW file. If the previous NOW time is > 30 min old, write `heartbeat_gap` with both times, re-create the single 15-min schedule if it is missing (it can be lost after an autocompact) and tell the user in one line.
8. **Idle accounts.** Every turn, list your owned accounts with 0 running sessions in the NOW file and give each one a job from §2 when one is available (2 sessions per account allowed; respect remaining weekly quota).
9. **B now (v26.1):** B is blocked on D's `controller_freeze` (prep 20:30, freeze 21:00). Do B22 (weights-swap rehearsal) now instead of tonight, plus any S2-pre work that does not need the freeze (image built with flags read from config, F4 weights already verified). When nothing is left, write `B-NOW.md: IDLE BY DESIGN until D2B.controller_freeze` with the time; the user may then close this chat and re-paste this file at 20:30.

## 1. Steps

### S1 (unchanged): finish B11 → B12
Seal S1 (F5-c1646 + W-PL all e4, 52.35 stack), C's GO, `[B]` message to the user recommending to use **Sunday's one Docker test on S1** (safety + proof that our image runs on the organisers' machine). Record the portal result in `B2A.json → s1_portal_test`; any failure is your top priority. After S1 is sealed, return **acc1** to A (`B2A.json → released_to_A`).

### B20. Final-image source with config-driven flags (Sun, after S1) → `v26B-B20.done`
- Base the final source on D's controller branch at the commit in `D2B.json → controller_freeze` (Sun 21:00). Before that, prepare everything else from the S1 source.
- Flags are read from `config/controller.json` inside the image (defaults = `D2B.json → controller_freeze.default_config`); changing them must not need code changes. Weights path also from config.
- Proof 1: with all flags off and S1 weights, output byte-identical to S1 on one full parity shard.
- Proof 2: with F4-final weights + D's flags, P50 parity on all 634 against D's scored CN-4 (or best) research file: target 634/634; ≤ 3 differences allowed only if explained in `parity.json`.
- Timing on T4: count samples > 27 s with production 30 s/27 s watchdog (P30) and report vs research.

### B21. Pre-build the F4-final + flags image (Sun 21:30 → Mon 06:00) → `v26B-B21.done`
Build, CPU smoke (3 samples, `--network none`), seal as **S2-pre**, C checks. This is the fallback final image if no G1 model wins.

### B22. Weights swap rehearsal (Sun night) → `v26B-B22.done`
Time a rebuild that changes only weights (G1 adapters are the same format as F4-final): target ≤ 3 h from weights download to sealed tar, excluding parity. Write it in `STATE.md`. This number decides whether a G1 model can still ship Monday.

### B23. Final image (Mon 14:00 → 21:00) → `v26B-B23.done`
- Trigger: `A2B.json → final_llm` + `final_flags` at **14:00** (latest 14:30).
- Same as S2-pre → set config, re-seal, done. Different weights → swap build, P50 parity against that model's own scored public file (all 634, two sessions per account), P30, notebook equality, CPU smoke, seal, `SUBMIT.md` (what was and was not measured; no RTX 5090 timing), C's GO.
- If the Docker-source output differs from the scored research file on > 3 samples and the cause cannot be fixed by 18:00, give the Docker output to A for slot T2-4/T2-5; if it scores lower than the research file, ship S2-pre.
- **Mon 20:30: no rebuild after this time.** If the final image is not sealed, parity-verified and GO by **21:00**, the final answer is S2-pre (or S1). **21:00: hand the final tar to the user** (path, size, MD5, parity result). The user uploads before 23:00 (portal closes 23:59); Monday's one Docker test is this image. Hand S2-pre to the user by Mon 12:00 anyway as a ready fallback.

## 2. Accounts
acc18, acc19, acc20 (and acc1 until S1 is sealed). Two sessions per account. acc13 is excluded by the user.

## 3. Calendar (VN)
| Time | Must be true |
|---|---|
| Sun 09:00 | S1 sealed, C GO, user has the S1 message |
| Sun 21:00 | final source based on D's frozen controller; Proof 1 running |
| Mon 06:00 | S2-pre (F4-final + flags) sealed, Proof 2 done |
| Mon 08:00 | swap rehearsal time in `STATE.md` |
| **Mon 14:00** | `final_llm` + `final_flags` read |
| **Mon 20:30** | no rebuild after this |
| **Mon 21:00** | final tar handed to the user (upload before 23:00) |

## 4. Messages
Vietnamese, ≤ 8 lines, numbers first, `[B]`. Only: S1 ready, final tar ready, a calendar line missed, a blocker.
