# LifeMate v23-C: ASR (voice → text) error analysis (done) → synthetic data for the 11 new apps (lane C of 3)

> **Đã gộp v23.1–v23.4 (Sat 14/11/2026 00:45 VN).** This main file now contains every still-valid line of the addenda v23.1, v23.2, v23.3 and v23.4; **do not read those addenda any more**. Every future change is edited into this main file.

> Rules: target 90 is the user's goal; **no packaging / no solution build** (the user tests only one solution per day, packaging only on a separate instruction); **no public/private test data in any training input, pack or synthetic row**; CPU only (GPU only via `released_to_C` or B); an account in `released_to_C` that you do not push a job on within 1 h goes back to its lane (A or B marks it `RECLAIMED`), so never hold one "just in case" (Sat 14/11: acc9 and acc18 returned this way); **no idle state**; next CPU priority (Sat 14/11): extend the c11 empty-answer analysis to the newest files (F5 + W-PM e4, C2 + W-PL all) and feed the new-app request types behind empty answers into the next SYNTH batches (still no test text in any row) (A and B are running, so C runs too); one 15-minute schedule.

**Lanes.** A = LLM training and public files of LLM checkpoints. B = the shipping ASR (`asr_final`), ASR training, cross-fit transcripts, Mac disk. **C (you) = (done) ASR error clusters, audio preprocessing and fix tests; (now) synthetic training data for the 11 new apps on the Mac CPU, the input pack and the intake for a teammate's synthetic data, and analysis of empty outputs.** Nobody touches another lane's files, jobs or accounts.

Work in git worktree `~/Documents/ChatGPT/zaic/.worktrees/c-asr` (branch `c-asr`, created from `codex/lifemate-autopilot`; symlink `outputs` and `.venv` to the main repo); commit only there. Your files go under `outputs/handoff/v22/C/`. Repo prose in English. **Every message to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[C]`.**

## Basis of this prompt (read once)

**From the v22 plan:** ASR is the largest measured loss (gold text 53.1 vs audio 35.8 on A152 with the old ASR); audio is clean, the errors are domain (names, numbers, colloquial and regional words, foreign words); ASR_DEV (534 held-out clips) is the ASR gate; no test data in training.

**From the real state (Mac, 19:30):** W-PM fixed most of it (public 35.50 → **45.98**), yet the reviewer's check of 45 public samples still found W-PM breaking slot words that ASR2 sometimes heard right, and 4 empty W-PM outputs. Two held-out transcript sets exist **with gold text**: W-PM on ASR_DEV (534 clips) and ASR2 cross-fit on all 5,036 train clips; W-PM cross-fit on all 5,036 clips is being produced by B (expected tonight). So the analysis can be done on gold data, at scale, without guessing.

**User proposals:** a lane that clusters ASR errors: applied as this lane. Scope voice → text only: applied. Start from ASR_DEV with gold, use public only to confirm clusters: applied (C1 before C2). CPU + accounts released by A and B: applied (A and B each release 1 after the Sat 07:00 reset). Communicate via C2A/C2B, A and B read them every 15-minute poll: applied. **Adjusted:** C does not train or change the shipping ASR itself; B adopts a C fix only if it beats 45.98 + 0.3 on public with the same LLM, because ASR_DEV and A152 have both mispredicted public before (A152 said +1.5 for an ASR that gave +10.5). No packaging: applied.

> ## ⛔ Hard rules
> 1. **No public labels in training (competition rule, zero tolerance).** Public audio and any transcript of it are used only to learn which error types exist and how often, and to measure public scores. Never build training data, lexicon, hotword list, correction table or synthetic sentence from public audio, public transcripts, user listening notes or any correction of a public sample. No public id or public-only string in code. Allowed: train audio + train text; text generated from train or from the **tool specs/catalog of the apps as the agent sees them at runtime** (including the 11 public-only apps, their spec is input, not a label); values known at runtime for the same sample (history turns, assistant replies, tool results, spec enums); synthetic audio of such allowed text.
> 2. Public-derived notes live only in `outputs/handoff/v22/C/analysis-public/`. Write `C/LEAK-GUARD.md` stating this and add `scripts/c_check_no_public_leak.py` (fails if new code/data/word lists contain `public_\d+` or any 6-gram that appears in a public transcript but not in `train.jsonl` or the tool specs). Run it before every hand-off; put `leak_check: "pass"` in every hand-off entry.
> 3. **No packaging**, no Docker, no LLM changes, no training of the shipping ASR, no edits to A/B state files, scripts, `datasets.json` or jobs, never start/stop/re-pin an A or B job.
> 4. **Disk:** Mac is shared and tight. Your new files ≤ 300 MB; no audio copies, no model downloads on the Mac (models run on Kaggle); delete temp files at the end of each step.
> 5. **Anti-loop:** each step has a timebox and a deliverable. At the end of the timebox write what you have, mark DONE (add "partial" if so) and move on. Do not try new ASR model families (B screened 5; W-PM won). Do not re-check the 45.98 leakage (done, clean).

---

## R. Resume (every start, every restart, after every autocompact)

1. First start only (already done earlier; skip what exists): create the worktree and `outputs/handoff/v22/C/`; save this file verbatim as `research/lifemate/codex-v23-C.md` (overwrite any older copy); create `C/C-NOW.md`; create `C2A.json` and `C2B.json` (`{"session":"C","updated":…,"gpu_requests":[],"questions":[]}`) if missing.
2. Every start: read this file → `C/C-NOW.md` → `B2C.json` and `A2C.json` (if they exist: `released_to_C`, answers) → `B2A.json` keys `asr_final`, `crossfit_transcripts_wpm` (read only) → your open claims (`session:"V23C"`).
3. C1–C6 are DONE (§3). Follow the **order in §7**; continue with the first step there without its marker. Never redo a step with its DONE file. Check `outputs/handoff/v22/synth/incoming/` at every 15-minute wake.
4. Exactly **one** schedule in this chat: every 15 minutes "read outputs/handoff/v22/C/C-NOW.md and research/lifemate/codex-v23-C.md §R, then continue". **No idle state:** if you are waiting on a GPU result, work on the next CPU step; if nothing is runnable, sleep ≤ 15 min and re-check.

---

## 0. Onboarding (facts; do not re-derive)

- Repo `/Users/bao/Documents/ChatGPT/zaic`. Raw data `/Users/bao/Downloads/train+public_test/`: `train/train.jsonl` (1,545 labelled samples with gold tool calls); `public_test/audio/<id>/`: `<id>.wav` = current turn, `<id>_u1.wav`, `_u2.wav`… = history turns (634 samples, 1,933 clips).
- **BEST public 45.98** = LLM C2-c1178 α1 + ASR **W-PM epoch 4** (PhoWhisper-medium full FT on 4,502 train clips). Same LLM + ASR2 (Qwen3-ASR-0.6B, decoder LoRA r8) = 35.50. ASR_DEV CER: ASR2 12.9 %, W-PM e4 6.63 %, W-PM e6 6.02 % (B is testing e6 on public tonight).
- Scoring: final app state must match exactly; one wrong digit, name or keyword usually zeroes the sample. **Count broken tool arguments, not CER.**
- Limits: total < 6B params with the LLM (conservative LLM count 4,411,424,256; W-PM 763,857,920; ASR2 782,426,112 → LLM + W-PM + ASR2 = 5.958B, fits by 42M; W-PL ≈ 1.54B cannot be combined with a second ASR). 30 s per sample on one A30 including ASR of ≈ 3.3 clips; T4 ≈ 2.5× slower (W-PM ≈ 1.9 s/sample on T4, ASR2 ≈ 3.3 s).
- Audio is clean (16 kHz mono, ≈ 5 s). Speech is fast, colloquial, regional (nghen, hổng, dùm, mô, ni), with foreign names and English words. 410/634 public samples use 11 apps not in train (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker): their vocabulary never appears in ASR train text.

**Files you use (read only):**
| What | Path (under `outputs/`) |
|---|---|
| ASR manifests (gold text) | `handoff/v22/asr-data/asr_dev.jsonl` (534), `asr_train.jsonl` (4,502), `clips.jsonl` (5,036) |
| W-PM e4 on ASR_DEV | `kaggle/v22b-asr-whisper-small-01/collected/asr-screen/W-PM/epoch-04-transcripts.jsonl` |
| W-PM e5/e6 on ASR_DEV | `kaggle/v22b-asr-wpm-continue-01/collected/asr-screen/W-PM/epoch-0{5,6}-transcripts.jsonl` |
| ASR2 on ASR_DEV | `kaggle/v181-a3-acoustic-screen-02/results/asr2/transcripts.jsonl` (check it covers the 534 clips) |
| ASR2 cross-fit, all 5,036 train clips (held-out per clip) | `handoff/v22/asr-crossfit-transcripts.jsonl` |
| W-PM cross-fit, all 5,036 (when B2A says READY) | `handoff/v22/asr-crossfit-wpm-transcripts.jsonl` |
| Public traces 45.98 (W-PM) | `kaggle/v22b-c1178-wpm-public-p{0,1}-01/collected/public.traces.jsonl` |
| Public traces 35.50 (ASR2) | `kaggle/v22a-c2-c1178-public-p{0,1}-01/collected/` |
| Reviewer's manual check of 45 public samples | `research/lifemate/kiem-chung-45.98.md` |
| ASR step of the inference pipeline | B's `scripts/v22_asr_*.py` and the public runner used by `v22b-c1178-wpm-public-p0-01` (how audio → text is called, decode settings) |

---

## 3. Steps C1–C6 (ASR error clusters, audio preprocessing, fixes): DONE — history, do not reopen
Gold 5,036 clips: W-PM CER 6.19 %, 134/779 arguments broken; ASR2 12.87 %, 254/779. W-PM e6 on ASR_DEV: CER 6.02 %, 8/66 broken (e4 6.63 %, 10/66). Oracle-of-two ceiling 134→100 broken. All preprocessing, snap, fusion and context candidates were **dropped** at the dev gate; no C inference flag is kept. The augmentation recipe (`scripts/c_train_augmentation.py`) was handed to B and is running there. Any future ASR change is adopted only by B, only if public ≥ best + 0.3 with the same LLM. Details: `C/C-FINAL.md`.

## 4. Hand-off files (the only channel to A and B; A and B read them every 15 minutes)
- `outputs/handoff/v22/C2B.json` (you write, B reads): `gpu_requests`, `asr_flags`, `dataset_proposals`, `questions`.
- `B2C.json` (B writes): `released_to_C`, answers, paths of finished runs.
- `C2A.json` (you write, A reads): LLM subset-rerun requests, `public_scores_to_log`. `A2C.json` (A writes): `released_to_C`, results.
- Every entry: timestamp + `leak_check`. If a request is urgent and unanswered after 30 min, ask the user in one `[C]` line to paste "đọc C2B.json" (or C2A) into that session.

## 5. Steps C7–C12 (synthetic-data support)

### C7. Build `lifemate-synth-pack-v1.zip` (TOP PRIORITY, start now, ≤ 60 min) → `C/DONE-C7`

Output folder `outputs/handoff/v22/synth/pack-v1/` → zip `outputs/handoff/v22/synth/lifemate-synth-pack-v1.zip` (target < 20 MB, no audio, no weights). Contents (the teammate prompt §1.4 refers to these names; if you must rename, `PACK-README.md` says so):

1. `PACK-README.md` (≤ 80 lines): what each file is, Python version, `pip install` lines, how to create an env for a sample and replay calls, how to compute the state hash, how to run the validator, the exact names of all files. Test every command in it in a **clean venv in a temp folder outside the repo** (that is what the teammate will have).
2. `tools/all_tools.json` and `tools/new_apps_tools.json`: full specs (name, description, parameters with types/enums/required) for all apps, and separately the 11 new apps (grocery, recipes, parking, public_transit, pantry, train_bus_tickets, ecommerce, event_tickets, stocks, translator, habit_tracker). Source: the kit's tool catalogs. Print the count of new-app tools (expected 34) into the README.
3. `kit/`: the official kit runtime (the kit has two copies, `train/zaic_tools/` and `public_test/zaic_tools/`; diff them first. If the 11 new apps' code exists only in the public_test copy, ship the train copy plus **only those app modules/registrations** from the public_test copy, and say so in the README) needed to run ToolEnv for **all** apps (`zaic_tools` package incl. the new apps' code, `validate.py`, `utils.canon`) **without any data directory**: no `public_test*`, no `*_environment/` of public, no audio, no `public_test.jsonl`. Strip test ids from docstrings only if trivial; otherwise leave the kit untouched (docstring examples are API usage, not data) and say so in the README.
4. `fixtures/`: the program-invented fixture builders used by `scripts/v19_program_tasks.py` (U2) for the 11 apps (and the old apps they combine with), as a small importable module + `fixtures/examples/<app>.json` (one invented initial state per new app) + `fixtures/demo_<app>.py` that builds the env, runs one read and one write, prints the state hash. Input policy line in the README: "catalog/code and program-invented fixtures only; no test examples".
5. `examples/train-30.jsonl`: 30 real **train** samples (old apps), chosen to cover: 0 calls (3), `sys.ask_missing_info` alone (3) and after reads (2), 1 call (4), 2–3 calls with read→write (6), conditions/exclusions (4), multi-item writes (3), history ≥ 3 turns with `tool_results` (5). Include their `environment` exactly as the trainer sees it. No sample from A152/H150/T100 is needed to be excluded (they are train), but prefer non-dev ids.
6. `examples/synth-format-5.jsonl` + `FORMAT.md`: the **exact row format lane A's trainer ingests** for program-generated tasks (the format of `outputs/handoff/v20/g2-accepted-assembly-04` rows, or whatever `v22_training.py` reads for `REPLAY`), with 5 real U2 rows for new apps. `FORMAT.md` maps the teammate prompt's §4 default schema (train schema + `environment` + `audio_text_asr` + `meta`) to that format; **write a converter `tools/convert_to_trainer.py`** that you will run at intake, so the teammate can keep the §4 schema if that is simpler. State which side converts.
7. `conventions.md` (CPU stats from train labels, ≤ 60 lines): per tool family (list/search/get/status → write), how often the reference reads before a write; when the id is already in history; how `sys.ask_missing_info` arguments look; how dates/times/currency appear in arguments; typical `installed_apps` size (min/median/max); share of samples with history and history length distribution.
8. `validate_synth.py` (C8) and a `--selftest` that passes on `examples/`.
9. `asr_confusions.json` + `apply_confusions.py`: B's W-PM cross-fit transcripts are **already READY** (`B2A.json → crossfit_transcripts_wpm`, 5,036 train clips, CER 6.19 %), so build C9 right after the rest of the pack. Ship pack v1 first if C9 would delay it more than 30 min; then C9 goes out as the v2 add-on.

**Leak check before zipping (all must be 0, write the numbers in the README):** files whose path contains `public`/`private` (except the kit's source code names); occurrences of `public_[0-9]` or `private_[0-9]` in non-code files; 8-word n-grams shared with the W-PM/ASR2 **public transcripts** that are not also in `train.jsonl` (comparison only, nothing from public is copied). Then sha256 of the zip.

Tell the user (one `[C]` message): path of the zip, size, sha256, and "gửi file zip này cùng file prompt `codex-teammate-synth-11apps.md` cho bạn; bạn giải nén vào `~/lifemate-synth/`". Also put `{pack_v1: {path, sha256, time}}` in `C2A.json`.

### C8. Validator `validate_synth.py` (inside C7's 60 min if possible; else right after) → part of `DONE-C7`
Input: a `.jsonl` in the teammate §4 schema (and the trainer format via `--format trainer`). Checks, each with a reject reason code: schema/fields; tool names exist in the spec and in `installed_apps`; argument names/types/enums/required/no extras; **ToolEnv replay** of history (stored `tool_results` must match) then label (no exception, no error result); stored `state_hash_final` equals the replay; write samples change state, ask/empty samples do not; minimality (no duplicate calls, every read result used later or condition-deciding, removing any write changes the state); leakage strings (`public_`, `private_`); exact-duplicate and near-duplicate text (normalised); sentence identical to a train sentence. Output: `PASS/FAIL`, per-reason counts, per-app/per-family table, and an `accepted.jsonl` of passing rows. Runs ≥ 50 samples/s on the Mac CPU (multiprocessing). Ship it in the pack.

### C9. Real ASR confusions (B1 is READY now; ≤ 45 min, inside pack v1 or as add-on) → `C/DONE-C9`
From B's W-PM cross-fit transcripts **on train clips** vs gold train text: aligned substitution/deletion/insertion statistics at syllable level → `asr_confusions.json` (top ~2,000 patterns with weights, split: tone/diacritic, consonant, numbers, names/English, deletions) + `apply_confusions.py` that turns a clean sentence into a realistic noisy one at a target CER (default sampled 5–12 %). Train data only. Zip as `lifemate-synth-pack-v2-addon.zip`; one `[C]` line to the user to forward it.

### C10. Intake of every teammate batch (continuous until Sun 08:00) → no marker; log `C/synth-intake.md`
The user drops batches into `outputs/handoff/v22/synth/incoming/` (or gives a private Kaggle dataset slug: download it with any team account's CLI, read-only). For each batch, within **30 minutes**:
1. sha256 vs the teammate's message/manifest; `validate_synth.py` → accepted rows.
2. Audit 20 random accepted rows by reading them (request ↔ calls ↔ state): ≥ 18/20 fully right. Otherwise write `synth/incoming/FEEDBACK-bNN.md` (reasons + 5 bad examples; **no test data**) and tell the user one line to forward it; deliver only the rows of passing families if a clear subset is good.
3. Convert to the trainer format (`convert_to_trainer.py`), split the noisy view into separate rows the way A's `NOISY_*` pools are built (clean row + noisy row, same label), hold out **100 rows** (stratified by app) as `SYNTH_HOLD` for A's probe, write `outputs/handoff/v22/synth/accepted/synth-bNN-accepted.jsonl` + `synth-hold.jsonl` + receipt (counts per app/family, sha256, leak check).
4. Write `C2A.json → synth_batches[]`: `{batch, path, rows, clean, noisy, hold_path, sha256, audit: "19/20", leak_check: "pass", time}` and one `[C]` line to the user.

### C11. While waiting for batches: analysis of the 60 empties and LLM error clusters (CPU, ≤ 2.5 h, analysis only) → `C/DONE-C11`
Input: B's public file `v23-c2-c1178-alpha1-wpm-e6-public.jsonl` (C2-c1178 α1 + **W-PM epoch 6**, 60 empty) and the 45.98 file (65 empty), with their W-PM transcripts. **Analysis only: nothing from public goes into training, the pack, the teammate, prompts, lexicons or rules; no labels are made.**
1. The 60 empties: overlap with the 65 of the 45.98 file (both / only e4 / only e6); per installed new app vs old apps only; transcript length; history length; whether the transcript looks complete; whether the request names something no installed tool can do (then empty may be right).
2. LLM error clusters on non-empty rows (no labels; use behaviour signals): ends with `sys.ask_missing_info` although the transcript has the slots; single read and stop (no write after a read); writes to an old app when a new app fits better; condition words in the transcript ("nếu", "trừ", "chỉ", "rẻ nhất", "còn") vs number of writes.
3. Output `C/c11-empties-and-llm-clusters.md`: tables with counts, and a section **"Generic behaviours the synthetic data should cover"** written only at the level of **app names, tool families and behaviour types** (e.g. "lookup→act on train_bus_tickets", "ask only when the date is missing"), **never** sentences, entity values, numbers or ids from public. If a section would need a public detail to be useful, leave it out.
4. Send A the summary through `C2A.json → notes` and the user one `[C]` message (≤ 8 lines). The user may forward the behaviour section to the teammate; that is why it must stay generic.

### C12. Stop
Stop new work **Sun 15/11 08:00** (after the last batch intake), update `C/C-FINAL.md` with a synth section (batches, accepted rows, audits, rejects), final `[C]` message. Do not start anything after that.

### Calendar for C7–C12 (VN; §7 wins where they differ)
| Time | Must be true |
|---|---|
| Fri 23:40 | pack v1 zip + sha256 sent to the user |
| Sat 00:30 | validator self-test passes in a clean venv; C11 started |
| Sat 00:30 | ASR confusions in pack v1 or add-on sent |
| each batch + 30 min | intake done, `C2A.json` updated |
| Sat 06:00 | C11 report sent |
| Sun 08:00 | C stops |

---
## 7. Order of work now (overrides the §5 order)

### Order
1. **C7 pack v1** (finish fast, ≤ 45 min; the teammate needs it). The C9 confusions may follow as the add-on.
2. **C13 (below): your own synthetic batch `c01` ≥ 1,000 accepted rows before Sat 06:30** for A's F4syn. Top priority after the pack.
3. **C10 intake**: check `outputs/handoff/v22/synth/incoming/` **every 15 minutes** (the one 15-minute schedule of §R); a teammate batch is validated within 30 minutes even while C13 runs.
4. C11 (empties analysis) only when C13 batch c01 is delivered.

### C13. C's own synthetic data (CPU) → markers `C/DONE-C13-c01`, `-c02`, …
**Do not start from zero:** extend the existing program generator `scripts/v19_program_tasks.py` (U2: fixtures + exact solvers for the 11 apps, already replayed on ToolEnv). What it lacks is natural speech and behaviour variety; add exactly that.
1. **Wording banks** (you write them, as data files in your worktree `work/c-synth/banks/<app>.yaml`): for each of the 34 new-app tools and each family, ≥ 20 natural spoken Vietnamese phrasings with slots (fillers "ờ, à, nha, nhé, giùm, dùm", regional words "hổng, nghen, mô, rứa", numbers as words and digits, relative dates). Do not copy train sentences.
2. **Families and shares** as in the teammate prompt §5.3 (`research/lifemate/codex-teammate-synth-11apps.md`) (single 20 %, lookup→act 20 %, conditions/exclusions 15 %, multi-item 8 %, date/time 8 %, history + corrections 12 %, mixed old+new 7 %, ask 6 %, empty 4 %), with contrast pairs (slot present vs missing → act vs `sys.ask_missing_info`; id known in history vs unknown → no read vs read). The calls always come from the solver, never from wording.
3. **ASR-noisy view** on ~40 % of rows from the real W-PM confusions (§5 C9, train clips only); label unchanged; clean and noisy as separate rows, like A's `NOISY_*` pools.
4. **Validate** with your own `validate_synth.py` (§5 C8): ToolEnv replay, args/enums, minimality, effect check, no `public_`/`private_`, dedupe against train, REPLAY (`outputs/handoff/v20/g2-accepted-assembly-04`) and earlier batches. Read 20 random accepted rows yourself: ≥ 18/20 fully right, else fix and regenerate.
5. **Throughput check after 10 minutes of generation:** project accepted rows/hour; if the projection does not reach 1,000 accepted by 06:30, cut the slow parts (fewer families in c01: single, lookup→act, conditions, ask/empty first) rather than miss the time.
6. **Deliver** exactly like an intake batch (§5 C10 step 3–4): `outputs/handoff/v22/synth/accepted/synth-c01-accepted.jsonl` in the trainer format + 100-row hold-out + receipt; `C2A.json → synth_batches[]` entry with `source: "C"`; one `[C]` line to the user (rows per app, clean/noisy, audit). Then continue: **c02 ≥ 2,000 more by Sat 13:00**, c03 by Sat 21:00 (A's wave 2 takes everything delivered by Sun 06:00), stop Sun 06:00.

**No overlap with the teammate:** ids `syn-c-c<NN>-<6 digits>`, random seeds from 1,000,000 up (teammate uses `syn-s1-…`, small seeds); C's banks are C's own. When a teammate batch arrives, dedupe it against all C batches (normalised text, and identical label + initial state) and keep the first delivered. Record `source` (`C` or `S1`) per row in the receipt so A can count each.

**Optional small LLM paraphraser on the Mac:** only a model **already on disk** (no download), one process, `nice -n 10`, rewriting wording only with locked slot strings (keep a rewrite only if every slot survives exactly). Measure for 10 minutes: if < 1,500 accepted rewrites/hour, or it slows the machine for A/B (their Kaggle pushes and CLI must stay responsive), stop it and stay with the banks.

### Limits
CPU only, ≤ 4 worker processes, `nice`; disk for C13 ≤ 3 GB (Mac floor 60 GiB free); no public/private test data anywhere (inputs = catalog/spec, kit runtime, program-invented fixtures, train examples); no solution build or packaging; never touch A/B jobs or accounts.

### Calendar (VN)
| Time | Must be true |
|---|---|
| Sat 00:45 | pack v1 sent to the user |
| Sat 01:30 | C13 pilot 300 rows validated, audit ≥ 18/20, throughput measured |
| **Sat 06:30** | **c01 ≥ 1,000 accepted rows in `C2A.json → synth_batches`** |
| Sat 13:00 | c02 delivered (cumulative ≥ 3,000 with any teammate rows) |
| Sun 06:00 | last batch; C stops at Sun 08:00 after intake |

---
## 6. Messages to the user (Vietnamese, ≤ 8 lines, prefix `[C]`)
Only at: pack sent, each synthetic batch delivered or intake verdict, the C11 report, a blocker, the end. Then keep working in the same turn.
