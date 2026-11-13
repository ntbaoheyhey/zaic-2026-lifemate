# v23.2-C: teammate synthetic-data pack, validator, intake, and analysis of the empties (lane C, CPU)

Reviewer note, Fri 13/11/2026 22:40 VN. The user pastes this into lane C (after `codex-v23-C.md`; C's ASR part C1–C6 is done and stopped correctly per `C/C-FINAL.md`, nothing there is reopened; this file **restarts C** with new CPU work). Save it as `research/lifemate/codex-v23.2-C.md`, one line in `outputs/handoff/v22/C/C-NOW.md`: "v23.2-C active (synth pack + intake + empties)". Work in your existing C worktree. Messages to the user: Vietnamese, ≤ 8 lines, numbers first, prefix `[C]`.

**Why:** a teammate will generate natural Vietnamese training samples for the 11 public-only apps on **another machine with another Codex** (prompt `codex-teammate-synth-11apps.md`, which the user sends to the teammate; you do not need it, the file names below match it). That Codex has nothing but what **you** pack. Lane A trains on the result (arm F4syn). You are the bridge: pack → validator → intake → hand to A.

Rules unchanged: CPU only, **no public/private test data in anything you send or in any training input**, no packaging of the solution, never touch A/B jobs or accounts.

---

## C7. Build `lifemate-synth-pack-v1.zip` (TOP PRIORITY, start now, ≤ 60 min) → `C/DONE-C7`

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

## C8. Validator `validate_synth.py` (inside C7's 60 min if possible; else right after) → part of `DONE-C7`
Input: a `.jsonl` in the teammate §4 schema (and the trainer format via `--format trainer`). Checks, each with a reject reason code: schema/fields; tool names exist in the spec and in `installed_apps`; argument names/types/enums/required/no extras; **ToolEnv replay** of history (stored `tool_results` must match) then label (no exception, no error result); stored `state_hash_final` equals the replay; write samples change state, ask/empty samples do not; minimality (no duplicate calls, every read result used later or condition-deciding, removing any write changes the state); leakage strings (`public_`, `private_`); exact-duplicate and near-duplicate text (normalised); sentence identical to a train sentence. Output: `PASS/FAIL`, per-reason counts, per-app/per-family table, and an `accepted.jsonl` of passing rows. Runs ≥ 50 samples/s on the Mac CPU (multiprocessing). Ship it in the pack.

## C9. Real ASR confusions (B1 is READY now; ≤ 45 min, inside pack v1 or as add-on) → `C/DONE-C9`
From B's W-PM cross-fit transcripts **on train clips** vs gold train text: aligned substitution/deletion/insertion statistics at syllable level → `asr_confusions.json` (top ~2,000 patterns with weights, split: tone/diacritic, consonant, numbers, names/English, deletions) + `apply_confusions.py` that turns a clean sentence into a realistic noisy one at a target CER (default sampled 5–12 %). Train data only. Zip as `lifemate-synth-pack-v2-addon.zip`; one `[C]` line to the user to forward it.

## C10. Intake of every teammate batch (continuous until Sun 08:00) → no marker; log `C/synth-intake.md`
The user drops batches into `outputs/handoff/v22/synth/incoming/` (or gives a private Kaggle dataset slug: download it with any team account's CLI, read-only). For each batch, within **30 minutes**:
1. sha256 vs the teammate's message/manifest; `validate_synth.py` → accepted rows.
2. Audit 20 random accepted rows by reading them (request ↔ calls ↔ state): ≥ 18/20 fully right. Otherwise write `synth/incoming/FEEDBACK-bNN.md` (reasons + 5 bad examples; **no test data**) and tell the user one line to forward it; deliver only the rows of passing families if a clear subset is good.
3. Convert to the trainer format (`convert_to_trainer.py`), split the noisy view into separate rows the way A's `NOISY_*` pools are built (clean row + noisy row, same label), hold out **100 rows** (stratified by app) as `SYNTH_HOLD` for A's probe, write `outputs/handoff/v22/synth/accepted/synth-bNN-accepted.jsonl` + `synth-hold.jsonl` + receipt (counts per app/family, sha256, leak check).
4. Write `C2A.json → synth_batches[]`: `{batch, path, rows, clean, noisy, hold_path, sha256, audit: "19/20", leak_check: "pass", time}` and one `[C]` line to the user.

## C11. While waiting for batches: analysis of the 60 empties and LLM error clusters (CPU, ≤ 2.5 h, analysis only) → `C/DONE-C11`
Input: B's public file `v23-c2-c1178-alpha1-wpm-e6-public.jsonl` (C2-c1178 α1 + **W-PM epoch 6**, 60 empty) and the 45.98 file (65 empty), with their W-PM transcripts. **Analysis only: nothing from public goes into training, the pack, the teammate, prompts, lexicons or rules; no labels are made.**
1. The 60 empties: overlap with the 65 of the 45.98 file (both / only e4 / only e6); per installed new app vs old apps only; transcript length; history length; whether the transcript looks complete; whether the request names something no installed tool can do (then empty may be right).
2. LLM error clusters on non-empty rows (no labels; use behaviour signals): ends with `sys.ask_missing_info` although the transcript has the slots; single read and stop (no write after a read); writes to an old app when a new app fits better; condition words in the transcript ("nếu", "trừ", "chỉ", "rẻ nhất", "còn") vs number of writes.
3. Output `C/c11-empties-and-llm-clusters.md`: tables with counts, and a section **"Generic behaviours the synthetic data should cover"** written only at the level of **app names, tool families and behaviour types** (e.g. "lookup→act on train_bus_tickets", "ask only when the date is missing"), **never** sentences, entity values, numbers or ids from public. If a section would need a public detail to be useful, leave it out.
4. Send A the summary through `C2A.json → notes` and the user one `[C]` message (≤ 8 lines). The user may forward the behaviour section to the teammate; that is why it must stay generic.

## C12. Stop
Stop new work **Sun 15/11 08:00** (after the last batch intake), update `C/C-FINAL.md` with a synth section (batches, accepted rows, audits, rejects), final `[C]` message. Do not start anything after that.

## Calendar (VN)
| Time | Must be true |
|---|---|
| Fri 23:40 | pack v1 zip + sha256 sent to the user |
| Sat 00:30 | validator self-test passes in a clean venv; C11 started |
| Sat 00:30 | ASR confusions in pack v1 or add-on sent |
| each batch + 30 min | intake done, `C2A.json` updated |
| Sat 06:00 | C11 report sent |
| Sun 08:00 | C stops |
