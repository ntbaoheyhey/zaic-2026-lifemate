# LifeMate v28: ONE Codex session for the last day (replaces lane A `codex-v27-single.md` and lane B `codex-v27-B.md`)

> **[v28.1] Mon 16/11 ~14:05 VN. READ THIS BOX FIRST; it overrides W1 step 4, W3, W4 and §T below.** User (14:01): *"tại sao lại build docker xong dừng lại, mình đã nói là 18h mới build mà? … hôm nay chỉ còn 1 lần nộp test (nếu thành công) thôi nên mình muốn dành cho bản final"*. The reviewer's v28 text ("hand the tar the moment C4 is GO … đây là bản cuối", "launch no new candidate jobs") was wrong; the user's rule is: **work until the 18:00 model freeze, then the final tar.**
> 1. **The c720 tar (`outputs/release/v27-g1d-c720/final-build-v279/zac2026_lifemate_v27_c720.tar.gz`, MD5 `0e4c5ece…`, C4 GO) is a PRE-BUILT CANDIDATE, not the final.** First action now: one `[V28]` correction to the user (≤ 4 lines): "tar c720 là bản dựng sẵn, CHƯA phải bản cuối; bạn có thể upload lên Drive trước cho kịp, nhưng **chưa nộp/test trên portal**; 18:00 mình chốt mô hình và báo bản nào nộp". Do not re-pack, re-check or delete it.
> 2. **The session does not stop before the final tar is chosen and handed.** "Healthy waiting / DONT_NOTIFY / stand by" is not allowed before 18:00 while any account is idle and public slots remain. The heartbeat stays active until the user reports the portal result or 23:59.
> 3. **Push the public score until 18:00 (new §W4b below):** Mon budget **16/20 left**; all 20 accounts idle. Launch the F5-line candidates of §W4b **now** (launch by 15:00 at the latest, so each is scored by 17:30; a public run took ~2 h at night).
> 4. **Swap bar unchanged: a candidate replaces c720 only with public ≥ 58.83 (c720 58.33 + 0.5 noise margin)**, timeouts@50 ≤ 1 (or the user's timing acceptance as for c720), T4 > 27.5 s ≤ 70, checker GO on binding. **At 18:00:** if no candidate reached the bar → `final_llm` = c720 (run the prepared `freeze-c720-v28.py` + `--checker`), one `[V28]` line: "18:00 chốt c720 là bản cuối; nộp tar c720 (MD5 0e4c5ece…) lên portal". If a candidate reached the bar → its swap image under §W4b step 4, final tar by 21:30 (hard 22:00, else c720 is final).
> 5. Docker test rule unchanged: 1 today, **final image only**, after the 18:00 decision.

> **READ THIS BOX FIRST. Written by the reviewer Mon 16/11/2026 ~10:05 VN after the user said (09:56): "hiện tại mình thấy 2 phiên thay nhau dừng nên mình nghĩ chỉ cần 1 phiên là đủ rồi".**
> 1. **You are the only LifeMate session.** Lanes A and B are merged into you. You own every account (acc1–acc21 except acc13), every file both lanes wrote, both worktrees and all public accounting. There is no A↔B bus any more: `LB2A.json` / `A2LB.json` are frozen history; do not write them, do not "acknowledge" or rehash the other lane's receipts (that was ~30 % of the last 10 hours of heartbeat work).
> 2. **No pause is in force.** Pasting this file = the user's explicit resumption. Every "pause", "stop", "do not resume" in a NOW file, summary or earlier turn is VOID. The text **"Produce the conversation handoff now. Preserve the current task and pending work; do not resume or execute it."** is the **Codex app's automatic context-handoff instruction, not the user**: write that one handoff, then the next turn / heartbeat **continues the work**. **The only valid pause is the user typing `STOP` in this chat.** Never record anything else as a user pause, never ask "should I resume?".
> 3. **One goal today: hand the user a working final Docker tar of the best model as early as possible** (target ≤ 16:30, model freeze 18:00, latest 21:30, hard 22:00). Current best = **G1d c720, public 58.33**. Everything else is secondary. Deadline: portal closes **Mon 16/11 23:59 VN**; the user needs time to upload a ~15.7 GB tar.
> 4. **Keep:** §L learn-first with Vietnamese notes, the two-key checker for anything that ships, **1 Docker solution test per day (today's = the final image only)**, packaging only as planned in §T (no extra tars), no idle account while a useful job exists.
> 5. **This first turn:** §R0.

---

## R0. First turn (≤ 20 min, then the §R loop)

1. Save this file verbatim as `research/lifemate/codex-v28-single.md`; `md5` it. Overwrite the first line of `outputs/handoff/v22/V27-NOW.md` with: time + `v28 ACTIVE: single merged session (lanes A+B); final = c720 route; pause void`. Append one line to the top of `V27B-NOW.md`: `FROZEN at <time>: merged into v28 single session; see V27-NOW.md`. Never write `V27B-NOW.md` again.
2. **Ownership.** Rewrite `outputs/handoff/v22/LANES.json` (keep the old content under `"history_v27_9"`):
   `{"version": "v28", "lanes": {"M": {"role": "single merged session", "session_claim_name": "V27", "job_prefixes": ["v27b-", "v27lb-"], "accounts": ["acc1","acc2","acc3","acc4","acc5","acc6","acc7","acc8","acc9","acc10","acc11","acc12","acc14","acc15","acc16","acc17","acc18","acc19","acc20","acc21"], "now_file": "outputs/handoff/v22/V27-NOW.md", "learn": "research/lifemate/v27-LEARN.md"}}, "transfers": []}`.
   New claims use session name **`V27`** and prefix `v27b-` (lane A's scripts already use them; do not invent a new session name). Old `V27LB` claims: close them with that name only if one is still open (none was at 09:49). If a lane-A script refuses an ex-B account because of the old `LANES.json` check, fix the check once (test + separate checker), do not hand-edit claims.
3. **Schedules: exactly one active LifeMate heartbeat, in this chat, every 15 min**, text: "read outputs/handoff/v22/V27-NOW.md and research/lifemate/codex-v28-single.md §R, then continue". The old chats had `lifemate-v27-m-t-phi-n-m-i-15-ph-t-2` (A) and `lifemate-v27-lane-b` (B): if you can see them, re-point A's to this chat and **pause B's**; if you cannot, create one new heartbeat and write in `V27-NOW.md` that both old ones must stay paused. Never two active.
4. Read: `V27-NOW.md` (account table) → `work/v27/README-c720-v279.md` (the checked c720 route; it is your procedure) → bottom 40 lines of `V27B-NOW.md` → `PUBLIC-BUDGET.md` header → `research/lifemate/v27-B-summary.md` (scores). Then **live refresh**: every claim RUNNING/QUEUED in `outputs/handoff/kaggle-claims.json`, quota of all 20 accounts, Mac disk. Live state wins.
5. Do §W1 step 0 (rescue registration) and §W2 (restart-cap check) in this turn if the five c720 jobs are still running; collect any job that already ended (§W1 step 1).

---

## S. State at Mon 10:00 VN (reviewer audit of both lanes since Sun 22:25; verify live)

**Public scores (user-reported, bound to file hashes):** BEST **G1d c720 = 58.33** (`outputs/public/v27.9-mon/15-g1d-c720.jsonl`, sha256 `599446b3…`, timeouts@50 0, T4 > 27.5 s = 62, A152 Δ +3.27; F5-init G1d retained checkpoint c720 + recovery+date cap3 on controller `453ae9f1`, frozen W-PL all5036 e4, α1). Others: G1d-final 58.14, soup(G1d first+final) 57.95, c1080 57.89, c1440 57.72, G1d-first 57.65, soup(G1d-first, G1g-first) 57.53, G1g-first 57.29; all F4-init files ≤ 56.68; F5 parent with same flags 55.69. **Budget: Sun 0/12, Mon 17/20 left** (no pending hand-off). Full table: `v27-B-summary.md`, `PUBLIC.md`, `PUBLIC-BUDGET.md`.

**Closed (do not reopen):** G1g-final (time cap 2072/2600, final NO-GO), G1e, weighted soups (no F5 uniform soup beat both parents), file13 (98 % identical), any new training/synthetic arm, everything closed in v27 §1. c1080 export plan stays an unlaunched reserve. Exports on Kaggle (G1d-final, c1440, soup(a,b), c720) are preserved; never download any of them except c720 (done).

**c720 ship route (lane A, `work/v27/README-c720-v279.md`):** export GO (`v27lb-g1d-c720-merge-01` v1, manifest `3ac25655…`), local download + independent tensor checker GO (16 files, 11,924,776,957 B), context GO (`cb396f3b…`, 2979 source files). **Five qualification jobs RUNNING since ~08:48–09:00**, cap 10800 s, finish_by 12:30: P50 p0 acc4, P50 p1 acc12, P30 p0 acc6, P30 p1 acc19, notebook p0 acc14. Then: collect + raw checker per job → aggregate + separate aggregate checker → seal → build (`lifemate:v27-g1d-c720-vk2-final`) → K1 → K5/K5b → static → CPU3 → export tar → K3 ×2 → C4 → hand. All scripts already prepared and checked (10 refusal cases).

**Why S3 (G1d-first) failed, and why it matters for c720:** S3 full parity NO-GO: P50 580/634. 53 of the 54 mismatches are `model_unavailable` fallbacks (ids public_0288…0351, 0.008 s each): in one P50 shard, **4 hard timeouts at ~49 s each killed the model worker; the runtime allows at most 3 worker restarts for the whole run (F2 in v27 §K2), so every later sample got a fallback line.** Plus 1 hard-timeout prefix, P30 58 unexpected (all explained by the failed P50 baseline or deadline prefixes), notebook 316/317 (8 vs 7 calls under the same hard cutoff, equal state). So S3 failed on T4 timing + the restart cap, not on model output. **c720 runs the same runtime (VK2 source `f616445c`) on T4**, so the same failure can hit one of its P50 shards by chance (c720's own public run had 0 timeouts@50, S3's had 1 and its parity run 5).

**Fallback already handed:** S2 = F4-final + CN-4 stack (public 55.62), `outputs/release/v26-s2-pre/final-build-v279/zac2026_lifemate_v27_s2pre.tar.gz`, 15,755,159,447 B, MD5 `374c4b8ef4fe2916f11e34e97844b8cc`, parity P50 634/634, P30 0 unexplained, notebook 317/317, K1–K5/K5b + C4 GO; link handed ~05:30. User download/upload not confirmed. S1/S1b are never fallbacks.

**Mac:** 119 GiB free at 09:49 (floors: ≥ 80 always, ≥ 95 before build/export/load). The two failed S1/S1b tars were deleted with user approval; no other deletion is authorised. On Sun the Claude desktop app held a VM file open and cost disk: if free space drops below 95 GiB before the c720 build, ask the user once to quit the Claude app (one line), as they did at 08:50.

**Accounts (quota h at 09:49):** busy: acc4 13.8, acc6 12.2, acc12 8.9, acc14 12.2, acc19 13.7 (c720 jobs). Idle: acc2 9.2, acc3 8.2, acc5 4.1, acc7 3.6, acc10 5.0, acc11 7.3, acc15 8.8, acc1 8.5, acc8 2.8, acc9 3.9, acc16 9.5, acc17 3.9, acc18 11.0, acc20 7.8, acc21 12.2.

**Code:** main checkout `codex/lifemate-autopilot` @ `8c0853b8`; ship source VK2 `f616445c` (`.worktrees/ship`); public tools in `.worktrees/lb` (branch `codex/v27-lb`, never merged into ship). 2199 tests / Ruff PASS at VK2.

**Why the two sessions "kept stopping" (for your own discipline):** neither crashed. A Codex chat only works inside a turn; each lane ended every heartbeat turn with a status message and then slept until the next 15-min heartbeat. Since ~08:45 lane B had no work left and lane A was waiting on the five c720 jobs, so both chats looked stopped, alternately. Many turns only re-hashed the other lane's receipts and re-wrote "no change". With one session there is no cross-lane checking; use waiting time for the next prepared step (§R step 5).

---

## R. Loop (every heartbeat, every restart, after every autocompact)

1. First line of `V27-NOW.md` = time + current stage (one line). If the previous update is > 30 min old, write `heartbeat_gap` with both times, re-create the heartbeat if missing, one line to the user.
2. Live refresh only of what can change: claims RUNNING/QUEUED, quota of accounts you may launch on, disk. One table, overwrite it (no new history rows per heartbeat).
3. Collect every job that ended; run its checker step at once.
4. Do the first open item of §W, and every §T line whose time has passed.
5. **No waiting turns.** A turn ends only after something was started, collected, checked, built or prepared. While GPU jobs run, prepare the next stage (dry-run the seal/build preflight, draft `SUBMIT.md`, write the final summary skeleton, prepare the hand-off message). If truly nothing is prepared-able, write one line `waiting on <job> (ETA)` and end the turn; do **not** re-verify finished receipts.
6. **Never re-run a completed stage** (download, export, checkers that already returned GO, score recorders). The README and receipts say what is done.
7. Messages to the user: **Vietnamese, ≤ 8 lines, numbers first, prefix `[V28]`**, only for: a tar to upload, a public file to submit, a missed §T line, a blocker, a decision only the user can make (ask once, with your recommendation, keep working on it).

---

## L. Learn first, then do (user rule, kept)

- **Before the first command of any NEW step** (a launch kind you have not done, a script change, a fix for an error, a selection rule), write the LEARN entry: English detail in `research/lifemate/v27-LEARN.md`, plus **one Vietnamese line appended (`>>`, never rewrite) to `research/lifemate/LEARN-NOTES.md`** in the form `- [V28 hh:mm] <việc>: đã học gì (nguồn) → quyết định/gate`, and after the result `- [V28 hh:mm] KẾT QUẢ <việc>: …`. A checker refuses a GO for a step without an earlier LEARN line.
- Sources in order, time-boxed: our own records (≤ 5 min) → official docs / installed source / exact error text (≤ 10 min) → small test before the full run. For an error: read the full log first, diagnosis in LEARN, at most one retry.
- **Routine steps already proven in this repo need only step 1** (the c720 route in `README-c720-v279.md` was learned and checked step by step this morning; just follow it). Learning must never make a §T line slip.
- Write one LEARN-NOTES line per real step, not per heartbeat. Heartbeats with no new step write nothing there.

---

## W. Work items (in order)

### W1. Ship c720 (top priority; procedure = `work/v27/README-c720-v279.md`)
0. **Rescue registration (now, before any c720 result is seen; LEARN entry first).** The S3 failure shows one P50 shard can be lost to T4 timing + the restart cap. Register in a new file `work/v27/c720-rescue-registry-v28.json` and launch, **once each**, a second attempt of **P50 p0, P50 p1 and notebook p0** (`…-02` job ids; same exact notebook/inputs/source as the first attempts, differing only in job id, as the S3 rescue pairs did) on the idle accounts with most quota (acc21, acc18, acc16 or acc2; each needs the same 6 physical GPU h + 1 h reserve; fresh quota check). Selection rule, fixed now: **a shard's first attempt counts; its rescue replaces it only if the checker classifies the first attempt's failure as infrastructure**: `model_unavailable` rows after restart-cap exhaustion, Kaggle ERROR/no output, kernel crash, or more than 3 hard-timeout prefixes at 50 s. Never pick between attempts by output similarity. Both attempts' raw files are kept. (P30 shards had no such failure on S3 or S2: no P30 rescue.) If the rescue launch cannot be ready by 11:30, skip it and write why.
1. **Collect at terminal** (`collect-c720-v279.py JOB`, then `checker/c720-qualification-v279.py JOB`) for each of the five jobs (and the rescues).
2. **Aggregate** (`aggregate-c720-v279.py`, then `--checker` separately). Full parity GO as in v27: P50 634 identical to the scored file `15-g1d-c720.jsonl` except at most **3** differences that are strict call prefixes from a hard timeout at 50 s; P30 0 unexplained (deadline prefixes are explained); notebook = CLI. If a P50 shard fails only by infrastructure (step 0 classes) and its rescue is GO, use the rescue per the registry. Timing on the parity P50: record timeouts@50 and T4 > 27.5 s.
3. **If parity GO:** seal → build → K1 → K5/K5b (producer + checker) → static → CPU3 (driver + checker; it resizes the idle VM and restores it; no other model/build running) → export `.tar.gz` + MD5/SHA256 → K3 by you and by the checker on the same MD5 → C4 GO. Docker rules: v27 `codex-v27-single.md` **§K and §K2 are still in force** (real `/code` directory, F1–F3, K1–K5/K5b). One build at a time; ≥ 95 GiB free before build and before export.
4. **Hand the tar the moment C4 is GO** (do not wait for 18:00; nothing in the pipeline can beat it, §W4): `[V28]` message with path, size, MD5, SHA256, parity numbers, K3/K5 verdicts, "đây là bản cuối (c720, public 58.33); upload lên Drive (Anyone with the link) rồi nộp link + MD5 trên portal; Docker test hôm nay chỉ dùng cho bản này". `SUBMIT.md` in the release folder (stack, public score, what was and was not measured: no RTX 5090 timing).
5. **If parity is NO-GO and the cause is not infrastructure** (real output differences in executed samples): write the diagnosis (LEARN first), tell the user in ≤ 4 lines, and **ship S2** (already handed, C4 GO) unless a tested fix can be built, parity-checked and C4 GO by 21:30. Do not start a second GPU route for another model (G1d-final has the same runtime and would hit the same cause).
6. **Ship timing gate** on the parity run: if timeouts@50 > 1 or T4 > 27.5 s > 70 while identity passes, the real grader (RTX 5090, 30 s mode) is faster than T4; ask the user once with both numbers and your recommendation (c720 if its P30 runs had 0 hard kills / 0 worker restarts, else S2); default after 45 min without an answer = that recommendation.

### W2. Restart-cap risk check (≤ 30 min, no GPU, no source change; do it while the c720 jobs run)
LEARN entry first. Read the runtime in `f616445c` (watchdog, soft deadline at 27.5 s, worker restart limit 3) and every production-mode (30 s) log we have: S2 P30 p0/p1, S3 P30 p0/p1, and c720 P30 when collected. Count hard kills and worker restarts in 30 s mode. Answer in LEARN + `SUBMIT.md` ("Known risk"): can the production path exhaust the 3-restart limit, and how often did it come close? **If every 30 s run shows 0 hard kills, keep the source unchanged** (any change now voids the parity evidence). If any 30 s run shows a hard kill, message the user once with the count and a recommendation; do not change the shipped source without their answer.

### W3. Model freeze 18:00
At 18:00 write `A2B.json → final_llm` / `final_flags` = c720 (or S2 if W1 step 5 applied), checker verifies the binding (file ↔ weights ↔ commit ↔ config). If c720's tar was already handed, one `[V28]` line: "18:00 chốt: c720 là bản cuối, tar đã giao lúc hh:mm". If c720's image is not yet C4 GO at 18:00, keep going until 21:30; **if not sealed + parity + C4 GO by 22:00, the final is S2** (say so in one line). No rebuild after 22:00.

### W4. Public submissions (ex-lane B; low priority, budget Mon 17 left)
Swap bar now = c720 + 0.5 = **58.83**; no measured or running candidate can reach it, so **launch no new candidate jobs** (no new soups, checkpoints or training). Use slots only for:
- the final image's own P50 parity output, **only if** it differs from `15-g1d-c720.jsonl` (if 634/634 identical, its score is already known: do not submit);
- the user's own choice (keep ≥ 4 reserve).
Record any score the user reports at once in `PUBLIC.md`, `PUBLIC-BUDGET.md`, `outputs/public/<job>.score.json` (exact file hash; never replay old score recorders). ≤ 4 files per message, each with path + sha256 + one-line reason.

### W4b. [v28.1] Public push until 18:00 (replaces W4's "launch no new candidate jobs")
LEARN entry first (§L step 1 + 3, ≤ 15 min: our soup results in `v27-B-summary.md`; checkpoint/weight averaging along one trajectory, e.g. Wortsman et al. 2022 model soups, Izmailov et al. 2018 SWA, Kaddour 2022 LAWA; what transfers: same-init same-run checkpoints average well, F5 soups so far landed between parents). Then launch **once each, now**, on the idle accounts with most quota (acc21, acc18, acc16, acc2, acc15, acc1, acc3; fresh quota check; same exact inference stack as c720: recovery+date cap3 on `453ae9f1`, W-PL all5036 e4, α1; reuse the tested B launchers in `.worktrees/lb` and `scripts/v27a_soup.py`, no new code path without a test + separate checker):
1. **soup(c720, c1080)** uniform (adjacent retained checkpoints of the G1d run; both scored 58.33 / 57.89).
2. **soup(c720, G1d-final)** uniform (the two best files, 58.33 / 58.14).
3. **soup(c720, c1080, c1440, G1d-final)** uniform (trajectory average of the four late checkpoints).
4. If quota and time allow (launch by 15:00): **soup(c360, c720, c1080, c1440, final)** (whole-run average).
Each job writes the public file; A152 is optional (in-sample, weak signal) and must never delay the public file. Hand each file the moment its checker GO lands (validator 634/634, binding GO, < 98 % identical to a scored file; ≤ 4 files per message, path + sha256 + one-line reason). Record each score at once. **Last score 17:30.**
**Make a swap possible before 22:00 (a rebuild after 18:00 takes ~5 h if started from zero):** for every candidate, **launch its weight export in parallel with its public job** (merge helper as for c720, private + organiser sharing). As soon as a candidate's public output exists, **launch its five parity jobs** (P50 p0/p1, P30 p0/p1, notebook; same registry pattern as c720) on idle accounts, even before its score, so they finish ~19:30. Download weights + build context only for the single best candidate and only after its score reaches 58.83 (disk ≥ 95 GiB; ask the user once to quit the Claude app if needed). Then seal → build → K1 → K5/K5b → static → CPU3 → tar → K3 ×2 → C4, exactly the c720 route. Unused exports/parity jobs cost only Kaggle quota, which expires tonight anyway.
If nothing reaches 58.83 by 17:30: stop new launches, keep results, and at 18:00 c720 is final (box item 4).

### W5. Final summary (with the final tar, by 21:30)
`research/lifemate/v28-final-summary.md` (Vietnamese headings fine, numbers exact): what ships (stack, public score, MD5), all public results (reuse `v27-B-summary.md`), why S3 failed, the restart-cap finding (W2), what was not measured. One `[V28]` message ≤ 8 lines. Then stand by until 23:59 for the user's portal result; record it in `SUBMIT.md`.

---

## T. Timeline (Mon 16/11, VN). Every line must be true at its time; a missed line = one `[V28]` line + what you do instead.

| Time | Must be true |
|---|---|
| 10:30 | R0 done: one heartbeat, `LANES.json` v28, NOW updated; rescue registry written |
| 11:30 | rescue attempts launched (or skipped with reason); W2 restart-cap check written |
| ~12:30 | five c720 jobs terminal; each collected + raw checker |
| 13:30 | aggregate + separate checker → parity GO / NO-GO (rescues collected when they land, ~14:00–14:30, if needed) |
| 14:00–14:30 | seal + build started (if GO) |
| **16:30 target** | c720 tar handed (C4 GO). Latest acceptable 18:30 |
| **18:00** | MODEL FREEZE: `final_llm` written (c720, or S2 under W1.5) |
| 21:30 | final tar handed in every case (hard 22:00, else S2 is final); `v28-final-summary.md` written |
| 22:00 → 23:59 | no rebuild; stand by for the user's upload/test; record the portal result |
| **[v28.1] 14:15** | correction sent: c720 tar = pre-built candidate, do not test/submit yet; W4b LEARN written |
| **[v28.1] 15:00** | all W4b candidate public jobs + their exports launched |
| [v28.1] ~17:00 | W4b public files handed as they land; parity jobs launched for each landed candidate |
| [v28.1] 17:30 | last score recorded; best candidate vs 58.83 decided |
| [v28.1] 18:00 | freeze: c720 final (prepared freeze script) unless a candidate ≥ 58.83 → its swap route, tar by 21:30 (hard 22:00, else c720) |

---

## 1. Rules still in force (short form; details in `codex-v27-single.md` §1 / §K / §K2)
- **Two-key rule:** anything that ships, is handed to the user, or becomes a gate is produced in one step and checked in a separate checker step that recomputes from raw files (`outputs/handoff/v22/C/v27C-<item>.json`, GO/NO-GO). No GO, no use. Do not add new checkers for steps that do not ship.
- A model ships only with a public score of its exact stack. α1 only. Controller `453ae9f1`, G1 config = recovery+date cap3 (frozen).
- No public/private test data in any training or tuning. No per-ID tuning on public.
- **Docker solution test: 1 per day; today's is the final image only.** Portal shows no container log: K5/K5b are the only proof of the output path. Never hand an image without parity + K1–K5/K5b + K3 (×2, same MD5) + C4 GO.
- **Packaging only as planned:** the only new tar today is the c720 final (or a fixed one under W1.5). No spare/rehearsal tars. Never delete sealed archives (S2, S3), DONE files, scored outputs; no other deletion without the user's approval.
- Disk ≥ 80 GiB always, ≥ 95 GiB before build/export/load.
- No inline nested Python in shell commands: write the operation to a file under `work/v27/`, `py_compile`, run.
- acc13 excluded. ≤ 2 GPU sessions per account; fresh quota check before every launch; never launch a job that cannot finish inside the quota or before it is needed.
- Claims only through `scripts/kaggle_claims.py`.
