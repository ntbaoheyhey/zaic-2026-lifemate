# LifeMate v24-C: Docker rehearsal tests, public-file comparison, reproduction dossier (lane C of 4)

> **v25.1 merged (Sat 14/11/2026 21:30 VN, user-approved slot plan).** C22 extended: pairwise identity table among all candidate files, transition counts, near-duplicate flag, four fixed refresh times. Marked **[v25.1]** below. Everything else continues unchanged. Plan (Vietnamese): `research/lifemate/ke-hoach-10-luot-nop.md`.
>
> **v25 merged (Sat 14/11/2026 16:00 VN, user request).** Lane D added; new step C26 (leak and quality review of D's tool cards and data, ≤ 45 min each); four rehearsal cases for cards; diffs against D's twins; dossier additions. Every change is marked **[v25]** below. Your current steps continue unchanged. Reasoning: `research/lifemate/kiem-chung-huong-rl-v25.md`.

Written by the reviewer on **Sat 14/11/2026 13:00 VN**, after a full read-only audit of the three lanes on the Mac and after the user approved the v24 direction (plan: `research/lifemate/ke-hoach-v24.md`), including this change of role for lane C. This file **replaces `codex-v23-C.md` and every earlier C prompt**; everything still valid is restated here, so read nothing older. You may be a new Codex session with no history: §0 is your onboarding. The user re-pastes this same file (or "read research/lifemate/codex-v24-C.md and follow it") after every restart; §R tells you where to continue. Every future change is edited into this file.

**Lanes.** A = LLM training, public files, `PUBLIC.md`, the upload list. B = ASR close-out, then **Docker packaging** (ordered by the user 14/11 12:21): S1 = the 52.35 stack tonight, S2 = the final stack Monday. **C (you) = find what would crash or lose points on the private test before the organisers do; compare each new public file with the BEST file without labels; write the reproduction dossier the organisers require; give an independent GO / NO-GO on each tar.** **[v25] D = per-tool documentation in the prompt ("tool cards": a JSON file merged into tool descriptions, option `tool_cards`, default off) and self-training on ToolEnv rewards (`research/lifemate/codex-v25-D.md`). D reads your generator, fixtures and banks (read only), asks through `D2C.json`; you answer in `C2D.json`.** Nobody touches another lane's files, jobs or accounts.

Work in your existing git worktree for branch `c-asr` (`git worktree list` shows its path; `outputs` and `.venv` are symlinks to the main repo `~/Documents/ChatGPT/zaic`); commit only there. Your files go under `outputs/handoff/v22/C/`. Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[C]`.**

## What changed from v23 (read once)

| Change | Why |
|---|---|
| **Mass synthetic generation stops after batch c52** | 50 batches / 114,794 rows are delivered; each training run samples ≈ 3,900 of them; an untrained model already scores ≈ 92 on SYNTH_HOLD, so more rows of the same kind add almost nothing |
| New main job: rehearsal tests of B's Docker source | Final rank = private test run from Docker. The BEST stack has never been packaged; unknown apps, odd inputs and the 30 s limit are where a package silently loses points |
| New: label-free diff of every new public file vs BEST | 10 portal uploads are left; a file nearly identical to a scored one is not worth a slot |
| New: reproduction dossier | The organisers require `training_code/` with code, download URLs, seeds; nobody has assembled it for the new stack |
| New: independent tar check | B built it; a second pair of eyes before the user spends an upload |

Unchanged: no test data in any training input; CPU only; never edit A/B files; one 15-minute schedule; no idle state; target 90 stays the user's goal. **[v25] When polish and a chance of a higher score conflict, take the chance; your floors are the leak rule and honest GO / NO-GO verdicts.**

> ## ⛔ Hard rules
> 1. **No public/private test data in training (competition rule, zero tolerance).** Public files and transcripts are used only for analysis and measurement. Nothing derived from them goes into training data, synthetic rows, word lists, prompts or rules. Public-derived notes live only in `outputs/handoff/v22/C/analysis-public/`. Run `scripts/c_check_no_public_leak.py` before every hand-off; every hand-off entry carries `leak_check: "pass"`.
> 2. **You build no Docker image and package nothing.** You test B's source and B's tar. You never edit B's or A's files, scripts, state, `datasets.json` or jobs; you report through `C2B.json` / `C2A.json`. You never upload anything anywhere.
> 3. **Rehearsal test data is built only from train samples and program-invented fixtures**, never from public samples (public samples may be *run* through the code as a read-only check, not copied into test fixtures that get committed).
> 4. **Disk and CPU:** Mac is shared; floor 80 GiB free, B needs ≈ 40 GiB for images tonight. Your new files ≤ 3 GB; ≤ 4 worker processes, `nice -n 10`; no model downloads. A `docker load` of B's tar is allowed only as described in C23.
> 5. **Anti-loop:** every step has a time box and a deliverable. At the end of the box write what you have, mark DONE (add "partial" if so) and move on.

---

## R. Resume (every start, every restart, after every autocompact)

1. Save this file verbatim as `research/lifemate/codex-v24-C.md` in the main repo; add one line to `outputs/handoff/v22/C/C-NOW.md`: "v24-C active, replaces v23-C; role changed to Docker rehearsal / diff / dossier".
2. Read in this order, nothing else: this file → `C/C-NOW.md` → `B2C.json` (`s1_ready`, `s2_ready`, `rehearsal_hook`, answers) → `A2C.json` (`hard_example_run`, `synth_request`) → **[v25]** `D2C.json` (`cards_review_request`, `data_review_request`, `dossier_inputs`) → `B-NOW.md` and `A-NOW.md` (read only) → the bottom of `PUBLIC.md` (read only).
3. Continue with the **first step in §3 whose marker is missing** (`outputs/handoff/v22/C/DONE-<step>`). Never redo a step with its marker. C1–C13 of v23 are history; do not reopen them.
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/C/C-NOW.md and research/lifemate/codex-v24-C.md §R, then continue". At every wake also check: new files in `outputs/public/` (C22), `B2C.json` (C23), `outputs/handoff/v22/synth/incoming/` (teammate batches, until Sun 06:00), **[v25]** `D2C.json` (C26). **No idle state:** if a step waits on B, work on the next one.

---

## 0. Onboarding (facts; do not re-derive)

- Zalo AI Challenge 2026, LifeMate: Vietnamese voice → ASR → LLM tool calls on ToolEnv; a sample scores only if the final app state matches. Final ranking = **private test** (20–23/11) run by the organisers from our Docker; **Docker frozen Mon 16/11/2026 23:59 VN**.
- **BEST public 52.35** = F5-c1646 α1 (Qwen3-4B-Instruct-2507 + LoRA) + W-PL all5036 e4 (PhoWhisper-large fine-tuned on all 5,036 train clips). File `outputs/public/v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl`: 53 empty, 60 final asks. 10 portal uploads left through 16/11.
- Data kit at `~/Downloads/train+public_test`: train 1,545 labelled samples; public 634 samples, 410 of them with one of 11 apps absent from train (34 tools). **The private test may contain apps and tools nobody has seen**; the catalog arrives with the test.
- Official Docker guide: `work/v22b/official-guideline/docker-guide.txt` (read it fully before C21). Key points:
  - grader: 1× RTX 5090 32 GB, 64 GB RAM, no network, `/data` read-only, **30 s per sample** timed from before the audio is read;
  - input `/data/<split>/` with `<split>.jsonl`, `<split>_tools_catalog.json`, `<split>_environment/<id>/state.json` (only via `zaic_tools`), `audio/<id>/<id>.wav` + `_u1.wav`…, and the split's own `zaic_tools/` (must be the one imported);
  - output `/result/submission.jsonl`, one line per input line: `{"id","tool_calls","state_hash","time"}`; `predict.sh` runs it; `predict_notebook.ipynb` must produce an identical `/result/jupyter_submission.jsonl`;
  - `training_code/` with README (idea, models, params, context length, agent loop, data, synthetic data), all training code, download URLs, fixed seeds; base models not inside the image.
- Limits: LLM < 5B, total < 6B params (current stack 5,954,729,216), context 16,384 tokens, models released before 26/10/2026.
- B's Docker source for S1 will be at `outputs/release/v24-solution1/context/` (frozen ≈ Sat 21:00). Until then the old package source `outputs/release/v22-solution1/context/` (read only) has the same skeleton (`predict.sh`, `package/`, notebook) with a different ASR.
- Your earlier results that stay useful: `C/C-FINAL.md` (ASR breaks 17 % of literal arguments on held-out train clips, names 20 %), `C/analysis-public/c11-*.md` (empties are the LLM stopping by itself; many are correct), `scripts/c_check_no_public_leak.py`, `validate_synth.py`, the synthetic generator and banks.

---

## 1. Hand-off files (the only channel; A and B read them every 15 minutes)
- `C2B.json` (you → B): `docker_findings[]` = `{id, severity: "crash" | "wrong-output" | "cosmetic", case, repro (exact command + fixture path), observed, expected, time}`; `tar_verdict` = `{solution, verdict: "GO" | "NO-GO", reasons[], checks{…}, time}`; `rehearsal_hook_request` if you need an injection point; `dossier` = `{path, status: "draft" | "final", time}`.
- `C2A.json` (you → A): `public_diffs[]` = `{file, sha256, vs, identical_pct, empties, asks, by_group{…}, note, time}`; `hard_examples` = `{path, rows, sha256, leak_check, time}`; `synth_batches[]` as before.
- **[v25]** `C2D.json` (you → D): `cards_review` = `{file, sha256, verdict: "pass" | "fail", reasons[], time}`; `data_review` (same shape); `hard_examples` (the same entry you give A).
- Every entry has a timestamp and, where data is handed over, `leak_check`. If something urgent is unanswered after 30 min, ask the user in one `[C]` line to paste "đọc C2B.json" (or C2A) into that session.

---

## 3. The work (markers `outputs/handoff/v22/C/DONE-<step>`)

### C20. Close synthetic generation (now, ≤ 30 min after c52 finishes) → `DONE-C20`
Deliver c52 as usual (validator, 20-row audit, hold-out, `C2A.json → synth_batches`, one `[C]` line), then **stop mass generation**: no c53 unless A asks. Keep, until **Sun 06:00**:
- intake of teammate batches from `synth/incoming/` within 30 min of arrival (same checks as before);
- **targeted batches only on request**: `A2C.json → synth_request` (e.g. a tool family A sees failing) → ≤ 2,000 rows within 2 h;
- **hard-example pack** if `A2C.json → hard_example_run` appears: filter the rows the model failed with gold text, drop any whose label fails the validator, keep ≤ 3,000 stratified by app and family, deliver as `C2A.json → hard_examples` **before Sun 09:00** or not at all (**[v25]** write the same entry to `C2D.json → hard_examples`).
Update `C/C-FINAL.md` with the final synthetic section (batches, rows, audits, rejects).

### C21. Private-test rehearsal suite (Sat 13:30 → 22:00, then re-run on B's frozen source) → `DONE-C21`
Goal: every way the private test can differ from our public runs is exercised on CPU **before** the image is sealed.

1. **Harness** `work/c-rehearsal/` in your worktree: builds a fake test root in the exact `/data/<split>/` layout from **train samples + program-invented fixtures** (your synthetic generator's fixtures cover the 11 new apps), with the kit's `zaic_tools` copied into the split folder, and runs B's entry point (`predict.py` / the functions the notebook calls) against it with **stub models**: a stub ASR that returns a scripted transcript per clip and a stub LLM that replays a scripted sequence of calls (or sleeps, or raises). If B's source has no clean injection point for stubs, write `C2B.json → rehearsal_hook_request` with the minimal interface you need (two callables) and meanwhile build the harness against `outputs/release/v22-solution1/context/` (read only). Never patch B's files; wrap or monkey-patch from your own harness.
2. **Cases** (each is one fixture + one assertion; table in `C/rehearsal-report.md` with pass/fail and the finding id):

| Group | Cases |
|---|---|
| Layout | split named `private_test`; split named `public_test`; `/data` read-only; `/result` missing; `zaic_tools` imported from the split folder, not from the image; `state.json` never opened directly (trace file opens) |
| Output contract | one line per input line, same order, four fields, valid JSON, `ensure_ascii` irrelevant; kit validator accepts the file; output flushed per sample (kill the process mid-run: completed lines survive); duplicate ids in input; 0 samples; 2,000 samples (run time grows linearly, memory flat) |
| History | no history; 12 history turns with large `tool_results`; history with a turn whose audio is missing |
| Audio | current-turn wav missing; 0-byte wav; 60 s wav; wrong sample rate; stereo; a non-wav file with a `.wav` name |
| Catalog | apps and tools never seen anywhere (new names, new argument types, nested objects, enums, optional args); a catalog 5× larger than public's; a sample installing 15 apps; context beyond 16,384 tokens (must truncate, not crash; record what was dropped) |
| Agent loop | stub LLM returns: malformed call, unknown tool, wrong argument type, a tool that raises inside ToolEnv, 50 calls in a row, nothing at all, only `sys.ask_missing_info` |
| Time limit | stub LLM sleeps 40 s on one sample: that sample returns within 30 s with the calls already executed, `time` ≤ 30,000 ms, **the next sample is unaffected**; stub ASR sleeps 40 s: same |
| Isolation | no network access attempted (run with networking blocked for the process); no write outside `/result` and temp; no absolute host path, account name or test id in the source tree (`grep`); environment variables for offline mode set |
| Determinism | two runs of the same root give byte-identical `tool_calls` and `state_hash`; notebook path output equals `predict.sh` output on the same root |

   **[v25] Tool-cards cases** (run on lane D's function through your harness as soon as D's worktree has it, and again on B's source once B integrates the hook, expected Sunday afternoon): (a) cards file absent or option off → output identical to the no-cards run; (b) a tool whose name has a card but whose schema differs → the organisers' description is used, no crash; (c) a tool with no card → unchanged behaviour; (d) cards push a sample beyond 16,384 tokens → cards are dropped first, nothing else is lost, no crash.

3. **Report every failure at once** as a `docker_findings` entry (do not wait for the full suite). `crash` = the run stops or a line is missing; `wrong-output` = a sample that could have scored returns less than it should (e.g. loses executed calls, wrong order, wrong `state_hash`); `cosmetic` = everything else.
4. First full pass on the old context by **Sat 18:30** (it finds harness bugs and inherited defects before B copies the skeleton; send inherited findings to B immediately). Full pass on B's frozen S1 source within **2 h of its freeze** (≈ Sat 23:00). Re-run the affected cases after each B fix. One `[C]` line to the user per full pass: cases run, failures by severity.

### C22. Label-free diff of every new public file (continuous, within 20 min of each file) → no marker; log `C/analysis-public/public-diffs.md`
For each new kit-valid file in `outputs/public/` (A's and B's), compare with the current BEST file and with its parent model's file if one exists: share of samples with identical call lists; empties and final asks, split by "installs a new app" vs "old apps only"; samples that moved empty ↔ non-empty; mean calls per sample; count > 30 s if the trace has times. Write `C2A.json → public_diffs[]`. **Flag** a file that is ≥ 97 % identical to an already-scored file ("not worth a slot") and a file whose empties rise by > 10 over its parent ("possible regression"). Analysis only: no labels are made, nothing goes into training. **[v25]** For lane D's files also compare against the no-cards twin D names in `PUBLIC.md`; the split "installs a new app" vs "old apps only" matters most there (cards are aimed at the first group).

**[v25.1] Pairwise table for slot choice.** Ten portal slots are left and two files ≈ 70 % identical score within noise of each other (≈ 1.5 points), so A avoids near-duplicates and on Monday picks the candidate least similar to the others. For every new kit-valid file also compute the share of identical call lists **against every other unscored candidate file** and against every scored file, and keep one symmetric table `C2A.json → public_pairwise` (file sha256 × file sha256 → identical %), refreshed within 20 min of each new file. Per file add the transition counts versus BEST (act→ask, ask→act, empty→act, empty→ask, act→empty), split by new apps / old apps only. Flag `near_duplicate_of` when a file is ≥ 80 % identical to another unscored candidate or ≥ 97 % to a scored one. The table must be current at **Sun 07:15, Sun 10:15, Mon 00:00 and Mon 06:45** (A sends upload lists right after). No score is ever inferred from these numbers.

### C23. Independent check of each tar (S1: Sun 08:00–09:00; S1b if any; S2: Mon 13:00–14:00) → `DONE-C23-s1`, `DONE-C23-s2`
Triggered by `B2C.json → s1_ready` / `s2_ready`. One hour, checklist in `C/tar-check-<solution>.md`:
1. `gzip -t`, MD5 and SHA256 equal B's `CHECKSUMS.txt`; size sane.
2. **Inspect without a second copy on disk:** list the image layers from the tar stream (`tar -tzf` on the archive and on each layer, streamed) and search file names and text files for: test data (`public_test`, `private_test` data files, `.wav`, `submission.jsonl` from our runs), secrets (Kaggle credentials, tokens, account ids, e-mail addresses), absolute host paths, base-model copies, training data. Required files present: `/code/predict.sh`, `/code/predict_notebook.ipynb`, `/code/start_jupyter.sh`, `/code/training_code/README.md`, the weights listed in `release.json` with matching sizes.
3. If B's image with the same image id is already loaded in Docker on the Mac, run **your** rehearsal root (train-derived, 10 samples) through `docker run --network none -v <root>:/data:ro -v <out>:/result … bash /code/predict.sh` under emulation with the smoke watchdog override B documents; the kit validator accepts the output. Do not `docker load` a second copy unless free disk ≥ 140 GiB.
4. Read `SUBMIT.md`: parameter total < 6.0B, licences and release dates present, parity numbers stated, nothing claimed that was not measured.
5. Verdict **GO** or **NO-GO** with reasons in `C2B.json → tar_verdict` and one `[C]` message to the user. A NO-GO needs a concrete, reproducible reason; doubt alone is a finding of severity `cosmetic`, not a NO-GO.

### C24. Reproduction dossier (draft **Sun 10:00**, final **Mon 12:00**) → `DONE-C24-draft`, `DONE-C24-final`
Folder `outputs/handoff/v22/C/reproduction-dossier/` (B copies it into `training_code/`; template: `outputs/release/v22-solution1/context/training_code/` and `reproduction-snapshot/`). Built from receipts on disk, not from memory; where a fact is missing, list it under "open items" and ask the owning lane through C2A/C2B.
- `README.md` (the organisers' required content, English + a short Vietnamese summary): idea of the solution; ASR model and LLM (name, base revision, release date, licence, parameter count, context length); the agent loop and tool calling; training data; how the synthetic data is generated (program solvers replayed on ToolEnv, wording banks, ASR-confusion noise from train clips only) and its share in training.
- **LLM chain**, step by step from the base model to the shipped adapter (base → I13 → C2-c1178 → F5 segment 1 → …, as recorded in `configs/v22-arms.json`, `datasets.json`, `RESULTS.jsonl`, A's runbooks and kernel receipts): for each step the script, config, seed, data pins (dataset slug + version + sha256), hours, and the command to re-run it.
- **ASR chain**: original PhoWhisper-large → W-PL all5036 e4 (`asr-final-wpl-all-epoch4.json`, B's training-reproduction receipts): script, recipe, seed, clips, command.
- `DOWNLOADS.md`: URL, version and sha256 of every model and dataset needed (private Kaggle resources shared with the competition group; note that they must not change after the deadline).
- `NO-TEST-DATA.md`: for every training input (gold, noisy pools, REPLAY, every synthetic batch, hard examples) the evidence that no public/private test item is in it (leak-check receipts, id scans).
- `SEEDS.md`: seeds of training and inference; statement of deterministic decoding.
Final version after `A2B.json → final_llm` (Mon 09:00–10:00): add the last steps of the chain; if the final model equals S1's, the draft plus a one-line update is the final.

### C26. [v25] Leak and quality review for lane D (each request ≤ 45 min, ahead of everything except a `crash` finding) → no marker; log `C/d-reviews.md`
- `D2C.json → cards_review_request` (cards file + sha256): run `scripts/c_check_no_public_leak.py` on it; confirm that no card text, example or word comes from public/private requests, transcripts, audio, environment states, our public predictions or anything under `C/analysis-public/` (allowed sources: the two tool catalogs, ToolEnv behaviour on invented fixtures, train labels); every example call passes the kit validator; spot-read 20 cards for statements that contradict the schema or the tool's real behaviour on your fixtures. Verdict in `C2D.json → cards_review`.
- `D2C.json → data_review_request` (a training pack built from sampled trajectories on train and synthetic tasks): the same leak checks as a synthetic batch plus a 20-row audit; verdict in `C2D.json → data_review`.
- A cards file or pack without your "pass" gets no portal slot (A enforces it), so answer fast. One `[C]` line per verdict.
- Dossier: if `final_llm` uses cards or D's data, add how the cards were written and the sampling/filtering recipe (`D2C.json → dossier_inputs`) to C24, with their leak receipts in `NO-TEST-DATA.md`.

### C25. Stop
After the S2 verdict (or after B states that S1/S1b is final), update `C/C-FINAL.md` (rehearsal summary, findings and their fixes, tar verdicts, dossier), send the final `[C]` message, and stop.

---

## 4. Calendar (VN). A missed line = one Vietnamese line to the user, then keep working.
| Time | Must be true |
|---|---|
| Sat 13:30 | c52 delivered, mass generation stopped |
| Sat 16:00 | harness runs end to end on the old context with stub models |
| Sat 18:30 | first full rehearsal pass (old context); inherited findings sent to B |
| B's source freeze + 2 h (≈ Sat 23:00) | full pass on the S1 source; findings sent |
| each new public file + 20 min | diff in `C2A.json` |
| Sun 09:00 | S1 tar verdict; hard-example pack delivered or dropped |
| Sun 10:00 | dossier draft |
| Mon 12:00 | dossier final |
| Mon 14:00 | S2 tar verdict (if S2 is built) |

## 5. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[C]`)
Only for: c52 delivered and generation stopped; each full rehearsal pass (cases, failures by severity); a `crash` or `wrong-output` finding (one line each, at once); a public file flagged "not worth a slot" or "possible regression"; each tar verdict; the dossier draft and final; a blocker; the end. Then keep working in the same turn.
