# LifeMate v24-B: ASR close-out, then Docker packaging (lane B of 4)

> **v25.1 merged (Sat 14/11/2026 21:30 VN, user-approved slot plan + user's answer on the portal).** One Docker test per day: Sunday's test = S1, Monday's single test = the final image; parity slot only if > 3 samples differ (slot T2-5); no slot for ASR files; `final_llm` tie rules changed on A's side. Every change is marked **[v25.1]** below. **S1 does not change in any way.** Plan (Vietnamese): `research/lifemate/ke-hoach-10-luot-nop.md`.
>
> **v25 merged (Sat 14/11/2026 16:00 VN, user request).** Lane D added; two GPU sessions per account once measured; the S2 source carries D's default-off `tool_cards` hook; S2 threshold + 0.5; late-challenger swap S3. Every change is marked **[v25]** below. **S1 does not change in any way.** Reasoning: `research/lifemate/kiem-chung-huong-rl-v25.md`.

Written by the reviewer on **Sat 14/11/2026 13:00 VN**, after a full read-only audit of the three lanes on the Mac and after the user approved the v24 direction (plan: `research/lifemate/ke-hoach-v24.md`). This file **replaces `codex-v23-B.md` and every earlier B prompt**; everything still valid is restated here, so read nothing older. You may be a new Codex session with no history: §0 is your onboarding. The user re-pastes this same file (or "read research/lifemate/codex-v24-B.md and follow it") after every restart; §R tells you where to continue. Every future change is edited into this file.

**Lanes.** A = LLM training, public files, `PUBLIC.md`, the ranked upload list. **B (you) = close the last ASR experiments, then build, verify and hand over the Docker solutions; Mac disk.** C = rehearsal tests on your Docker source, independent check of your tar, the reproduction dossier. **[v25] D = new LLM candidates (`research/lifemate/codex-v25-D.md`); some use one new inference option, `tool_cards` (per-tool documentation merged into tool descriptions: a JSON file + one function; default off = byte-identical prompts to commit `742a8687`).** Nobody touches another lane's files, jobs or accounts.

Work in worktree `~/Documents/ChatGPT/zaic/.worktrees/ship` (branch `codex/lifemate-v22-ship`; symlinks `outputs`, `models`, `.venv` to the main repo). Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[B]`.**

> ## ✅ PACKAGING IS ORDERED (this lifts the v23 "no packaging" box, for lane B only)
> On **Sat 14/11/2026 12:21 VN** the user approved: "đóng Docker từ 18:00". You build **Solution S1 = the exact 52.35 stack** starting **Sat 18:00**, and **S2 = the final stack** on Monday under the conditions in §3 B14. Nothing else is packaged. **You never upload anything** (no Google Drive, no portal): the user uploads. The user's other rule stands: one solution test per day.

## What changed from v23 (read once)

| Change | Why |
|---|---|
| Packaging starts tonight with the current BEST stack | Final rank = private test from Docker. The only sealed package is the old 35.50 stack (C2-c1178 + ASR2). The 52.35 stack uses Whisper instead of Qwen3-ASR and has never been inside Docker; the freeze is Mon 23:59 |
| `asr_ship` moves from Sun 18:00 to **Sun 12:00** | ASR levers are nearly exhausted (augmentation, TTS and all of C's inference fixes are closed); packaging needs the time |
| An ASR public file asks A for a portal slot **only if its empties ≤ 50** (BEST file: 53). **[v25.1]** All ASR experiments are closed (59 and 55 empties): ASR is frozen at W-PL all5036 e4 for every stack and no ASR file gets a slot | 10 portal uploads are left; with the LLM fixed, fewer empties has meant higher public every time |
| New ≤ 1 GPU-h pilot: beam search at decode | The only untried cheap ASR lever |
| Full-634 parity of the Docker source against the scored file | Proves the Docker reproduces the research score before the user spends the single daily test |

Unchanged: no test audio/transcripts in training; pilot before any long run; no idle account; one 15-minute schedule; Kaggle private + group-shared; target 90 stays the user's goal. **[v25] When polish and a chance of a higher score conflict, take the chance; the floors are S1 as the safe package, no test data in the image or in training, and the freeze times.**

---

## R. Resume (every start, every restart, after every autocompact)

1. Save this file verbatim as `research/lifemate/codex-v24-B.md` in the main repo; add one line to `outputs/handoff/v22/B-NOW.md`: "v24-B active, replaces v23-B; packaging ordered by the user 14/11 12:21".
2. Read in this order, nothing else: this file → `outputs/handoff/v22/B-NOW.md` → `B2A.json` → `A2B.json` (`solution1_llm`, `inference_contract`, `best_llm_now`, `final_llm`, `released_to_B`) → `C2B.json` (`docker_findings`, `rehearsal_hook_request`, `tar_verdict`, `dossier`) → **[v25]** `D2B.json` (`tool_cards_hook`) and `outputs/handoff/kaggle-concurrency.json` → your open claims (`session` `V23B`/`V24B`) in `outputs/handoff/kaggle-claims.json` → last 15 lines of `RESULTS.jsonl` → `outputs/release/v24-solution1/STATE.md` if it exists.
3. Check every open claim on Kaggle, collect what finished, then continue with the **first step in §3 whose DONE file is missing** (`outputs/handoff/v22/v24B-<step>.done`). Never redo a step with its DONE file. Do not re-audit old scores.
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/B-NOW.md and research/lifemate/codex-v24-B.md §R, then continue". Pause any other schedule.

---

## 0. Onboarding (facts; do not re-derive)

### 0.1 Competition and the official Docker guide (`work/v22b/official-guideline/docker-guide.txt`; read it fully before B11)
- LifeMate: Vietnamese voice → ASR → LLM tool calls; a sample scores only if the final app state matches. Final ranking = **private test** (20–23/11) run by the organisers from our Docker. **Docker frozen Mon 16/11/2026 23:59 VN.** **[v25.1] The user confirmed on Sat 14/11 21:14: the portal allows one solution (Docker) test per day.** So Sunday's test is S1 and Monday's single test is the final image: there is no trial upload on Monday and no second try. Still assume that the last submitted solution counts until the user says otherwise.
- Grader: **1× RTX 5090 32 GB**, 16-core Xeon, 64 GB RAM, driver 595.58.03, CUDA 13.2.0. Base image CUDA **≤ 13.2**. **No network** at grading. **30 s per sample**, timed from before the audio is read. Limits: LLM < 5B, total < 6B params, context 16,384 tokens, models released before 26/10/2026 with a suitable licence.
- Input mounted read-only at `/data/<split>/`: `<split>.jsonl`, `<split>_tools_catalog.json`, `<split>_environment/<id>/state.json` (**never read directly, only through `zaic_tools`**), `audio/<id>/<id>.wav` (+ `_u1.wav`, `_u2.wav` … history turns), `zaic_tools/` (**import the split's own copy, not one baked into the image**). The split is `private_test` at grading and `public_test` in our checks.
- Output `/result/submission.jsonl`, one line per input line, same order: `{"id", "tool_calls", "state_hash", "time"}` (`time` in ms); create `/result` if missing. `predict.sh` runs everything and prints model-load time and predict time to stdout. Defaults are final: the organisers pass no parameters.
- `predict_notebook.ipynb` (cells: set seed → load models → read test cases one by one → predict) writes `/result/jupyter_submission.jsonl`, which **must equal** `submission.jsonl`. `start_jupyter.sh`: JupyterLab on port 9777, token and password `zac2026`. JupyterLab must be installed in the image.
- `training_code/` with `README.md` (idea of the solution: ASR model, LLM name / params / context length, agent loop, data and synthetic-data generation), all training code, **download URLs** for data and models (must not change after the deadline), fixed seeds. Base models stay **out** of the image; only fine-tuned inference weights go in.
- Hand-in: `docker save … | gzip > zac2026_<Team>.tar.gz`, uploaded by the user to Google Drive (anyone with the link) + MD5 into the portal.

### 0.2 Where things are
| What | Where |
|---|---|
| Bus | `outputs/handoff/v22/`: `B-NOW.md` (yours, ≤ 14 lines, overwrite, write before you act), `B2A.json`, `A2B.json`, `B2C.json`, `C2B.json`, `RESULTS.jsonl` (append, `session:"B"`), `PUBLIC.md` (A's; you append rows only for your own files), `DISK.md` |
| Old package to reuse | `outputs/release/v22-solution1/` (sealed C2-c1178 + ASR2, 13.27 GiB tar, never uploaded as far as the Mac records): `context/` (Dockerfile, `predict.sh`, `predict_notebook.ipynb`, `start_jupyter.sh`, `package/`, `qualification/`, `training_code/`, `release.json`, `runtime-requirements.txt`), `SUBMIT.md`, the `cpu3*` receipts (CPU smoke under emulation needed a long watchdog and a VM memory adjustment), `load-verify.log`. Also `outputs/release/v22-solution2-dry-run/`. **Do not modify or delete these.** |
| New packages | `outputs/release/v24-solution1/`, later `outputs/release/v24-solution2/` |
| Kaggle | `kaggle/accounts.local.json` → `~/.kaggle-accN`; claim lock + `kaggle-claims.json`, new claims `"session": "V24B"`; helpers `scripts/kaggle_claims.py`, `launch_job.py`, `job_status.py`, `kaggle_preflight.py`; ASR code `scripts/v22_asr_*.py`; `scripts/count_model_tensors.py` |
| Data | `~/Downloads/train+public_test` (`LIFEMATE_DATA_ROOT`); ASR manifests `outputs/handoff/v22/asr-data/` (`asr_dev.jsonl` 534 clips, `clips.jsonl` 5,036) |

### 0.3 State at Sat 14/11 12:30 VN
- **BEST public 52.35** = LLM **F5-c1646 α1** (Qwen3-4B-Instruct-2507 + LoRA r64, conservative 4,411,424,256 params) + ASR **W-PL all5036 e4** (PhoWhisper-large, full fine-tune on all 5,036 train clips, 1,543,304,960 params, BSD-3) + memory fix **commit 4166941f**. File `outputs/public/v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl` (sha256 `d0ea8650…cd2cc`): 53 empty, 60 final asks, 0 timeouts@50 s, 0 run errors.
- **Total 5,954,729,216 params: 45 M under the 6B limit.** No second ASR fits beside W-PL.
- T4 latency of that file: p50 / p95 / max 11.46 / 26.90 / 40.68 s; **14 samples > 30 s**, 0 > 50 s. Never measured on an RTX 5090.
- ASR ladder (same LLM C2-c1178): ASR2 35.50, W-PM e4 45.98, W-PM e6 47.06, W-PL e4 47.54, W-PL all 49.06. Held-out dev CER: ASR2 12.9 %, W-PM e6 6.02 %, W-PL e4 5.52 %.
- Running: **B4 public** F5-c1646 + W-PM all e6 on acc20 (ends ≤ 15:25); **W-PL low-LR pilot** (epochs 5–6 at 5e-6) on acc19. acc18 is lent to A until its job ends at 21:37.
- Closed for good: augmentation (B7), TTS vocabulary (B9, licence unclear), every C inference fix (C1–C6), new ASR families.
- Portal: 0 public uploads left today, **10 through 16/11**; A owns the list.
- Mac disk 253 GiB free. **Floor 80 GiB.** acc13 is excluded by the user: never use it.

---

## 1. Rules

- **Autonomy, no stopping.** You decide launches, accounts, retries (≤ 3 diagnosed attempts per job). Ask the user only for: uploads (public file, Drive, portal), money, sharing outside the group, a rule question, a safety block. A message is never the end of a turn. "Waiting" is not a valid state while a §3 step is runnable; if nothing is runnable, sleep ≤ 15 min and re-check. Collect finished jobs within 30 minutes.
- **Write before you act** (`B-NOW.md`). During packaging also keep `outputs/release/v24-solution1/STATE.md`: what is built, what is verified, what is next, exact commands; a restarted session continues from it.
- **ASR adoption:** one public file with the **same LLM as the BEST file**, only the ASR changed. Ask A for a slot (`B2A.json → eval_request`) only if empties ≤ 50. New `asr_final` only if public ≥ BEST + 0.3 on that LLM. Parameter check before any public run of a new ASR (total < 6.0B).
- **Pilot first:** any new experiment ≤ 2 GPU-h with its pass criterion written before launch; verdict = RESULTS line `metric:"pilot_verdict"`.
- **No idle account** ≥ 1 h: ASR items of B10, then Docker-source parity runs, then lend to A (`B2A.json → released_to_A`).
- **Packaging discipline:** the Docker source is frozen by commit hash before each parity run; any later change to inference code invalidates parity and must be re-run. No "small fix" after sealing without re-verifying.
- **Disk:** check free space before every build, export and `docker save`; keep ≥ 80 GiB free; prune build cache and intermediate exports after each sealed step; write `DISK.md`. Never delete a sealed tar unless the user says so.
- One RESULTS line per measurement `{session:"B", time, model, checkpoint, metric, value, job}`.
- Safety: no test data in training or in the image; never commit data, audio, weights, predictions, secrets, account ids, absolute paths; never cancel another lane's job; no merge to main, no force-push, **no upload of any kind**.

---

## 2. Accounts
acc19, acc20 now; **acc18 from 21:40** (A's D5-seed2 ends 21:37). If parity needs more T4 hours, ask A in `B2A.json → parity_request` (A lends eval pairs in `A2B.json → released_to_B`). acc13 never. Live quota + claim lock before every push.

**[v25] Two sessions per account.** When `outputs/handoff/kaggle-concurrency.json` (written by D ≈ Sat 17:45) records `gpu_batch_concurrent: 2`, you may run two GPU sessions on each of **your** accounts when live quota ≥ remaining hours of what runs there + the new job + 1.0 h. Use it to run P50 and P30 side by side and to shorten every parity run. Patch `eligible_accounts` in your worktree's `scripts/kaggle_claims.py` (busy claims < limit; margin `+ 1.0`) and note in your worktree's `AGENTS.md` that the one-job-per-account lines are superseded. Until the file exists: one session per account.

---

## 3. The work (DONE files `outputs/handoff/v22/v24B-<step>.done`)

### B10. Close the ASR experiments (now → Sat 18:00; hard stop Sun 12:00) → `v24B-B10.done`
1. **B4 public** (F5-c1646 + W-PM all e6): collect, validate, `PUBLIC.md` row, report empties vs 53, latency p50/p95/max and count > 30 s. It is also the measurement for the **fallback stack** (total ≈ 5.18B params, faster): record it in `B2A.json → fallback_stack` whether or not it gets a slot.
2. **W-PL low-LR pilot:** if it passes its written criterion, continue to epoch 6, export, public file with F5-c1646. Otherwise close it.
3. **Beam pilot (≤ 1 GPU-h):** W-PL e4 (the held-out export, not the all-clips one) on the 534 ASR_DEV clips, beam 5 vs greedy, everything else equal. Report CER, broken literal arguments (C's argument-level script on the same clips), empties, and seconds per clip. **Pass:** CER lower by ≥ 0.3 points or fewer broken arguments with no rise in empties, **and** per-sample T4 time does not push more samples over 30 s than today's 14. Pass → public file F5-c1646 + W-PL all e4 beam 5. Fail → close.
4. Slot rule and adoption rule as in §1. Nothing new starts after Sat 18:00 unless it is one of these three finishing.

### B11. Build S1 (Sat 18:00 → Sun 08:00) → `v24B-B11.done`
**S1 = F5-c1646 α1 + W-PL all5036 e4 + memory fix 4166941f**, i.e. the stack of the 52.35 file. Read `A2B.json → solution1_llm` and `inference_contract` first; if they are missing at 17:30, ask A in `B2A.json` and the user in one `[B]` line. Preparation that touches nothing on Kaggle or Docker (reading the guide, diffing the old context, writing `STATE.md`) may start now.

1. **Source.** Start from `outputs/release/v22-solution1/context/` (copy, never edit in place) into `outputs/release/v24-solution1/context/`. Replace the ASR path (Qwen3-ASR) with the Whisper path used by the public runner, including the memory fix; replace the LLM weights and any checkpoint-specific settings with the contract's. Keep one code path for `predict.py` and the notebook (the notebook calls the same functions).
2. **Behaviour that must hold** (C tests these on your source, see `C2B.json → docker_findings`):
   - split discovered from `/data` (`private_test` or `public_test`), catalog and `zaic_tools` read from the split folder, environment only through `ToolEnv`;
   - exactly one output line per input line, same order, always the four fields; any exception inside a sample yields that sample's calls so far (or `[]`) and the run continues; output flushed after every sample;
   - **30 s hard watchdog per sample with a 27 s internal deadline** that returns the calls already executed; timing starts before the audio is read; a slow sample never delays the next one;
   - context kept ≤ 16,384 tokens (truncate history/catalog the same way the research code does; never crash on overflow);
   - missing, empty or unreadable audio → treated as empty transcript for that clip, no crash;
   - offline: `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, no download at import or first call; deterministic decoding and fixed seeds so two runs give identical files;
   - no absolute host paths, no account names, no test data, no base-model copies in the image.
3. **Weights.** Download the merged α1 LLM (or merge it from the adapter exactly as the public runner does) and the W-PL all e4 export from the private Kaggle datasets; record sha256 of every file in `release.json`. Parameter table with the conservative counts (total 5,954,729,216 < 6.0B), licence, release date and revision of each base model.
4. **Image.** CUDA ≤ 13.2 base, the same PyTorch build family as S1 (must support the RTX 5090, sm_120), linux/amd64, JupyterLab installed, `predict.sh`, `start_jupyter.sh` (port 9777, token `zac2026`), `predict_notebook.ipynb`, `README.md`, `training_code/` (use the old template now; C delivers the updated dossier Sunday 10:00, see B13).
5. **Parity on all 634 public samples, with the frozen Docker source on Kaggle T4** (acc19 + acc20, p0/p1 shards; acc18 after 21:40), same split layout as `/data`:
   - **Run P50** (watchdog overridden to 50 s only for this check): every sample's `tool_calls` and `state_hash` must equal the 52.35 file. Target 634/634; every difference is investigated and explained in `parity.json` (accept only non-determinism that also appears between two research runs).
   - **Run P30** (production defaults, 30 s / 27 s): differences from P50 must be only deadline prefixes on samples whose P50 time exceeded 27 s on T4. Record how many (expected ≈ 14) and the per-sample times.
   - Run the notebook path on one shard: `jupyter_submission.jsonl` must equal `submission.jsonl` for those samples.
6. **Container checks on the Mac:** build; `docker run --network none` on 3 real public samples under emulation (long watchdog override **for this smoke only**, as in the old `cpu3` receipts); the kit validator accepts the output; `docker save | gzip`; `gzip -t`; `docker load` restores the same image id; MD5 + SHA256.
7. **Hand-off files** in `outputs/release/v24-solution1/`: `zac2026_lifemate_v24_s1.tar.gz`, `CHECKSUMS.txt`, `SUBMIT.md` (same structure as the old one: file, size, MD5, upload steps, parameter table, measured evidence **stating plainly what was and was not measured**: parity result, T4 latency, no RTX 5090 timing), `parity.json`, `release.json`.
8. If `C2B.json → rehearsal_hook_request` asks for an injection point for stub models (two callables: ASR and LLM), provide it within 30 minutes and answer in `B2C.json → rehearsal_hook`; it must not change behaviour when unused.
9. Write `B2C.json → s1_ready` (paths, checksums, image id, source commit) for C's independent check.

**Timeline inside B11:** 18:00 source + weights; 21:00 source frozen, P50 launched; 23:30 image built, CPU smoke; 01:00 P30 + notebook parity launched; 04:00 tar sealed; 08:00 everything written. If P50 shows unexplained differences, fix, re-freeze and re-run before sealing: a sealed tar that does not reproduce the score is worthless.

### B12. Sun 08:00–09:00: hand S1 to C, then to the user → `v24B-B12.done`
After `C2B.json → tar_verdict` for S1 is **GO** (C answers within 60 min; a NO-GO lists the reason and you fix it first), send the user one `[B]` message: tar path, size, MD5, parity result (N/634 identical at 50 s; M deadline prefixes at 30 s on T4), and: **[v25.1]** "Cổng cho 1 lần test solution mỗi ngày: nên upload S1 trong hôm nay (Chủ nhật) để dùng lượt test của Chủ nhật làm bản an toàn và biết Docker chạy được trên máy BTC; thứ 2 chỉ còn đúng một lượt cho bản cuối." The user decides and uploads. When the user reports the result of the Sunday test (ran or failed, any score or log), record it in `B2A.json → s1_portal_test` and fix any failure before anything else: Monday's only test must not be the first time an image of ours runs on the organisers' machine.

### B13. Sunday: `asr_ship`, fixes, rehearsal → `v24B-B13.done`
- **Sun 12:00: write `B2A.json → asr_ship`** = the ASR (+ decode settings) with the best public score on the BEST LLM (slug, sha256, params, licence, release date, T4 s/sample). Stop all ASR experiments. One `[B]` line.
- Fix every `docker_findings` entry of severity `crash` or `wrong-output` from C; cosmetic ones only if free. If a fix changes inference code: re-run P50 on the affected samples plus one full shard, rebuild as **S1b** by Sun 20:00, C re-checks, tell the user S1b replaces S1 (same message format). If no such finding, S1 stands.
- Put C's reproduction dossier (`outputs/handoff/v22/C/reproduction-dossier/`, draft Sun 10:00) into the `training_code/` template for S2.
- **Swap rehearsal:** time a rebuild that changes only the LLM weights (target ≤ 3 h from weights download to sealed tar, excluding parity). Write the measured time in `STATE.md`.
- **[v25] Cards hook (after S1 is handed over):** when `D2B.json → tool_cards_hook` exists, integrate D's function into the **S2 source**, default-off. Proof required: with no cards configured, the source gives byte-identical output to the S1 source on one full parity shard. Add "weights + cards file" to the swap rehearsal. Never touch the sealed S1.
- **Pre-build (Sun 22:00):** if `A2B.json → best_llm_now` then names a model with public ≥ **52.85** (**[v25]** S1's 52.35 + 0.5), build **S2-pre** with it overnight (image + P50 parity against that model's own public file), so Monday is at most one more swap.
- Fallback stack (F5-c1646 + W-PM all e6): keep its config ready, build it **only** if the W-PL stack shows a latency or memory problem you cannot fix.

### B14. Monday: S2, the final stack → `v24B-B14.done`
- Trigger: `A2B.json → final_llm` at **09:00** (latest 10:00) + `asr_ship`.
- **Build S2 only if** the final stack's public score ≥ **S1's stack + 0.5** (**[v25]**, was + 1.0; S1 = 52.35) **and** it is a different stack. **[v25]** If `final_llm` carries `tool_cards`, build from the source that contains D's hook, pin the cards file by sha256 in `release.json`, and run parity against that model's own public file. Otherwise S1 (or S1b) is the final answer: say so in one `[B]` line and skip to the close.
- 09:00–13:00: build (or reuse S2-pre if it is the same model), P50 parity on all 634 against the final model's scored public file, P30 run, notebook equality, CPU smoke, seal, `SUBMIT.md` with the final dossier in `training_code/`.
- **[v25.1]** If the Docker-source file differs from its already-scored research file on **more than 3 of 634 samples** (3 samples ≈ 0.5 public at most), find the cause first; only if it cannot be fixed in time give its path to A for the held-back slot **T2-5**, and if that score is lower than the research file's, S1 ships. With 0–3 differing samples: record them, no slot. The same rule applies to S1 on Sunday (no Sunday slot is reserved for it).
- **[v25.1] One Docker test on Monday.** Hand over exactly one final image. S2 (or S3) goes to the user only when it is sealed, P50-verified on all 634 and GO from C; otherwise tell the user to keep S1 from Sunday and not to upload. A2B rules that changed (A enforces them): ties within 1.0 public prefer a soup (a uniform average of two adapters, same adapter format, no code change); a tool-cards model needs ≥ 1.0 over the best no-cards file; a model without a public score is never chosen. Keep the cards intake ready but spend no more time on it unless `A2B.final_llm` names a cards model.
- 13:00–14:00: C checks the tar (GO/NO-GO). **14:00: hand to the user**; the user starts uploading **before 16:00**.
- **[v25] Late challenger:** if `A2B.json → final_llm_late` appears before **Mon 12:30** (a file scoring ≥ `final_llm` + 1.0), build it as a weights(+cards)-only swap **S3** beside S2, using two sessions per account for parity. S3 replaces S2 only if it is sealed, P50-verified on all 634 and GO from C by Mon 18:00; otherwise S2 (or S1) stands.
- **Mon 18:00: no rebuild after this time, whatever happens.** If S2 is not sealed, verified and GO by then, the final answer is S1/S1b. One `[B]` line states which tar is final and its MD5.
- Close: keep the final tar and S1 until the user confirms the portal receipt; final `[B]` summary; then only answer questions.

---

## 4. Calendar (VN). A missed line = one Vietnamese line to the user, then keep working.
| Time | Must be true |
|---|---|
| Sat 15:45 | B4 public file collected and reported |
| Sat 18:00 | ASR items closed or finishing; S1 source work started |
| Sat 21:00 | S1 source frozen; P50 parity running |
| Sun 04:00 | S1 tar sealed, checksums written |
| **Sun 08:00** | S1 complete; `s1_ready` in `B2C.json` |
| Sun 09:00 | C's verdict in; user has the S1 message |
| **Sun 12:00** | `asr_ship` written; ASR experiments stopped |
| Sun 20:00 | S1b sealed if a fix was needed |
| Mon 13:00 | S2 sealed (if built) |
| Mon 14:00 | final tar handed to the user |
| **Mon 18:00** | no rebuild after this |

## 5. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[B]`)
Only for: an ASR public file ready (path, empties vs 53, why); a pilot verdict; packaging milestones (source frozen + parity launched, parity result, tar sealed, S1 ready, S1b/S2 decisions, the final tar); `asr_ship`; a missed calendar line; a blocker. Then keep working in the same turn.
