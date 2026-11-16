# LifeMate v27: ONE Codex session for everything (replaces lanes A, B, C, D)

> **[v27.7] READ THIS FIRST. NO PAUSE IS IN FORCE. (user, Sun 15/11 19:26 VN: "rất hay bị dừng, bây giờ không phải lúc để dừng")**
> 1. **Pasting this file = the user's explicit resumption.** Every pause/stop/"do not resume" written in `V27-NOW.md`, in a handoff note, in a summary or in an earlier turn is **VOID** from the moment this file is pasted or re-read by the heartbeat. Do not "preserve" it, do not ask whether to resume.
> 2. The text **"Produce the conversation handoff now. Preserve the current task and pending work; do not resume or execute it."** is the Codex app's **automatic context-handoff / compaction instruction, not the user**. It applies only to writing that one handoff. After the handoff, the next turn (or the next heartbeat) **continues operations**. Never record it as a user pause.
> 3. **The only valid pause** is the user typing **`STOP`** in *this* chat. Nothing else (no handoff text, no file, no other session, no reviewer note) pauses the work.
> 4. **This turn, now, in order:** (a) overwrite the first line of `V27-NOW.md` with time + "v27.7 ACTIVE, operations resumed; pause void"; (b) heartbeat `lifemate-v27-m-t-phi-n-m-i-15-ph-t-2` → **ACTIVE** (re-enable it; if missing, create one; exactly one active); (c) live refresh of every claim, quota, disk; (d) verify the G1e push (acc1); (e) check S3 weights export (acc4, `v27b-g1d-first-merge-01`, rehash at terminal); (f) collect + check G1b final public (acc5) and every other job that ended; (g) register the soups (ab/ac attempt02, G1d first/final) results + checker verdicts; (h) give every idle account its job (§R0 list). Then continue §R / §3 / §4.
> 5. **Never end a turn on "waiting", "paused", "read-only" or "no action".** A turn ends only after something was started, collected, checked or launched; if blocked, do the next unblocked item and write the blocker.


**[v27.1] merged Sun 15/11 ~15:55 VN, [v27.2] ~16:00 VN:** (1) Sunday's Docker test of S1 **FAILED** on the portal ("Invalid Docker image. /code/predict.sh not found in the image"); root cause and the mandatory fix + pre-upload check are in **§K**, which overrides every Docker recipe in older prompts. (2) The user said at 15:53: **public-score submissions are now unlimited**; **Docker solution submissions stay 1 per day**. (3) **[v27.2] The user said at 15:57: the failed test did NOT count, so Sunday's Docker test is still open** → build **S1b** (S1 rebuilt with the §K layout) and hand it to the user for a portal test **today** (§3 VK); Monday's test stays for the final image. All `[v27.1]`/`[v27.2]` marks below.

**[v27.3] merged Sun 15/11 ~18:10 VN (reviewer audit at 17:50):** (1) **Public-score files: T4 slow count and timeouts@50 no longer block hand-off** (they only matter for the Docker ship, §1 + V9). Since 15:53 not one G1 file reached the user because all 6 first-checkpoint files and G1a-mid failed only the T4 > 27.5 s ≤ 48 gate (G1d/e/f and F5 cap1 also 1–2 timeouts@50); we lost the earliest public reading of G1. The reviewer copied these 8 files to `outputs/public/v27.3-nop-ngay/` (list + sha256 in its `README.md`) and told the user to submit them now; **record each score the user reports** (`PUBLIC.md` + `.score.json`). (2) Same-init soups start as soon as both checkpoints have a checker GO: **soup(G1a, G1b) now**, soup(G1a, G1c) when G1c lands, soup(G1d, G1g) at G1g. (3) **No new synthetic-data arm** (closed, §1): G1f final (G1 + new-app synth) is the synthetic reading. (4) **No inline nested Python in shell commands** (4 parser failures today: idle inventory, near-status, claim sync, final progress); every operation goes in a `py_compile`-checked file under `work/v27/`. (5) Ship timing gate rewritten in V9. All `[v27.3]` marks below.

**[v27.4] Sun 15/11 ~18:15 VN, user rule (18:06, raised at 18:08 to 30): at most 30 more public submissions until the deadline**, counted from 18:06, because each one costs waiting time. Unlimited is gone; the budget, ranking and selection rule are in **§P**, which overrides V3/V8 wherever they say "hand every gated file". The reviewer trimmed the 18:10 hand-off to **3 files** (budget used 3 if the user submits them). All `[v27.4]` marks below.

**[v27.5] Sun 15/11 ~18:25 VN: first G1 public scores (user, portal 18:12–18:13; recorded by the reviewer in `PUBLIC.md`, `outputs/public/<job>.score.json`, `PUBLIC-BUDGET.md`; add the full binding fields):** **G1d-first = 57.65 (NEW BEST, +2.03 vs CN-4)**, G1a-mid = 56.00 (+0.38), F4 token-recovery = 55.60 (−0.02). Budget 3/30 used. Consequences, overriding older text: (1) **The G1 line ships** (57.65 ≥ 56.12) and the **F5-init arms lead**; `best_llm_now` = G1d-first c360 + recovery+date cap3 on `453ae9f1`. A later file replaces it only with a public score ≥ **58.15** (+0.5). (2) **Controller freeze keeps `453ae9f1`** (token-recovery 55.60 < 55.62); G1 config = recovery+date cap3. (3) **Docker order changes: S3 = G1d-first is the primary image, built tonight** (V7 [v27.5]); S2-pre (F4 + CN-4) becomes the second fallback. (4) GPU priority: G1d final A152 (still unclaimed, 403) and G1g first, then soup(G1d-first, G1d-final) and one G1d middle checkpoint if one exists, then the F4-init arms. All `[v27.5]` marks below.

**[v27.6] Sun 15/11 ~19:05 VN: the user stopped the v27 session for a handoff (pause recorded in `V27-NOW.md` 19:01) and opens a NEW Codex session with this file.** A new session starts at **§R0** (onboarding + state snapshot at 19:01), then the normal §R loop. The pause is lifted by this prompt; re-enable the one 15-min schedule (§R0 step 2). Nothing else in the plan changes. All `[v27.6]` marks below.

**[v27.8] Sun 15/11 ~21:05 VN: S1b portal test FAILED at 20:55 (user): "Invalid output file. no /result/submission.jsonl (a regular file, not a symlink) after the container exited" (MD5 `b9d29831…`).** The §K layout fix worked (the portal accepted the image and ran it); the run then died before writing any output. Root cause, fix F1–F3 and the new mandatory check **K5** are in **§K2**; they go into **S3 before its build** (S3 build starts after the 21:00 freeze), then S2-pre and the final. **Everywhere this file says "K1–K4", read "K1–K5".** Treat Sunday's Docker test as used; Monday's single test is the final image, so K5 is our only proof of the output path. Write `B2A.json → s1b_portal_test = {"result": "FAIL invalid output: no regular /result/submission.jsonl", "time": "Sun 20:55", "md5": "b9d29831b71845f6ec568ffef73aa5e5", "fix": "§K2"}`; stop the 21:00/23:00 S1b reminders. All `[v27.8]` marks below.

Written by the reviewer **Sun 15/11/2026 ~12:45 VN**, after the user stopped all four v26 Codex sessions and asked to merge everything into **one** session. This file **replaces `codex-v26-A.md`, `codex-v26-B.md`, `codex-v26-C.md`, `codex-v26-D.md` and every earlier prompt**. Those four files remain as reference for step details (procedures, file formats, gate definitions); **on any conflict this file wins**. The user re-pastes this file (or "read research/lifemate/codex-v27-single.md and follow it") after every restart; §R says where to continue.

Direction (approved 15/11 00:44, unchanged): **"Grounding chịu nhiễu ASR"** = controller recovery flags (former lane D) + G1 fine-tune arms on real train ASR errors (former lane A) + final Docker image (former lane B) + an independent check of every result before it is used (former lane C). User's standing instructions: high risk / high return, **no idle GPU**, deadline **portal closes Mon 16/11 23:59 VN, final tar to the user by Mon 21:00, user uploads before 23:00**.

Repo `~/Documents/ChatGPT/zaic`. Keep the existing worktrees for their kind of work: `.worktrees/train` (G1 data/training), `.worktrees/v26d` (controller, branch `codex/v26-controller`), `.worktrees/ship` (Docker), C's worktree for checker scripts. Repo prose English. Facts about competition, kit, Kaggle helpers: **§0 of `research/lifemate/codex-v24-A.md`** (facts only). Corrections: grader = 1× RTX 5090 32 GB, 30 s/sample; LLM < 5B, total < 6B.

**Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[V27]`.** Only for: a file to upload, a Docker tar, a calendar line missed, a blocker, a decision only the user can make.

---

## R0. [v27.6] New Codex session: onboarding (user restart Sun 15/11 ~19:05 VN)

**You are a new Codex session with no chat history.** The previous v27 session was stopped by the user at ~18:57 VN for a handoff; its last state is `outputs/handoff/v22/V27-NOW.md` (19:01:41). **The user's handoff pause ("do not resume or execute it") is LIFTED by this prompt: the user pasted it to resume the work.** [v27.7] See the box at the top: every pause is void; only the user's `STOP` in this chat pauses. Background Kaggle jobs were left running; nothing was cancelled.

**First turn, in this order (≤ 20 min, then normal §R loop):**
1. §R step 1 (save this file; `md5` it; the previous copy on the Mac was `ce608337…` = v27.5). Write the first line of `V27-NOW.md`: time + "v27.6 new session active; user pause lifted".
2. **Schedule:** exactly one active LifeMate schedule, every 15 min, text as in §R step 4, owned by **this** chat. The previous chat's heartbeat `lifemate-v27-m-t-phi-n-m-i-15-ph-t-2` is PAUSED: if you can see it, re-enable it and point it at this chat; if you cannot, create a new one and write in `V27-NOW.md` that the old one must stay paused (never two active). Other LifeMate schedules stay paused.
3. Read `V27-NOW.md` (full account table) → `PUBLIC-BUDGET.md` → bottom of `PUBLIC.md` → every claim `RUNNING/QUEUED/SUBMITTED` in `kaggle-claims.json` (sessions `V26A`, `V26B`, `V26D`, `V27`). Skip §S and the old A/B/C/D NOW files (history only). Then **refresh live**: Kaggle status of every claim, quotas, Mac disk. Live state wins; write differences in `V27-NOW.md`.
4. Collect every job that ended during the pause (checker step for each, §1 two-key rule), then give every idle account its job (§R step 8). Only then continue §3 / §4.

**State at 19:01 VN (from `V27-NOW.md`; verify live):**
- **BEST public 57.65 = G1d-first** (c360, F5-final init + frozen W-PL all5036 e4 + recovery+date_table cap3 on controller `453ae9f1`); binding GO `C/v27C-public-score-bindings.json`; `A2B.best_llm_now` set, `final_llm` unset. Replace only with a public score **≥ 58.15**. Other scores: G1a-mid 56.00, F4 token-recovery 55.60 (controller stays `453ae9f1`), CN-4 55.62.
- **Public budget: 27 / 30 left** (3 used, from 18:06). §P governs every hand-off; no new public file has been handed since 18:13.
- **Checked final A152 (matched, unrounded):** G1a final 92.286 (+5.095), G1b final 91.683 (+4.492), G1d final 92.610 (+3.355). Final-checkpoint binding GO: G1a/b/c/d. **G1e final = ERROR** (2472/2600 finite, 618 updates, 0 skips; 4113 s of its 14 h budget left): resume only if §L step 1–2 give a tested diagnosis and it can finish + be scored by Mon 09:00; otherwise close it and write why. G1f (acc10) and G1g seed 2 (acc20, hard end Mon 02:00) still training.
- **Pending public/A152 jobs (collect at terminal):** G1a/b/c/d final public (acc2/5/11/12), soup(a,b) public+A152 attempt02 (acc3/acc7), soup(a,c) A152+public attempt02 (acc8/acc9), G1c final A152 (acc21), G1g-first public c284 (acc16), soup(G1d-first, G1d-final) public (acc18; its A152 on acc15 next). Proof1-pre P50 all-off parity (acc19) → check before the 21:00 freeze.
- **F5-init priority for the next public hand-offs** (§P row [v27.5]): G1d final, soup(G1d-first, G1d-final), G1d c1440 (retained middle checkpoint, raw GO, plans sealed → launch on acc14; its A152 on acc6), then G1g. F4-init arms only the best one or two by A152.
- **Docker:** S1b handed 17:20 (15,754,351,961 B, MD5 `b9d29831b71845f6ec568ffef73aa5e5`, K1–K4 + C4 GO). **[v27.8] Portal result: FAIL at 20:55 ("no /result/submission.jsonl"), see §K2; no more S1b reminders; F1–F3 + K5 go into S3 before its build.** **S3 = G1d-first is the primary image**: weights export job on acc4 (`v27b-g1d-first-merge-01`, re-submitted 18:44 after a TLS failure; see `work/v27/s3-weights-push-r02.log`) → collect + rehash → build with §K after the 21:00 freeze → seal Mon 04:00, C4 GO 05:00, hand Mon 07:00. Public G1d-first timing 1 timeout@50 / 69 slow T4 is inside the V9 margin (≤ 1 / ≤ 70) by one; S3's P50 parity must repeat the measurement. S2-pre (F4 + CN-4) = second fallback, seal Mon 10:00, hand 12:00. B22 rehearsal GO (58.6 min total swap), VK DONE.
- Disk 132.96 GiB free (floors 80 / 95 for build-export-load). Code head `13ce5523` / merge `00a02950` (2144 tests pass, Ruff PASS).

**Standing rules that matter most in the last 28 hours:** §L learn-first before anything new; §R step 5 **no turn may end on "waiting"** (if blocked, do the next unblocked item and write the blocker); no idle account; two-key checker before any use; §P budget; Docker test 1/day (Monday's = final image only); **deadline: portal closes Mon 16/11 23:59 VN, final tar to the user by Mon 21:00, user uploads before 23:00.** Messages to the user: Vietnamese, ≤ 8 lines, prefix `[V27]`.

---

## R. Resume (every start, every restart, after every autocompact)
1. Save this file verbatim as `research/lifemate/codex-v27-single.md`. Write the first line of `outputs/handoff/v22/V27-NOW.md`: time + "v27 single session active; replaces v26 A/B/C/D".
2. Read only: this file → `V27-NOW.md` → [v27.6] §R0 (new session only) → §S below (first start only) → the old NOW files `A-NOW.md`, `B-NOW.md`, `C-NOW.md`, `D-NOW.md` (first start only; they are frozen at Sun ~11:52) → every claim with status `running` in `outputs/handoff/kaggle-claims.json` (sessions `V26A`, `V26B`, `V26D`, `V27`) → bottom of `PUBLIC.md`.
3. Continue with the first item of §3 whose DONE file `outputs/handoff/v22/v27-<item>.done` is missing **and** do every time-due item of §4 whose time has passed.
4. **One schedule in this chat:** every 15 min "read outputs/handoff/v22/V27-NOW.md and research/lifemate/codex-v27-single.md §R, then continue". Re-create it if it is missing (it can be lost after an autocompact). No other schedule. [v27.6] In a new chat, take over (re-enable) the paused heartbeat or create one; never leave two active (§R0 step 2).
5. **No waiting turns.** A turn may end only after you started or advanced something. If an item is blocked, do the next unblocked item in the same turn and write the blocker in `V27-NOW.md`. "Waiting / no action" is not a valid heartbeat result while any account is idle or any calendar line is open.
6. **Questions to the user:** ask once (≤ 3 lines, with your recommended option) and keep doing everything the question does not block. A pause the user gives stays in force until the user lifts it; quote exactly what it blocks and since when in `V27-NOW.md`.
7. **Heartbeat check:** time first on every `V27-NOW.md` update. If the previous time is > 30 min old, write `heartbeat_gap` with both times, re-create the schedule, tell the user in one line.
8. **Idle accounts:** every turn list accounts with 0 running sessions in `V27-NOW.md` and give each one a job from §3 (2 sessions per account allowed; check remaining weekly quota before every launch; never start a job that cannot finish inside it; no quota reset before the deadline).
9. **Claims:** new jobs use session `V27`. Adopt the running `V26A`/`V26B`/`V26D` claims: never cancel or restart them; collect them when they end and close them through `scripts/kaggle_claims.py` (if the helper insists on the original session name, use that name for that claim only).

---

## L. Learn first, then do (user rule, Sun 15/11 12:40)

Before doing anything **new** (a technique, a training change, a controller rule, a new script, a Docker step you have not done before, or a fix for an error), first learn how it is done, from every useful source, then do it. Practical form for the last 35 hours:

1. **Our own record first (≤ 5 min):** `RESULTS.jsonl`, `PUBLIC.md`, `outputs/handoff/v22/*` receipts, the v20–v26 prompts and plans in `research/lifemate/`. Has it been tried? What was measured? Never repeat a closed experiment (closed list in §1).
2. **Official documentation (≤ 10 min):** the tool's own docs (Kaggle API/CLI, Docker/buildx, transformers/peft/vLLM, the organisers' kit README and validator), release notes, known issues. For an error: read the full log, then the docs or the issue tracker for that exact message, **before** any retry. Never retry the same failing approach more than once without a written diagnosis.
3. **Papers / primary sources (only for a modelling choice, ≤ 20 min):** at least 2 primary sources (the paper, the official code or model card), including counter-evidence; note the exact number you rely on and whether it transfers to us (Vietnamese ASR noise, 4B Qwen3, T4 training, 30 s/sample). Do not redo literature already summarised in `research/lifemate/kiem-chung-huong-rl-v25.md`, `huong-all-in-v26.md`, `codex-v20.10-full.md` (research section).
4. **Small experiment before the full run:** CPU smoke / unit test / one-shard or A152 pilot, with a written gate, before spending GPU hours or a public slot.
5. Write one line per item in `research/lifemate/v27-LEARN.md`: what, sources (links/paths), what you concluded, the gate you set. Then do it.

Routine operations already proven in this repo (launch/collect with the existing helpers, counters, validator, A152, public shards, seal) need only step 1. The time boxes above are maxima: learning must never make a calendar line in §4 slip.

---

## S. Audit: where the four lanes stopped (state read on the Mac at Sun 12:35 VN; newest lane file 11:52)

**Scores.** BEST public **55.62 = CN-4** = F4-final c6188 α1 + W-PL all5036 e4 + `recover_empty_search` only, cap 3, controller `453ae9f1` (file `outputs/public/v26d-f4-public-recovery-03-public.jsonl`, sha256 `d21f75e0…`). Before: F4-final 54.46, F5-final 54.26, F4syn 53.99. **G1 must reach ≥ 56.12 (= 55.62 + 0.5) to ship.** **[v27.1] Public-score submissions are unlimited from Sun 15:53** (user): no slot rationing, no CN-5/T2-n slots; every file that passes the delivery gates and the checker goes to the user at once (§3 V3/V8). Docker: **1 solution submission per day, unchanged**. The user uploaded S1 (md5 `d9be8e28…`), result 15:20 VN **"Test failed. Invalid Docker image. /code/predict.sh not found in the image (current CMD: ['bash', '/code/predict.sh'])"** → see §K. **[v27.2] A failed test does not count (user 15:57): Sunday's test is still open and goes to S1b today; Monday's single test is for the final image.**

**Former A (G1).** DONE A0, A1, A2 (C leak GO for all 6 arms' data). 6 pilots PASS (A152 with `date_table` on, parent F4+date 86.95 / F5+date 88.78): G1a 89.75, G1b 88.95, G1c 88.52, **G1d 90.13** (F5 init), G1e 87.53, G1f 86.22; empty-then-ask 0 in all. G1a mid checkpoint c1440 collected (C GO 11:52); G1a mid-A152 CPU-sealed, **not launched**. Running training (end, VN): G1a acc3 18:55, G1b acc7 19:01, G1c acc9 19:13, G1d acc8 19:10, G1e acc1 19:28, G1f acc10 19:48. Running first-checkpoint public files (360 sources, flags recovery+date cap3): G1a acc2 13:49, G1b acc5 13:50, G1c acc11 14:01, G1d acc12 14:05, G1e acc15 14:05, G1f acc21 14:08; G1a mid public acc21 15:02. A3/A4/A5 open; no G1 public score yet.

**Former D (controller).** DONE D0–D3. Flags coded (`recover_empty_search`, `date_table`, `untranslated_fallback`), C rule GO on `453ae9f1`; token-recovery variant `33feae61` (C GO). Measured: A152 F4 off 88.19; recovery cap3 88.43 (+0.24) → CN-4; **all-flags cap1 87.19 (−1.00) NO-GO** and slow 63; **recovery+date 87.19 (−1.00) NO-GO for F4** (date_table hurts the untrained F4; G1 is trained with it); token-recovery A152 PASS; F5 recovery cap3 public NO-GO (1 timeout@50, slow 50); F5 cap1 A152 89.69 (+0.48 vs F5 off 89.22) PASS + C GO. Running public: F4 recovery+date (G1 reference) acc17 ~13:22; F5 recovery cap1 acc6 ~13:58; F4 token-recovery acc4 ~14:12. Token-recovery cap1 2-h public is CPU-sealed, conditional, not launched. D4 open (CN-5 due 15:00, refinement 14:30), D5 open. `controller_freeze` = early measurement contract only; **code not frozen**, `default_config` null. CN-4 traces: 34 samples with recovery, 43 recovery reads, 26 non-empty, 29 schema rejects.

**Former B (Docker).** B11/B12 DONE: S1 (F5-c1646 + W-PL, 52.35 stack) sealed, C GO 07:36, handed 07:40 (`outputs/release/v24-solution1-c21-013/`, md5 `d9be8e28…`). **[v27.1] S1 is INVALID for the portal** (layout bug, §K); its tar stays on disk untouched but is no longer a fallback; **[v27.2] S1b replaces it.** B22 weights-swap rehearsal: fresh download 24 min (10:27→10:51), build 29 min (→10:56), **export FAILED 11:01** at the 95 GiB free-disk check (94.0); partial `outputs/release/v26-s2-pre/rehearsal/b22-s1-to-f4/b22-rehearsal-NOT-FOR-SUBMISSION.tar.gz.partial` (15.8 GB) left on disk, not recorded in `B-NOW.md`. B20/B21/B23 not started (wait for freeze). acc1 returned to A; acc18/acc20 were loaned to A until 20:00, acc19 B's.

**Former C (checks).** DONE C0 (`scripts/v26_counters.py`), C1 (G1 leak GO). Recent verdicts: G1-reference A152 NO-GO (exact −1.0035, not rounded), G1a mid checkpoint binding GO, F5 cap1 A152 GO, mid-A152 operations GO. Open: C2 (freeze review 21:30), C3 (counters for every new public file; 27 files measured), C4 (S2-pre Mon 07:00, final image Mon 20:45).

**Idle at 11:52 (0 sessions):** acc14 (≈ 17.5 h quota), acc16 (≈ 16 h), acc18 (≈ 15.9 h), acc19 (≈ 17.8 h), acc20 (≈ 20 h). Second session free on most running accounts (acc6 ≈ 19 h has only one public running). Free Mac disk 115 GiB at 12:35 (floor 80; Docker build/export needs 95).

**Verify all of this live on your first turn** (Kaggle status of every running claim, quotas, disk). Where live state differs, live state wins; write the difference in `V27-NOW.md`.

---

## K. [v27.1] Docker portal layout: root cause, fix, mandatory pre-upload check (overrides all older Docker recipes)

**Root cause (verified by streaming the S1 tar, Sun 15:50).** Every recipe since v22 ends with `RUN mkdir -p /result && ln -s /opt/lifemate /code` and copies all files into `/opt/lifemate`. In the image layers `/code` is therefore only an **absolute symlink** (`code -> /opt/lifemate`, layer `e1bbaa24…`, 2 entries); no layer contains a regular file `code/predict.sh`. `docker run` resolves the symlink inside the container, so every check we ran (CPU smoke, notebook, C's `/code/predict.sh: true`) passed. The portal inspects the image filesystem **statically** (layers / extracted rootfs, where `/opt/lifemate` resolves against the grader's host, not the image) and found nothing. The config itself was read correctly (it quoted our CMD), so archive format, platform and CMD are fine. **Lesson (add to `v27-LEARN.md`): a `docker run` test never proves the static layout; only a layer-level check does.**

**Fix (all new images: B22 rehearsal, S2-pre, final, any S1 rebuild).** Files live in a **real directory `/code`**; no symlink at or under `/code`. Keep the pip layer exactly as before so its build cache is reused:
```
ARG RUNTIME_IMAGE
FROM --platform=linux/amd64 ${RUNTIME_IMAGE}
ENV ... (unchanged)
WORKDIR /opt/lifemate
COPY runtime-requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r runtime-requirements.txt
WORKDIR /code
COPY package/ package/
COPY ["config/controller.json", "config/controller.json"]
COPY ["Dockerfile", "Dockerfile"]
COPY release.json ./
COPY predict.sh start_jupyter.sh predict_notebook.ipynb README.md ./
COPY training_code/ training_code/
COPY qualification/ qualification/
RUN mkdir -p /result && chmod 755 /code/predict.sh /code/start_jupyter.sh
EXPOSE 9777
ENTRYPOINT []
CMD ["bash", "/code/predict.sh"]
```
(Drop the `config/controller.json` line only for a recipe that has no config file; keep the self-`COPY Dockerfile`, which S1 once missed.)
- Change **every generator**, not just one copy: `grep -rn "ln -s /opt/lifemate /code" scripts work .worktrees/ship/scripts .worktrees/ship/work --include=*.py` (known: `.worktrees/ship/scripts/v22_release_prepare.py` template ≈ line 58–73, `.worktrees/ship/work/v26b/run-b22-rehearsal.py` ≈ line 162–167, `.worktrees/ship/work/v26b/prepare-controller-rehearsal.py` ≈ line 71–74). Generated `Dockerfile`s under `work/v26b/*/source/` must be regenerated, not hand-patched. Commit the change on the Docker worktree branch with a clear message; record the new source commit in `STATE.md`.
- Runtime code must not depend on `/opt/lifemate`: `grep -rn "/opt/lifemate"` over the image source (`package/`, `predict.sh`, `start_jupyter.sh`, notebook, `config/`) must return nothing (build-only scripts under `package/scripts/prepare_*` that are not imported at run time are fine; write the list in `STATE.md`).
- **Never build `FROM` an older `lifemate:*` image** (S1, payloadfix, B22 rehearsal of the old layout): it would inherit the symlink layer. Build from the CUDA runtime image as above.
- Changing the Dockerfile changes `release.json` (`source_sha256` pins the Dockerfile) → re-seal; weights and inference code are byte-identical, so parity evidence carries over **only if** the checker confirms every non-Dockerfile file hash is unchanged.

**Mandatory checks for every image that may reach the user (K1–K4, all PASS, each result in the release folder; no PASS → do not hand over):**
- **K1 (after build, seconds):** `docker image inspect` → `Os/Architecture = linux/amd64`, `Entrypoint` empty, `Cmd = ["bash","/code/predict.sh"]`; and `docker run --rm --network none --entrypoint sh IMG -c 'test -d /code && test ! -L /code && test -f /code/predict.sh && test ! -L /code/predict.sh && test -f /code/predict_notebook.ipynb && test -f /code/start_jupyter.sh && test -f /code/training_code/README.md'`.
- **K2 (before export, no extra disk):** `docker save IMG | python3 -I research/lifemate/tools/check_portal_tar.py - --json <release>/portal-static-precheck.json` → `"verdict": "PASS"`. The script streams the archive, rebuilds the final filesystem from the layers in manifest order (whiteouts applied) and fails on: `/code` not a real directory, any symlink on the path to the CMD script or required files, any absolute symlink under `/code`, a `/code/...` path named in `predict.sh`/`start_jupyter.sh` missing from the layers, wrong platform/CMD/ENTRYPOINT. Self-tested on synthetic archives (symlink → FAIL, real dir → PASS, whiteout → FAIL, missing referenced script → FAIL); on the S1 tar it reports FAIL with `/code is a symlink -> /opt/lifemate`.
- **K3 (on the exact `.tar.gz` that will be handed over, after MD5):** `python3 -I research/lifemate/tools/check_portal_tar.py <tar.gz> --json <release>/portal-static-check.json` → PASS; record its time and the archive MD5 in `SUBMIT.md`. The checker step (two-key) re-runs K3 itself and adds it to the C4 checklist; C4 GO requires both K3 runs PASS on the same MD5.
- **K4 (portal-like run):** CPU smoke through the image's own path `bash /code/predict.sh` (no `--entrypoint`, no other script), only the spec mounts (`-v <root>:/data:ro -v <out>:/result`, `--network none`, `--platform linux/amd64`); the smoke may append predict.sh's documented smoke arguments (`--split public_test --limit 3 --cpu-smoke --cpu-watchdog …`, as in `outputs/release/v24-solution1-c21-013/cpu3-receipt.json`; ≈ 30 min under emulation); output passes the kit validator.
- **[v27.2] S1b's portal test today is the real proof of the fix** before Monday's final. The B22 rehearsal (V4) is also built with the fixed recipe (K1–K3 on its tar), after S1b. **[v27.8] Confirmed: the portal accepted S1b's layout; see §K2 for the next failure.**

---

## K2. [v27.8] Runtime output contract: S1b "no /result/submission.jsonl" (overrides older entrypoint/predict.sh text)

**What we know.** The portal ran S1b with the guide's command (`docker run --gpus '"device=0"' -v <data>:/data:ro -v <result>:/result IMAGE /bin/bash /code/predict.sh`, no arguments, `/data/private_test/…` layout per `work/v22b/official-guideline/docker-guide.txt` §5/§10.1) and found no regular `/result/submission.jsonl` after exit. `ReleaseStore.__enter__` writes `submission.jsonl` atomically (regular file) as soon as `ReleaseSession.predict()` enters the store, before the model loads. So the process died **before the store**, inside `prepare_session()` / `read_samples()`. **Every local run we ever did passed `--split public_test --limit 3 --cpu-smoke` (K4, CPU3, notebook) on our own public folder; the organisers' no-argument production path on their `/data` was never run.** Before the first output line the entrypoint has fail-closed checks that abort the whole run and leave nothing: `input_layout` (exactly one split candidate, else "ambiguous"), `visible_rows(release_input=True)` (any top-level field other than `id/context/history/audio` → "unknown fields"; ids must match `[A-Za-z0-9_-]+`; user history turns with `text`/`audio_text` → error), `audio_path` reference checks, package pin checks, `verify_release`, `load_runtime`, and "Orphan release output lacks provenance" when `/result` already holds a `submission.jsonl` without our `.run.json`. The exact line is unknown without the portal's log (the user is asked once whether the portal shows stdout). **Learn first (≤ 20 min, before coding):** run K5 (below) on the **S1b image as it is** with a private-test-shaped root; the guards run before model load, so the Mac shows the exception within minutes; record it in `v27-LEARN.md` and `B2A.json → s1b_portal_test.root_cause`. Whatever it shows, F1–F3 are required: one unexpected field on private data must not cost every sample.

**Fix (source change on the Docker worktree after the 21:00 freeze; it is packaging robustness, not a controller change; re-seal; for valid public input the output stays byte-identical, prove it with the S3 P50 parity):**
- **F1 fail-open input in production** (no `--qualification-only`, no tests): ignore unknown top-level fields (pass only `id/context/history/audio` on), drop `text`/`audio_text` from history turns instead of raising, accept any non-empty id without `/`, `\\` or `..`; with several splits and no `--split`, choose `private_test` > `public_test` > `train` instead of raising; a pre-existing `/result/submission.jsonl` without provenance is renamed `submission.jsonl.preexisting-<time>` and the run starts fresh. Strict checks stay for `--qualification-only` and the test suite. Same for the notebook path (`/result/jupyter_submission.jsonl`).
- **F2 per-sample isolation:** an exception inside one sample (ToolEnv RPC, worker crash, decode error) writes that sample's line from its own env (calls executed so far + its state hash, or a fallback line) and the run continues; a dead model worker is restarted (≤ 3 restarts, each logged).
- **F3 safety net + log:** `predict.sh` becomes (bash; the CMD already runs bash):
```
#!/bin/bash
set -u
mkdir -p /result
python /code/package/scripts/v22_release_entrypoint.py "$@" 2>&1 | tee -a /result/predict.log
status=${PIPESTATUS[0]}
echo "{\"entrypoint_exit\": $status}" | tee -a /result/predict.log
if [ "$#" -eq 0 ]; then
  python /code/package/scripts/ensure_submission.py --data "${LIFEMATE_DATA_ROOT:-/data}" --output /result/submission.jsonl 2>&1 | tee -a /result/predict.log
  exit ${PIPESTATUS[0]}
fi
exit $status
```
  `ensure_submission.py` = the reviewer's tested file `research/lifemate/tools/ensure_submission.py` (stdlib + the split's own `zaic_tools`), copied to `package/scripts/` and pinned in `release.json`: a complete valid output is left **byte-identical**; otherwise valid lines are kept and every missing sample gets a fresh-ToolEnv fallback line (`tool_calls []`, untouched state hash, `time 0`); a symlink or non-file is replaced; atomic regular file, mode 644; never raises. Model-load and predict times still reach stdout through `tee`. Add unit tests for F1/F2/F3 (unknown field, odd id, two splits, pre-existing output, worker death, torn last line, symlinked output).

**K5 (mandatory for S3, S2-pre and the final, added to C4; the checker re-runs it):** `python3 -I research/lifemate/tools/check_portal_run.py IMAGE <mini_root> <release>/k5-result-<n> --json <release>/K5-<n>.json` → `"verdict": "PASS"`. It runs exactly the portal command (no arguments, no `--entrypoint`, no env overrides, new empty `/result`, `--network none --platform linux/amd64`) and requires a regular non-symlink `submission.jsonl` with one line per input id in order, keys `id/tool_calls/state_hash/time`, non-empty `state_hash`. `<mini_root>` contains **only** `private_test/` (jsonl, tools catalog, `private_test_environment/`, `audio/`, `zaic_tools/`) built from 3–5 **train** samples renamed to the private split (never public or private data), with one row carrying an extra unknown top-level field. On the Mac there is no GPU, so the worker stops at "Expose exactly one CUDA GPU" and the safety net must still deliver every line: that is the property under test. **K5b:** the same root plus a `public_test/` folder → output ids must be the private ones. Write K5/K5b with the image ID and MD5 in `SUBMIT.md`.

---

## P. [v27.4] Public submission budget: 30 from Sun 18:06 to the deadline (user rule)

Keep `outputs/handoff/v22/PUBLIC-BUDGET.md`: first line `remaining N / 30`, then one row per file handed (time, file, sha256, why, score when reported). A file counts when the user reports a score (or says it was submitted). Never hand a file that would make `remaining` negative.

**Only hand a file whose score can change a decision.** A file qualifies only if all hold: (1) score gates of §1 pass; (2) it is a **ship candidate** (its exact stack can still be built into the final image by Mon 20:30) or it **decides a pending choice** (controller freeze, G1 line vs F4 line, which soup); (3) label-free counters (empty-then-ask, read-only stops) are no worse than the best already-scored file of the same line, and A152 ≥ its parent; (4) it is **< 85 % identical** (same final state per sample) to every file already scored; a near-copy gives no information. Rank qualifying files by A152 delta, then empty-then-ask; hand at most **3 per `[V27]` message**, best first, at most one message per hour, each line with the reason.

**Planned use (target, not a quota to fill):**
| When | Files | Count |
|---|---|---:|
| Sun 18:10 (reviewer) | G1a-mid 56.00, G1d-first **57.65**, F4 token-recovery 55.60 (`outputs/public/v27.3-nop-ngay/`) | 3 (done) |
| [v27.5] Sun 21:00 → Mon 03:00, F5-init first | G1d final, soup(G1d-first, G1d-final), one G1d middle checkpoint if it exists; F4-init arms: G1a final and the best of soup(G1a,G1b)/G1b/G1c by A152 only | ≤ 6 of the 12 below |
| Sun 21:00 → Mon 09:00 | G1 finals + soups that qualify: at most 3 per init line (F4 init: G1a/b/c/e/f and their soups; F5 init: G1d, G1g, soup(G1d,G1g)) in the first round; more files of a line only if one beat 55.62 | ≤ 12 |
| Mon 09:00 → 12:30 | confirmation: a second file of the leading line (≥ 2 files above the bar is the V3 preference), or a late soup/checkpoint | ≤ 5 |
| Mon 15:00 → 20:00 | final image's own parity output (scores the exact Docker), S2-pre output only if it differs from CN-4 on > 3 samples | ≤ 2 |
| reserve | user's choice or an unexpected result | 8 |

Not submitted: first checkpoints of G1a/b/c/e/f and F5 cap1 (their finals carry more information; kept in `outputs/public/v27.3-nop-ngay/_giu-lai-khong-nop/`), any F5 file (F5 line cannot ship: 1 timeout and 54.26 < F4), any file that fails (3) or (4). If `remaining` ≤ 4 before Mon 12:00, keep the last 4 for the final image parity and the user's choice.

---

## 1. Rules (merged; all still in force)
- **No public/private test data in any training input** (no public audio, transcripts, environment strings, nothing derived from reading public traces). Training rows with tool results are executed in a real `ToolEnv`; drop rows whose final state ≠ gold.
- α1 only. A model ships only with a public score of its **exact** stack (weights + ASR + controller commit + flags). Never ship unscored.
- Controller rules are generic per tool type, contain no string from public data, never emit a write call, default off; all-off output is byte-identical to the F4-final contract. Never read `*_environment/` files.
- `date_table` only for models trained with it (G1). F4/F5 without G1 use recovery only.
- **No idle account** until Mon 14:00 (then only Docker parity jobs). acc13 is excluded by the user. 2 GPU sessions per account.
- Disk: keep ≥ 80 GiB free; ≥ 95 GiB before any Docker build/export. Never delete sealed archives, DONE files, collected outputs of scored files, or S1.
- Closed for good (do not reopen): KB, R (self-training), tool cards, W2a/W2b, ASR experiments (`asr_ship` = W-PL all5036 e4 frozen), TTS, GRPO, the friend's SFT branch, all-flags cap1 for F4, recovery+date for F4/F5 without G1, **[v27.3] any new synthetic-data generation or new training arm** (evidence: F4syn −0.47 vs F4 on public; G1f, the arm with new-app synth, has the lowest first-checkpoint A152 −0.73 and the most timeouts; the 11 unseen apps' tools cannot be modelled without public data; a new arm cannot be generated, trained, scored and swapped into Docker before Mon 14:00 with margin). Spend free GPU on G1 finals, soups and their A152 instead.
- **Two-key rule (replaces lane C).** Every result is produced in one step and checked in a **separate checker step** before it is used (handed to the user, written to `final_llm`, sealed, or used as a gate). The checker re-derives from the raw collected files only, with C's tools: hashes/bindings (job → file → sha256 → source commit → flags), official kit validator 634/634, `scripts/v26_counters.py` vs the right reference, timeouts@50, T4 > 27.5 s, A152 delta unrounded; for training data the C1 leak checklist (`codex-v26-C.md` §2 C1); for controller diffs the C2 checklist; for Docker the C4 checklist. Write the verdict to `outputs/handoff/v22/C/v27C-<item>.json` (GO / NO-GO + reasons). **No GO, no use.** Do not reuse the producer's numbers in the checker; recompute them. Keep writing the counters row to `outputs/handoff/v22/C/v26-counters.md`.
- **[v27.3] Score gates for handing a public file to the user** (public scoring only gives information; [v27.4] it is budgeted, §P): validator 634/634; checker GO on the binding (job → file → sha256 → commit → flags); matched A152 delta ≥ −1.0 (unrounded) vs its own parent with the same flags policy (if the file's own A152 is still pending, hand it anyway when the same arm's earlier checkpoint passed, and say so). **T4 > 27.5 s count and timeouts@50 are recorded in `PUBLIC.md`, never a reason to hold a file.** They are **ship** gates only (V9/V10).
- **[v27.3] No inline nested Python** (`python -c` / heredoc with escaped newlines inside another command). Write the operation to a file under `work/v27/`, run `py_compile`, then run it.
- Keep writing the files later steps and scripts read: `PUBLIC.md` (one row per public file, tag `[V27]`), `A2B.json → final_llm`, `final_flags`, `D2B.json → controller_freeze`, `B2A.json → s1_portal_test`, `kaggle-claims.json`. Old bus traffic between lanes is no longer needed.

---

## 2. Accounts
This session owns **acc1–acc12 and acc14–acc21**. Running jobs keep their accounts until they end. Then any account may take any job. Plan GPU hours per account (weekly quota) before launching; prefer accounts with the most quota for long jobs.

---

## 3. Work items (in order; DONE file `outputs/handoff/v22/v27-<item>.done`)

### VK. [v27.1] Docker layout fix (start the moment you read v27.1; done file `v27-VK.done`)
Do it in parallel with time-due GPU work (launches and collections keep priority over everything except this; no idle account). Steps: (1) write the S1 failure into `B2A.json` as in V0; (2) patch every generator to the §K recipe, grep shows zero `ln -s /opt/lifemate /code` in recipe code, commit; **(2b) [v27.2] S1b, hand to the user by Sun 20:00 (latest 21:00):** new folder `outputs/release/v27-s1b/`; copy S1's `context/` (do not touch the S1 folder), replace only its `Dockerfile` with the §K recipe (S1 has no `config/controller.json`: drop that line), update the Dockerfile entry in `release.json` and re-seal; build from the same CUDA runtime image (pip layer should hit cache); checker confirms every file hash except `Dockerfile`/`release.json` equals S1's, so S1's P50/P30/notebook parity carries over (no new parity jobs); K1, K2, export + gzip + MD5/SHA256, K3 by you and by the checker, K4 (3 samples); `SUBMIT.md` (same stack as S1: F5-c1646 + W-PL all5036 e4, public 52.35; layout fix only). Disk: confirm ≥ 95 GiB before build and before export (Mac had 144 GiB at 16:00); delete the B22 rehearsal partial first if needed, never S1. Then one `[V27]` message: path, size, MD5, K3 PASS, "upload to Drive (Anyone with the link) and submit link + MD5 before 23:59 Sun; a 15 GB upload takes time, start at once". Record the portal result in `B2A.json → s1b_portal_test`; if it fails, its message is the top priority and the fix goes into S2-pre/final before Mon 06:00. (3) run `research/lifemate/tools/check_portal_tar.py` on the S1 tar once and keep the FAIL report as `outputs/release/v24-solution1-c21-013/portal-static-check-FAIL.json` (proof the tool catches this bug on the real archive; the reviewer's sandbox could not finish the 15.7 GB stream, so this run is yours; write its wall time in `STATE.md` so K3 can be scheduled); (4) V4 rehearsal with the fixed recipe + K1–K3 (after S1b). DONE when S1b is handed and (4) passes.

### VK2. [v27.8] Output-path fix (start the moment you read v27.8; done file `v27-VK2.done`)
Top Docker priority, in parallel with time-due GPU work (no idle account). Steps: (1) record the S1b FAIL in `B2A.json` (header [v27.8]); (2) ask the user once, one line: does the portal show the container's stdout/log for the 20:55 test? (do not wait); (3) learn-first K5 on the S1b image as it is → record the exception; (4) implement F1–F3 + tests on the Docker worktree, commit; (5) S3 is built only from that commit; K5 + K5b PASS on S3 before its seal (Mon 04:00), checker re-runs both. DONE when (5) passes. If S3 is already building from an older commit, stop that build (it cannot ship) and rebuild; the swap build takes ≈ 59 min.

### V0. Take over (first turn, ≤ 30 min)
Live Kaggle status of all running claims; quotas of all 20 accounts; disk. Write the account table (running, quota, next job) to `V27-NOW.md`. **[v27.1] S1 portal test: DONE, FAILED** (Sun 15:20 VN, "Invalid Docker image. /code/predict.sh not found in the image"). Write `B2A.json → s1_portal_test = {"uploaded": "Sun 15/11", "md5": "d9be8e28d740fe2d6fcf4d453f9353b1", "result": "FAIL invalid image: /code/predict.sh not found", "root_cause": "/code is an absolute symlink to /opt/lifemate in the layers; portal checks statically", "fix": "§K"}`. Do **not** remind the user to upload S1. The §K fix is now the top Docker priority: patch all generators, then S1b for today's portal test (VK step 2b), then the fixed-layout B22 rehearsal (V4).

### V1. Fill idle accounts now (by 13:30)
- **acc14:** launch the already CPU-sealed G1a mid-A152 (`v26a-g1a-mid-a152-01`, date_table on, recovery off as sealed) under a live claim.
- **acc16:** F5-final c4554 + recovery + date_table cap3 **public** file (2 shards) = the matched reference for G1d (its parent with the same flags), plus its A152 on the second session. Reference only, not a delivery candidate.
- **acc20 (or the free account with the most quota): new arm G1g** = G1d's exact recipe (F5-final init, 30 % G1 share, T1+T2+T3+T4) with **seed 2**, so that G1d and G1g can be souped (same init). Same data (leak GO stands; record the data sha256). One pass, checkpoint every ≈ 1.5 h, must end by **Mon 02:00**; pilot gate at the first checkpoint as in `codex-v26-A.md` A3. Its public file must be collected by Mon 06:30.
- **acc19:** Proof-1-pre for Docker: all flags off with S1 weights on controller `453ae9f1`, one full parity shard vs S1 (byte-identical expected). Re-run only if the frozen commit at 21:00 differs.
- **acc18, acc6's second session and other free second sessions:** keep for the 19:00 G1-final wave (V5). Until then, if a job ≤ 5 h with a clear use exists (e.g. A152 of a G1 public file's model with recovery off for diagnosis), run it; otherwise write why the account is held.
- Pre-stage on the Mac now (CPU only): public + A152 plans for all 6 G1 finals and G1g, so each launches within 15 min of its training job ending.

### V2. Collect the 13:20–15:05 wave
Collect as they end: F4 recovery+date reference (acc17 ~13:22), the 6 G1 first-checkpoint public files (~13:49–14:08), F5 recovery cap1 public (~13:58), F4 token-recovery public (~14:12), G1a mid public (~15:02), G1a mid-A152. For each: `PUBLIC.md` row, counters vs the right reference (G1 files vs F4 recovery+date = same flags; D files vs CN-4), checker verdict. Free accounts go to the next job at once.

### V3. [v27.1→v27.4] Public files: budget of 30 from Sun 18:06 (§P), hand only files with decision value
[v27.4] Superseded: the user capped public submissions at 30 from Sun 18:06 (§P). Original text, kept for the order of interest only: public-score submissions are unlimited (user, Sun 15:53). There are no CN-5/T2 slots any more: **every file that passes the delivery gates and the checker is handed to the user**, grouped in one `[V27]` message per 30 min (path, sha256, counters vs CN-4, one line each, best first), so the user can upload them all. Record each reported score in `PUBLIC.md` and `outputs/public/<job>.score.json`. Unlimited submissions do not change the selection rule in V9: a single public score has ≈ 2 points noise, so many submissions raise the chance that the top one is lucky; keep the +0.5 margin and prefer a line with ≥ 2 files above the bar. Spend the freed GPU on more candidates (G1 checkpoints, soups, flag variants that passed A152), never on unscored ships. Former CN-5 order of interest (kept as the order to hand files when several are ready):
- (a) the best **G1 first-checkpoint** file: rank by empty-then-ask + read-only stops (lower is better) vs the F4 recovery+date reference, then pilot A152;
- (b) F4 token-recovery (controller `33feae61`) if its counters beat CN-4;
- (c) F5 recovery cap1.
(a) first because it is the earliest reading of whether G1 works on public; hand (b) and (c) too if they pass the gates.
- **[v27.4] Already handed by the reviewer at ~18:15** (do not hand again; record the scores in `PUBLIC.md`, `.score.json` and `PUBLIC-BUDGET.md`): `outputs/public/v27.3-nop-ngay/` = `01-g1a-mid`, `02-g1d-first`, `03-f4-token-recovery` (sha256 in its `README.md`, identical to the `PUBLIC.md` rows of 14:23). The other 6 files are not to be submitted (§P).
- **[v27.4] V3/V8 "hand every gated file" is replaced by §P** (budget 30, decision value only, ≤ 3 per message). When the first G1 scores arrive, write one `[V27]` line: best G1 score vs 55.62, and whether the G1 line is ahead.

### V4. B22 rehearsal (finish by 18:00, Mac only, no GPU)
Learn first (§L step 1–2: why the 95 GiB check fired at load/export, how the export pipeline uses disk). Record the failure in `outputs/release/v26-s2-pre/STATE.md`; delete only the rehearsal partial (`…NOT-FOR-SUBMISSION.tar.gz.partial`) and the rehearsal image if needed; confirm ≥ 95 GiB; redo export + gzip test from the already built rehearsal image. Write total swap time (download 24 min + build 29 min + export + test) in `STATE.md`. If > 3 h, a G1 model cannot ship unless `final_llm` is decided earlier: say so in `V27-NOW.md`.

### V5. G1 finals (Sun 18:55 → Mon 06:30)
As each arm ends (G1a 18:55, G1d 19:10, G1b 19:01, G1c 19:13, G1e 19:28, G1f 19:48, G1g ≤ Mon 02:00): collect, checker on the checkpoint binding (NaN/inf, skips, sources seen), launch its public file (recovery + date_table cap3, controller as frozen at 21:00 — if the freeze is still `453ae9f1` this is the same) and its A152 within 15 min on free accounts (acc18, acc14, acc16, acc6, acc19, every account whose training just ended if its quota allows, second sessions). Also build uniform soups for same-init pairs when both arms pass: soup(G1a, G1c) and soup(G1d, G1g) — public + A152 each. **[v27.3] "Pass" = checkpoint-binding checker GO (do not wait for A152 or public). Start soup(G1a, G1b) now** (both finals collected, same F4 init) on idle accounts (acc3/acc7 were held for soups), then soup(G1a, G1c) the moment G1c is collected. If the proven public helper already supports more shards, run each remaining G1 public on two accounts (4 sessions) so it ends ≤ 2 h; do not write new sharding code for this. Every file: `PUBLIC.md` row + counters + checker verdict.

### V6. Controller freeze (prep 20:30, freeze **Sun 21:00**, checker by 21:30)
Write `D2B.json → controller_freeze`: the commit (keep `453ae9f1` unless token-recovery `33feae61` has a public score ≥ CN-4 and a checker GO), flag names, and **per-model default configs**: F4-final / F5-final → `{"recover_empty_search": true, "date_table": false, "untranslated_fallback": false, "max_recovery_calls": 3}` (CN-4 stack); G1 → `{"recover_empty_search": true, "date_table": true, "untranslated_fallback": false, "max_recovery_calls": 3}` (the stack G1 files are scored with). All-off parity proof attached. Checker C2 review by 21:30. After 21:00 only config values change.

### V7. Docker S2-pre and proofs (Sun 21:00 → Mon 07:00)
**[v27.5] First build S3 = G1d-first (c360 weights, F5-final init) + G1 config (recovery + date_table, cap3) on the frozen `453ae9f1`, §K recipe, using the B22 weights-swap procedure.** It already has a public score of its exact stack (57.65), so it does not wait for Monday. Start right after the 21:00 freeze; seal by **Mon 04:00**: K1–K4, P50 parity on all 634 vs `work/v27/public/v26a-g1d-first-public-01/public.jsonl` (two sessions per account on idle accounts; ≤ 3 differences explained in `parity.json`), P30 timing, CPU smoke `--network none`, checker C4 GO by **Mon 05:00**. Record timeouts@50 and T4 > 27.5 s of the parity run against the V9 ship gate (the public run had 1 and 69, on the edge). Hand S3 to the user by **Mon 07:00** as the primary fallback (path, size, MD5, parity, K3). Disk: after the B22 checker GO, delete the B22 rehearsal archive (`NOT-FOR-SUBMISSION`), confirm ≥ 95 GiB before build/export; never delete S1b. **Then** S2-pre as below, sealed by Mon 10:00, handed by Mon 12:00 (fallback if S3 fails the timing gate). Monday's final image = S3 unless a file reaches ≥ 58.15; then swap only the weights in S3's recipe (V10).
Per `codex-v26-B.md` B20/B21 (config read from `config/controller.json` in the image, weights path from config): final source on the frozen commit; Proof 1 (all flags off + S1 weights, byte-identical on one full shard; reuse V1 Proof-1-pre if the commit is unchanged); **S2-pre = F4-final + CN-4 config**, Proof 2 = P50 parity on all 634 vs the CN-4 file (634/634 target; ≤ 3 differences only if explained in `parity.json`); P30 timing; CPU smoke `--network none`; seal by **Mon 06:00**; checker C4 GO by 07:00. **[v27.1] Build S2-pre with the §K recipe only; K1–K4 PASS are part of the seal; C4 GO needs both K3 runs PASS.** Hand S2-pre to the user by **Mon 12:00** as the ready fallback (path, size, MD5, parity, K3 report). Do not upload it to the portal: Monday's single Docker submission is for the final image.

### V8. [v27.4] Monday public files (within the §P budget; ranked list by Mon 08:00)
Rank all G1 finals + soups + G1g by: label-free counters first (empty-then-ask, read-only stops, spurious-write proxy), then A152; write the ranked list to `A2U.json`. **Hand every gated file** (per V3, batched per 30 min), best first, all G1 finals and soups by 09:00. Also hand: the Docker S2-pre output whenever it differs from the CN-4 file on > 3 samples, and the final image's own parity output (it scores the exact shipped Docker). Late files up to 12:30 if their stack can still ship. Record every reported score.

### V9. `final_llm` (**Mon 14:00**, latest 14:30)
`A2B.json → final_llm` + `final_flags` = the highest public score among files whose exact stack can ship. A G1 model (or soup) must beat the best F4 stack (55.62 or higher) by **≥ 0.5**; else ship F4-final + CN-4 config (= S2-pre). Checker verifies the binding (file ↔ weights ↔ commit ↔ config) before you write it. One `[V27]` line.
**[v27.3] Ship timing gate** (replaces "timeouts@50 = 0; T4 > 27.5 s ≤ 48" for the choice of `final_llm`): measured on the candidate's own scored public file and again on the final image's P50 parity run: timeouts@50 ≤ 1 and T4 > 27.5 s ≤ 70 (the grader is an RTX 5090, several times faster than a T4; that ratio is not measured, so this is a margin, not a proof). Outside that, write both numbers and the score gap in one `[V27]` line and let the user choose by 14:00; if no answer by 14:30, ship the F4 stack (S2-pre).

### V10. Final image (Mon 14:00 → 21:00)
Same as S2-pre → set config, re-seal. Different weights → swap build (B22 procedure), P50 parity on all 634 against that model's own scored public file (two sessions per account, all free accounts), P30, notebook equality, CPU smoke, seal, `SUBMIT.md` (what was and was not measured; no RTX 5090 timing), checker C4 GO by 20:45. If Docker output differs from the scored file on > 3 samples and the cause is not fixed by 18:00 → ship S2-pre. **20:30: no rebuild after this.** If not sealed + parity + GO by 21:00 → final = **[v27.5] S3 (G1d-first)**, else S2-pre, else S1b. **[v27.1] S1 is not a fallback** (invalid layout). **K1–K4 PASS + checker K3 PASS on the final MD5 are required before hand-off.** **21:00: hand the final tar to the user** (path, size, MD5, parity result, K3 verdict); the user uploads before 23:00; Monday's one Docker submission is this image and there is no second try.

---

## 4. Calendar (VN; every line must be true at its time)
| Time | Must be true |
|---|---|
| Sun 13:30 | V0 done; idle accounts filled (V1); G1g launched |
| Sun 14:15 | 13:20–14:12 wave collected, counters + checker verdicts written |
| Sun 16:30 | [v27.1] S1 failure + root cause in `B2A.json`; §K recipe in every generator, committed |
| from Sun 15:53 | [v27.1] every gated public file handed within 30 min of its checker GO |
| Sun 18:30 | [v27.3] soup(G1a, G1b) public + A152 launched; [v27.4] `PUBLIC-BUDGET.md` created (remaining 27 after the 3 reviewer files); their scores recorded as the user reports them |
| **Sun 20:00** | [v27.2] S1b tar handed to the user (K1–K4 PASS, checker K3 PASS on its MD5); latest 21:00 |
| Sun 21:30 | [v27.8] S1b failure recorded; K5 run on the S1b image as it is, exception recorded (§K2 learn-first) |
| Sun 23:30 | [v27.8] F1–F3 committed with tests; S3 build uses them; K5 + K5b PASS on S3 before seal |
| Sun 21:00 | B22 rehearsal rebuilt with §K recipe, K1–K3 PASS on its tar; swap time in `STATE.md` |
| Sun 19:00–20:15 | each G1 final collected and its public + A152 launched ≤ 15 min after it ends |
| **Sun 21:00** | controller frozen, per-model configs in `D2B.json`; checker by 21:30 |
| Mon 02:00 | G1g finished |
| **Mon 04:00** | [v27.5] S3 (G1d-first) sealed, P50 parity 634 done; checker C4 GO by 05:00; handed by 07:00 |
| **Mon 10:00** | [v27.5] S2-pre sealed, Proof 2 done (was 06:00) |
| Mon 08:00 | ranked list in `A2U.json` |
| **Mon 09:00** | all G1 finals and soups that passed the gates handed for public score |
| Mon 12:00 | S2-pre tar (K1–K4 PASS, C4 GO) handed to the user as fallback |
| **Mon 14:00** | `final_llm` + `final_flags` written (latest 14:30) |
| **Mon 20:30** | no rebuild after this |
| **Mon 20:45** | final image K3 PASS by producer and checker on the same MD5 |
| **Mon 21:00** | final tar handed to the user (upload before 23:00; portal closes 23:59) |

## 5. Final report (Mon 21:00)
Vietnamese, ≤ 8 lines in the message, plus `research/lifemate/v27-final-summary.md`: what ships (stack, public score, Docker MD5), every G1 arm with its public score, every public result, what was learned, what was not measured.
