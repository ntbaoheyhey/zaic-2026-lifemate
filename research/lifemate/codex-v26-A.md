# LifeMate v26-A: G1 grounding fine-tune (lane A of 4)

Written by the reviewer **Sun 15/11/2026 ~02:00 VN** (times updated 02:00: portal closes Mon 23:59; **v26.1 anti-idle items added Sun 10:25, §R 5–9**) after the user stopped all four lanes and approved one all-in direction: **"Grounding chịu nhiễu ASR"** (plan, Vietnamese: `research/lifemate/huong-all-in-v26.md`). This file **replaces `codex-v24-A.md` (its plan), all v25 follow-ups and every earlier A prompt**. The user re-pastes this file (or "read research/lifemate/codex-v26-A.md and follow it") after every restart; §R says where to continue. The user's instruction: high risk, high return, **no idle GPU**.

**Lanes (v26).** **A (you) = G1 training data, G1 training arms, G1 public files, `PUBLIC.md`, `A2B.json` (`final_llm`, `final_flags`).** D = controller flags (`recover_empty_search`, `date_table`, `untranslated_fallback`), A152/public of F4-final/F5-final with flags, Sunday slots CN-4/CN-5. B = Docker. C = independent checks (including a leak check of your G1 data). Nobody touches another lane's files, jobs or accounts. Repo `~/Documents/ChatGPT/zaic`, training worktree `.worktrees/train`. Repo prose English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[A]`.**

Facts (competition, kit, Kaggle helpers, bus, rules): **§0 of `research/lifemate/codex-v24-A.md` (facts only; its plan and §3–§4 are void)**. Corrections: grader = 1× RTX 5090 32 GB, 30 s/sample; LLM < 5B, total < 6B.

## Why (read once)
- LLM variants trained like before have saturated on public: F4-final 54.46, F5-final 54.26, F4syn 53.99, soups — all within 0.5 (noise ≈ 2). Synthetic new-app rows did not help (F4syn −0.47). Dev on seen apps ≈ 78 vs public 54.
- The failure the training data never shows: in F4-final public traces, **49/280 new-app samples hit an empty search and 24 then ask**; train gold has empty searches in 0.3 % of samples. Cause: ASR mishears a name, the model searches with it, BTC search is substring-based → empty → the model gives up. When the model sees the list it picks well despite ASR errors.
- Other failure classes seen in a manual read of ~80 new-app traces: ordinary words misheard → **spurious writes** (an extra `chat_ott.send_message`, `calendar.update_event`), wrong pick from a list (train code SE5 vs SC5, macca vs cashew), relative-date slips.
- G1 teaches exactly those, with **real** ASR errors taken from our own cross-fit transcripts of train clips, on top of F4-final.

## R. Resume (every start, every restart, after every autocompact)
1. Save this file verbatim as `research/lifemate/codex-v26-A.md`; one line in `outputs/handoff/v22/A-NOW.md`: "v26-A active, replaces v24-A".
2. Read only: this file → `A-NOW.md` → `D2A.json` (`released`, `recovery_format`, `date_table_format`) → `C2A.json` (`g1_leak_verdict`, `public_diffs`) → `B2A.json` → your open claims (sessions `V24A`, `V26A`) → bottom of `PUBLIC.md`.
3. Continue with the first step in §2 whose DONE file `outputs/handoff/v22/v26A-<step>.done` is missing.
4. One schedule: every 15 min "read outputs/handoff/v22/A-NOW.md and research/lifemate/codex-v26-A.md §R, then continue". Pause any other schedule.

**[v26.1, Sun 15/11 10:25 VN — the user asked why the lanes keep idling; these items apply from now on]**
5. **No waiting turns.** A turn may end only after you started or advanced something. If your next step is blocked on another lane, do the next *unblocked* item of §2 (or of item 10) in the same turn; write the blocker in your NOW file and in the bus file of the lane you wait on. "Waiting / no new request / no action" is not a valid heartbeat result while any account you own is idle or any calendar line of yours is open.
6. **Questions to the user.** Ask once (≤ 3 lines, with your recommended option) and keep doing all work the question does not block. A pause or stop the user gave you stays in force until the user lifts it; if you hold one, quote in your NOW file and to the user exactly what it blocks and since when, so the user can decide.
7. **Heartbeat check.** On every turn put the time first in your NOW file. If the previous NOW time is > 30 min old, write `heartbeat_gap` with both times, re-create the single 15-min schedule if it is missing (it can be lost after an autocompact) and tell the user in one line.
8. **Idle accounts.** Every turn, list your owned accounts with 0 running sessions in the NOW file and give each one a job from §2 when one is available (2 sessions per account allowed; respect remaining weekly quota).
9. **A now (v26.1):** acc2, acc5, acc11, acc12, acc15, acc21 have no job (only 6 arms on acc1/3/7/8/9/10). Use them now instead of waiting for 13:00: (a) as soon as any arm pushes a checkpoint, run A152 + counters on it (date_table on, same gate as the pilot) on an idle account; (b) start A4 public files from the first checkpoint of each arm that passes that gate, instead of waiting for the final; (c) if no checkpoint is available yet, coordinate with D on the F4-final + CN-4 config (recovery-only cap3, 55.62) A152 reference with date_table on, which D needs by 13:30, and offer an idle account for it in `A2D.json`.

## 1. Rules
- **No public/private test data in any training input**: no public audio, transcripts, environment strings, or anything derived from reading public traces. The G1 error table comes **only** from train clips (gold `audio_text` vs our cross-fit transcripts). C must return `g1_leak_verdict: GO` before any G1 job launches (C answers within 30 min of `A2C.json → g1_data_ready`).
- α1 only. Every arm's first checkpoint is its pilot (gate in A3); a failed pilot stops that arm and its account goes to the next queued job.
- **No idle account.** Every account you own runs one of §2's jobs or a public file at all times until Mon 14:00; two sessions per account are allowed (measured, `kaggle-concurrency.json`). Check each account's remaining weekly quota before launch and never start a job that cannot finish inside it (no reset before the deadline).
- Training rows that include tool results must be produced by **executing in a real `ToolEnv`** from the sample's initial state; drop any row whose final state hash differs from gold.
- G1 rows use **exactly** D's `recovery_format` and `date_table_format` (D publishes both by 04:00 in `D2A.json`). Every G1 model is evaluated and shipped with `date_table` on.

## 2. Steps

### A0. Stop the old plan (now) → `v26A-A0.done`
Cancel on Kaggle and close claims: `v24a-f4-c-01` (acc15), `v24a-f5-c-01` (acc11), `v24a-f5-s50-01` (acc12), `v24a-f5syn-c-01` (acc8), `v25a-f5syn-…-both-01` (acc2), `v25a-soup-f4-f4syn-…-both-01` (acc3), and anything W2a/W2b. Collect partial outputs without analysis. The Sunday slots are D's now; no A file goes to the user on Sunday. Record in `A-NOW.md`.

### A1. Error table from train cross-fit (now → 04:30) → `v26A-A1.done`
Inputs: gold `audio_text` (and history turn texts) from the labelled train (`~/Downloads/train+public_test/train/train.jsonl`), W-PM cross-fit transcripts `outputs/handoff/v22/asr-crossfit-wpm-transcripts.jsonl` (5,036 clips, held-out folds), and the older ASR2 cross-fit `asr-crossfit-transcripts.jsonl` as a second error source.
1. Syllable-level alignment (gold vs ASR) per clip; extract substitution/insertion/deletion spans.
2. Tag spans that overlap a **string argument value of that sample's gold calls** (names, titles, places, codes, product/event words, numbers) → `entity_errors`; spans that change a verb/condition/quantity word → `meaning_errors`.
3. Write `outputs/handoff/v22/A/g1/error-table.jsonl` (clip, gold span, asr span, class) + stats (counts per class, examples). One `[A]` line with counts.

### A2. Build G1 data (03:30 → 07:00) → `v26A-A2.done`
All from train samples (and C's private synthetic new-app batches for G1f only), executed in `ToolEnv`, target = gold. Row types:
- **T1 name-noise recovery (core).** Samples whose gold has a read with a free-text argument that appears in the transcript. Replace that span in the transcript with an ASR-corrupted version (prefer the clip's own real error from A1; else sample a substitution of the same class from the table). Target trajectory: (a) the read with D's **shortened** form of the corrupted text; (b) if the real `ToolEnv` returns empty, the read with the empty argument (D's format); (c) the gold continuation with the gold ID picked from the returned list. Train/bus/flights: drop `date`/`type` step. Keep only rows whose final state equals gold. Target ≥ 1,500 rows.
- **T2 hard-noise, no spurious writes.** Cross-fit transcripts with ≥ 1 `meaning_errors` span or CER ≥ 15 %, target = gold calls exactly (teaches "garbled words are not new requests"). Up to 1,500 rows.
- **T3 date table.** Every G1 row (and every replayed F4 row in the mix) carries the `date_table` block; additionally oversample gold samples with relative dates (mai, tuần sau, thứ X, cuối tuần) ×2.
- **T4 list choice.** Samples whose gold picks one item from a search result: re-run the search with the empty argument so the list is the full inventory, target = gold ID (teaches picking from long lists with near-miss names). Up to 1,000 rows.
- Mix for an arm = F4-final's own training mix (replay) + G1 rows at the arm's share (§2 A3). Same tokenizer, chat template, loss masking (assistant turns only), context ≤ 16,384.
Write `A2C.json → g1_data_ready` (paths, row counts per type, sha256) and wait for `C2A.json → g1_leak_verdict`. Meanwhile pre-stage datasets on Kaggle (private).

### A3. Launch G1 arms (07:00) → `v26A-A3.done`
Init = F4-final c6188 adapter state (exact optimizer state not required), LR = 0.5 × F4's final LR schedule peak, cosine to 0, one pass over G1 rows (+ replay), save a checkpoint every ≈ 1.5 h; budget ≤ 14 h so every arm ends by **Sun 22:00** (portal closes Mon 23:59).

| Arm | Init | G1 share | Types | Seed | Account (suggested) |
|---|---|---:|---|---:|---|
| **G1a** | F4-final | 30 % | T1+T2+T3+T4 | 1 | acc15 |
| G1b | F4-final | 30 % | T1+T3+T4 (no T2) | 1 | acc11 |
| G1c | F4-final | 30 % | T1+T2+T3+T4 | 2 | acc12 |
| G1d | **F5-final** c4554 | 30 % | T1+T2+T3+T4 | 1 | acc8 |
| G1e | F4-final | 50 % | T1+T2+T3+T4 | 1 | acc2 |
| G1f | F4-final | 30 % + 15 % new-app synth rows with T1/T4 noise | all | 1 | acc5 |

Pilot gate at the first checkpoint (all measured **with `date_table` on** for both sides, parent = F4-final or F5-final + `date_table`): A152 ≥ parent − 1.0; empties ≤ parent + 2; NaN/inf → stop. Fail → stop the arm, move its account to public files.

### A4. Public files (Sun 13:00 → Mon 08:00) → `v26A-A4.done`
- For each arm's **final** checkpoint (and the mid checkpoint of G1a as an early read at ~13:00): public file with ASR W-PL all5036 e4 and D's frozen flags (`D2B.json → controller_freeze`, all three on unless D says otherwise). Use your second session per account plus acc3, acc7, acc9, acc10, acc21.
- Per file in `PUBLIC.md`: sha256, empties, empty-then-ask (F4+flags reference from D), read-only stops, final asks, C's label-free spurious-write counter (`C2A.json → spurious_counter`), timeouts@50, > 27.5 s on T4, identity % vs F4-final+flags.
- Rank arms by: label-free counters first (empty-then-ask, read-only stops), then A152. Write the ranked list to `A2U.json` by **Mon 08:00**.

### A5. Monday slots and `final_llm` → `v26A-A5.done`
- **T2-1, T2-2 (≤ 09:00):** the top two G1 files from the ranked list. One `[A]` message with both paths and the counters.
- **T2-3:** D's F5-final + flags file. **T2-4:** B's Docker output (parity). **T2-5:** the third G1 file, or a uniform soup of the two best G1 adapters if both beat F4+flags (CN-4) by ≥ 0.5.
- **Mon 14:00: write `A2B.json → final_llm` + `final_flags`** = the highest public score among files whose exact stack can ship; a G1 model must beat the best F4-final+flags score by ≥ 0.5, otherwise ship F4-final + flags. Never a model without a public score. One `[A]` line.

## 3. Accounts
A owns acc1 (back from B when S1 is sealed), acc2, acc3, acc8, acc10, acc11, acc12, acc15, acc21, plus acc5, acc7, acc9 from D (`D2A.json → released`). D owns acc4, acc6, acc14, acc16, acc17. B owns acc18, acc19, acc20. **acc13 is excluded by the user.**

## 4. Calendar (VN)
| Time | Must be true |
|---|---|
| Sun 03:00 | A0 done |
| Sun 04:30 | error table written |
| **Sun 07:00** | G1 data ready, C GO, ≥ 5 arms launched |
| Sun 09:30 | all pilots judged |
| Sun 13:30 | G1a mid-checkpoint public file running |
| **Sun 22:00** | all arms finished |
| Mon 08:00 | ranked list written |
| **Mon 09:00** | T2-1, T2-2 handed to the user |
| **Mon 14:00** | `final_llm` + `final_flags` in `A2B.json` |

## 5. Messages
Vietnamese, ≤ 8 lines, numbers first, `[A]`. Only: a file to upload, a calendar line missed, a blocker, `final_llm`.
