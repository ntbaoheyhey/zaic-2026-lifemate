# LifeMate v26-D: grounding controller (lane D of 4)

Written by the reviewer **Sun 15/11/2026 ~02:00 VN** (times updated 02:00: portal closes Mon 23:59; **v26.1 anti-idle items added Sun 10:25, §R 5–9**) after the user stopped all four lanes and approved one all-in direction: **"Grounding chịu nhiễu ASR"** (plan, Vietnamese: `research/lifemate/huong-all-in-v26.md`). This file **replaces `codex-v25-D.md` and every earlier D prompt**. The user re-pastes this file (or "read research/lifemate/codex-v26-D.md and follow it") after every restart; §R says where to continue.

**Lanes (v26).** A = G1 data + G1 training + G1 public files. **D (you) = controller flags, their tests, A152 and public files of F4-final/F5-final with the flags.** B = Docker (S1 today, final image Monday). C = independent checks. Nobody touches another lane's files, jobs or accounts. Repo `~/Documents/ChatGPT/zaic`; work in your own worktree (`.worktrees/v26d`, branch `codex/v26-controller`, from the commit of the F4-final inference source pinned in `outputs/handoff/v22/v24A-solution1-inference-contract.json` / A's F4-final public run). Repo prose English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[D]`.**

Facts about the competition, kit, Kaggle helpers and bus files: read **§0 of `research/lifemate/codex-v24-A.md` (facts only; its plan is void)**. Corrections: grader GPU is 1× RTX 5090 32 GB, 30 s per sample; LLM < 5B, total < 6B.

## Why (read once)
F4-final public 54.46 traces (`outputs/kaggle/v25a-f4-0163eab2c0-both-01/collected/p{0,1}/public.traces.jsonl`): of 280 samples that call a new-app tool, **49 have a read that returned an empty list or `done=false` "không tìm thấy", and 24 end in `sys.ask_missing_info` right after it**; 21 more empties among the 354 others. Train gold has this in 0.3 % of samples. Cause: ASR mishears names (event titles, product names, train codes, places) and the model searches with the misheard words; the BTC search tools match by **substring** (`event_tickets.search` on name/category/venue; `_shop_match.match_items` substring, else ≥ half the meaningful tokens), so one wrong syllable → empty. An **empty query returns every item**; `train_bus_tickets.search`/`flights.search` without `date`/`type` return every trip between the two cities. When the model *sees* a list it repairs ASR errors well ("yến mật" → Yến mạch). `translator.translate` returns the text unchanged when the (misheard) sentence is not in its dictionary (10 samples).

## R. Resume (every start, every restart, after every autocompact)
1. Save this file verbatim as `research/lifemate/codex-v26-D.md`; one line to `outputs/handoff/v22/D-NOW.md`: "v26-D active, replaces v25-D".
2. Read only: this file → `D-NOW.md` → `A2D.json`, `B2D.json`, `C2D.json` → your open claims (session `V26D`, also old `V25D`) in `outputs/handoff/kaggle-claims.json` → bottom of `PUBLIC.md`.
3. Continue with the first step in §2 whose DONE file `outputs/handoff/v22/v26D-<step>.done` is missing.
4. One schedule in this chat: every 15 min "read outputs/handoff/v22/D-NOW.md and research/lifemate/codex-v26-D.md §R, then continue". Pause any other schedule.

**[v26.1, Sun 15/11 10:25 VN — the user asked why the lanes keep idling; these items apply from now on]**
5. **No waiting turns.** A turn may end only after you started or advanced something. If your next step is blocked on another lane, do the next *unblocked* item of §2 (or of item 10) in the same turn; write the blocker in your NOW file and in the bus file of the lane you wait on. "Waiting / no new request / no action" is not a valid heartbeat result while any account you own is idle or any calendar line of yours is open.
6. **Questions to the user.** Ask once (≤ 3 lines, with your recommended option) and keep doing all work the question does not block. A pause or stop the user gave you stays in force until the user lifts it; if you hold one, quote in your NOW file and to the user exactly what it blocks and since when, so the user can decide.
7. **Heartbeat check.** On every turn put the time first in your NOW file. If the previous NOW time is > 30 min old, write `heartbeat_gap` with both times, re-create the single 15-min schedule if it is missing (it can be lost after an autocompact) and tell the user in one line.
8. **Idle accounts.** Every turn, list your owned accounts with 0 running sessions in the NOW file and give each one a job from §2 when one is available (2 sessions per account allowed; respect remaining weekly quota).
9. **D now (v26.1):** CN-4 = 55.62 is the new BEST (recovery-only, cap3). Two of your jobs passed their expected end hours ago without collection (`v26d-f4-a152-token-off-01` acc4 ~07:33, `v26d-f5-public-recovery-01` acc6 ~09:04), acc14/acc16/acc17 are idle and the token-recovery A152 jobs (C GO 33feae61) are prepared but not launched. If the earlier user pause still blocks these, tell the user in one message exactly which jobs it blocks and that the 14:30 refinement / 15:00 CN-5 deadlines depend on it; do everything it does not block (analysis of CN-4 traces for refinements, code, C review requests). Once the user lifts it: collect both jobs, launch the token A152 jobs on idle accounts, have one refined public file by 14:30 (C GO by 14:00). **CN-5 fallback:** if no refinement passes the gates by 14:30, CN-5 = F5-final + recovery-only public file if it passes the same gates; else tell the user to skip CN-5.

## 1. Rules
- Every flag defaults **off**; with all flags off the code must give byte-identical output to the F4-final contract (prove on one full public shard or the P50 parity set B already has).
- Rules are **generic per tool type**, never per sample, never containing a string seen in public audio/transcripts/environments. Request C's review by writing `D2C.json → rule_review` (diff path, commit) after D1, after each refinement and at the 21:00 freeze; C answers in `C2D.json → rule_review` within 30 min; ship nothing with a NO-GO.
- Never generate a write call from the controller. Never read `*_environment/` files; everything goes through `ToolEnv` tools.
- Keep the 10-call budget and the soft deadline; every injected step is logged in the trace (`"controller_recovery": {...}`).
- No idle account you own (§3): when a job ends, the next queued job of §2 starts within 15 min.

## 2. Steps

### D0. Stop old D work (now) → `v26D-D0.done`
Cancel KB seg1 (acc5) and both R jobs (acc7, acc9) on Kaggle; collect whatever partial outputs exist (no analysis). Close their claims. Write `D2A.json → released: ["acc5","acc7","acc9"]` (A uses them for G1). Cards and R are closed for good.

### D1. Code the three flags (02:30 → 06:30) → `v26D-D1.done`
In `src/lifemate/native_agent.py` (+ new small modules, + `pipeline.py`/CLI/contract plumbing), exactly as below.

**`recover_empty_search`** — after an executed **read** call whose result has `ok: true` and every list field empty, or `done: false` with a not-found message:
1. If the call had a free-text argument (`query`, `name`, `near`, `destination`/`origin` text, etc. per catalog schema): re-issue the same tool with the argument **shortened**: fold diacritics-insensitively, drop the `_shop_match._STOP`-style filler words plus generic Vietnamese fillers (vé, chuyến, sự kiện, buổi, đêm, chương trình, …: a fixed generic list in code), keep the 1–2 longest remaining tokens.
2. If still empty: re-issue with that argument **empty** (`""`), which BTC tools treat as "all".
3. `train_bus_tickets.search` / `flights.search`: step 1 = drop `date` and `type`, keep origin/destination; no step 2.
4. `stocks.get_quote` not found → `stocks.get_portfolio` (if installed), else `stocks` list tool if one exists.
5. Never for `*.get` by id, `chat_ott.read_chat`, `email.read`, or tools without a free-text argument.
At most **2** recovery calls per original call and **3 per sample**. Each recovery call is inserted into the conversation **exactly as if the model had emitted it** (assistant native `<tool_call>` message + tool message with the real result), so the model continues normally and G1 (lane A) can train on the identical format. **Freeze and publish this format by 04:00** in `D2A.json → recovery_format` (one example conversation, the shortening function's name/path and its unit tests): A builds training data on it.

**`date_table`** — always add a compact date block to the system prompt (computed from `context.current_time` + `timezone`): hôm nay (thứ, ngày), ngày mai, ngày kia, cuối tuần này (T7, CN), thứ 2–CN tuần này and tuần sau with ISO dates, and the next 14 dates with weekday. Reuse `calendar_reference.py` internals; abstain if the clock is missing. Publish the exact rendering function in `D2A.json → date_table_format` by 04:00 (A trains with it).

**`untranslated_fallback`** — when `translator.translate` returns `translation == text` and `to_lang` differs from the text's language, append one short tool-side note to that tool message: the dictionary had no entry; if the user asked to save/send the translation, use your own translation of the intended sentence. (One sentence, Vietnamese, fixed text.)

Unit tests for all three on synthetic fixtures (no public strings). `ruff`. All-flags-off parity proof.

### D2. Offline replay count (06:00 → 06:30) → `v26D-D2.done`
On the stored F4-final public traces: for each sample, would `recover_empty_search` fire, and with which calls (run the recovery calls in a fresh `ToolEnv` replay of the trace's prefix; read-only, no model). Report: fires on N samples; recovery returns a non-empty list on M; median list length. Write `outputs/handoff/v22/v26D-replay.json` and one `[D]` line.

### D3. Measure (06:30 → 10:00) → `v26D-D3.done`
Weights = **F4-final c6188 α1**, ASR = W-PL all5036 e4, all other contract settings unchanged. Launch in parallel (2 sessions per account allowed):
- A152 dev: flags off; `recover_empty_search`; all three flags.
- **Public file `F4-final + all three flags`** (2 shards) → for slot **CN-4**.
- Public file `F4-final + recover_empty_search only` (2 shards) → reserve for CN-5.
For every public file record in `PUBLIC.md` (A owns the file; append your rows with `[D]` tag): empty-read count, empty-then-ask count (baseline 32), read-only-stop count, final asks, recovery fired count, samples > 27.5 s on T4 (baseline 38), timeouts@50. Gate before handing to the user: kit validator passes; timeouts@50 = 0; samples > 27.5 s increase ≤ 10 (else set max recovery per sample to 1 and rerun); A152 drop ≤ 1.0.
Hand the CN-4 file to the user by **10:30** with one `[D]` message (path, sha256, the counters above vs F4-final).

### D4. Second round (10:30 → 18:00) → `v26D-D4.done`
- When CN-4 is scored: if ≥ 55.5 → CN-5 = the best refinement (below); if < 54.0 → CN-5 = `recover_empty_search` only file (find what hurt); else CN-5 = refinement. Hand CN-5 by **15:00**.
- Refinements (from CN-4 traces, generic rules only, C approves each): which shortening fails, list-length caps, flight/train date logic, stocks. One refined public file by 14:30.
- **F5-final c4554 + best flags** public file by Sun 22:00 (Monday slot T2-3).
- 20:30: write `D2B.json → controller_freeze` = commit, flag names, default config for the final image (`{"recover_empty_search": true, "date_table": true, "untranslated_fallback": true}` or the subset the scores support), and the all-off parity proof. **Code freezes Sun 21:00**; after that only config values change.

### D5. Monday → `v26D-D5.done`
- Answer B's parity questions within 30 min.
- Run any public file A asks for on your accounts (G1 arms with flags) when A is short of eval sessions.
- Mon 13:30: confirm to A which flag config each Monday score used; A writes `final_llm` + `final_flags`.

## 3. Accounts
D owns **acc4, acc6, acc17, acc14, acc16** (eval / A152 / public). acc5, acc7, acc9 go to A after D0. Check each account's remaining weekly quota before launch (`scripts/job_status.py` quota call, as in `kaggle-concurrency.json`); never start a job that cannot finish inside the remaining quota. acc13 is excluded by the user. 2 GPU sessions per account allowed.

## 4. Calendar (VN)
| Time | Must be true |
|---|---|
| Sun 03:00 | D0 done, accounts released |
| **Sun 04:00** | `recovery_format` + `date_table_format` in `D2A.json` |
| Sun 06:30 | flags coded, tested, all-off parity proven; replay count reported |
| **Sun 10:30** | CN-4 file handed to the user |
| **Sun 15:00** | CN-5 file handed |
| **Sun 21:00** | controller code frozen; `controller_freeze` in `D2B.json` |
| Sun 22:00 | F5-final + flags public file ready (T2-3) |

## 5. Messages
Vietnamese, ≤ 8 lines, numbers first, `[D]`. Only for: file ready to upload, a calendar line missed, a blocker. Never paste code.
