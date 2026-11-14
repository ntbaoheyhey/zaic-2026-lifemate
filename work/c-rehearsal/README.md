# Lane C release rehearsal

Run from the existing lane C worktree. Point `LIFEMATE_DATA_ROOT` at the original train kit. The `outputs` symlink must resolve to the shared output directory. No models are downloaded or loaded and no Docker image/context is built.

```sh
bash work/c-rehearsal/rehearse.sh \
  --context outputs/release/v24-solution1/context \
  --directory outputs/handoff/v22/C/rehearsal-runs/s1-frozen-NEW
```

Use a new output directory each time. Repeat `--case` to run only affected cases. Fixtures use the train schema/runtime and invented task values. The 10-sample image fixture prepared by `prepare_tar_root.py` is separate and must not be added to an image.

If B freezes a `source-only` manifest before model collection, pass
`--stub-asr-kind whisper` for the agreed Whisper stack. This explicitly supplies
only the stub constructor's missing ASR-kind field in memory. The original
manifest is structurally verified, hashed and never edited; missing metadata in
a sealed manifest or an ASR-kind conflict is rejected. Receipts distinguish this
source check from a sealed-model or image qualification.

For B's explicitly requested pre-freeze source check, add `--source outputs/../.worktrees/ship` and use the old v22 context for settings. The source override reads B's worktree without changing it. It bypasses the sealed-source identity check, records source hashes, and cannot qualify a frozen context. Notebook import paths are rebound to the same source in memory.

The real entrypoint, WAV reader, controller, ToolEnv, watchdog and durable writer execute. Stub acoustic feature extraction and model generation keep the run CPU-only. Context tests use reversible, controlled tokens with the actual release overflow reducer; they do not establish real tokenizer behavior or model quality. The script uses `nice -n 10`; it runs one case at a time with one model worker and single-threaded numerical libraries.

The writer scaling probe counts UTF-8 JSON serialization bytes for both atomic rewrites and direct appends, excluding newline bytes. Memory and throughput assertions remain separate: linear appends can still retain growing memory. The end-to-end RSS includes rehearsal instrumentation and does not identify individual production allocations.

Add `--tokenizer <existing-local-tokenizer-directory>` for the `history-none`, `catalog-new`, `context-overflow` and `catalog-large` probes to use actual native rendering and tokenization. Loading is local-only; model generation stays scripted and no model weights are opened. Each receipt pins the tokenizer files. This is a tokenizer-specific CPU check; equivalence to the eventual image tokenizer requires matching its hashes. The history overflow fixture uses 4,000 invented words per historical result so it exceeds the real tokenizer budget as well as the controlled budget. The earlier 1,500-word fixture was below the real tokenizer limit and its native run is a harness failure, not a release defect.

Local tokenizer checks require complete, parseable tokenizer.json and tokenizer_config.json files and a nonempty vocabulary. Metadata-only exports are rejected before starting any case: some library versions otherwise create an empty tokenizer and report misleading context results. Match the files to B's exported hashes before claiming an exact-export check.

Results and observations stay under the lane C handoff directory. A nonzero exit indicates at least one failed assertion. Keep original failed receipts, distinguish harness failures from product failures, and send confirmed product defects through `C2B.json` after a passing `c_check_no_public_leak.py` scan. Do not mark C21 complete until the frozen-source pass. Timeouts use the full production watchdog; the separate `hook_check.py` is only a one-second wiring check.

The SIGKILL case writes `interrupt-source.json` before inference and compares its
critical source hashes and release-manifest hash with a parent rehash after the
worker is killed. Missing evidence or changed, added or deleted critical source
files fail the case. The receipt preserves whether the source was structurally
verified or a live override; a live override cannot qualify the frozen source.
An imported-module inventory cannot be recovered after SIGKILL and is not claimed.

Support checks:

```sh
C_REHEARSAL_CONTEXT=outputs/release/v22-solution1/context \
C_REHEARSAL_SOURCE=outputs/../.worktrees/ship \
  "$C_REHEARSAL_PYTHON" -m unittest discover -s work/c-rehearsal -p 'test_*.py'
```

Set `C_REHEARSAL_PYTHON` to an existing CPU Python environment with Torch and Transformers. The launcher otherwise locates the existing ASR environment relative to the shared output root. Public comparisons use `public_diff.py` and write only into `C/analysis-public`; their inputs never supply rehearsal fixtures or training examples.

For the four v25 tool-card groups, run the independent function harness against D's source, then B's integrated source. Both paths must be supplied explicitly; neither tree is modified:

```sh
nice -n 10 "$C_REHEARSAL_PYTHON" work/c-rehearsal/tool_cards_check.py \
  --source "$CARD_SOURCE" --tokenizer "$LOCAL_TOKENIZER" \
  --directory outputs/handoff/v22/C/tool-cards-rehearsal/NEW
```

The receipt records source/tokenizer hashes, missing-file and option-off behavior, schema fallback (including nested changes), unknown tools, and native-tokenizer overflow. The overflow assertion preserves every organiser schema and every message, and checks that the largest cards disappear first. Function tests do not establish end-to-end model or Docker behavior; repeat the release entrypoint checks after B integrates the hook.

For D's public files, take the explicit no-cards twin from `PUBLIC.md` and pass both `--no-cards-twin` and `--no-cards-twin-sha256` to `public_diff.py`, alongside `--best`. Its `no_cards_twin` comparison includes the same new-app/old-app split as the BEST comparison. Keep all results in `C/analysis-public`. Missing twin metadata is a handoff question for D, not a reason to guess a baseline.

Hard-example staging does not publish data. After the original-label validator, manual audit and strict scan have passed, call `hard_examples.publish_handoff(root, entry, leak_receipt)` to write exactly the same entry to `C2A.json` and `C2D.json`. It checks pack hash, row count, deadline and exact scanner coverage, preserves unrelated bus fields, and can safely complete an interrupted pair by repeating the call. Do not publish after the deadline.

The C26 review procedure is in `v25-review.md`. A rehearsal result or a scanner pass alone never substitutes for a cards/data review verdict.

For the pinned D cards-v1 request, `card_review.py` independently matches all
schemas, recomputes the supplied train and invented-fixture evidence, rebuilds
the exact card bytes, and records 20 invented-state checks. Its read audit blocks
test content and quarantined analysis. Run the unchanged strict leak scanner
separately and complete the manual 20-card review before publishing a verdict.
An artifact pass does not silently clear a failed authoring-source scan.

For card-rendered training pools, `card_pool_review.py` checks every pinned
parent/candidate pair with a local tokenizer. It preserves all text outside the
tool block, independently recomputes card selection and description changes,
and verifies target tokens, their exact shifted positions, spans and ancestry.
It also verifies that the decoded files used by the strict scanner equal the
actual training token IDs. Supply the repository, pack, report hash, cards,
decoded-file directory, local tokenizer and a fresh output directory explicitly.
Its PASS establishes card-only changes, not a leak verdict. Keep strict scanner
failures visible and separately investigate original-source provenance; never
filter rows or alter text using public overlap results. Complete the manual
20-row review before publishing the C26 verdict.

The tar inspector also scans extensionless UTF-8 text and link destinations,
without following links. Binary files are streamed and hashed. Synthetic tar
tests cover these cases and preserve count-only reporting of suspected secrets.
Layer overlays use a path tree so adding files does not repeatedly scan the
entire image inventory. Whiteouts still remove only older-layer content; deleted
bytes remain in the separate all-layer scan for secrets, data and extra weights.

Required paths and weight pins are resolved against the image metadata, including
B's `/code` symlink to `/opt/lifemate`. Absolute links are rooted in the image;
relative links, cycles, missing targets and deleted targets are handled without
opening host files. Regular-file hardlinks retain the bytes present when created,
even when a later layer overwrites or removes their original name. Required-path
and weight reports retain their resolved archive paths. All-layer weight checks
still flag old or extra payloads; resolving an alias does not clear them.

`resource_membership.py` verifies a local upload inventory against the staged
dataset files, sealed notebook pins and executed input provenance. It expands
selected assets only in memory and exports hashes and counts. Its success does
not supply a remote version number, clear source provenance, or approve training.
Keep unresolved versions explicit in the dossier.

The merge-stage descriptor is stored byte-for-byte as `Dockerfile.txt` because
B's frozen reproduction validator accepts source suffixes. The stage records
the original name mapping and instructs the reproducer to copy it back to
`Dockerfile` before the original merge command. Original source pins remain in
the verification receipt. This adaptation does not clear missing source,
resource versions, provenance or any release qualification.

For a pinned residual mining run, `hard_examples.py` additionally accepts
`--residual-manifest`, `--residual-manifest-sha256`, `--previous-outcomes` and
`--previous-outcomes-sha256`. All four are required together. The residual source
set must equal the original unobserved set and every previous outcome must remain
unchanged. A changed job is accepted only for those explicitly registered sources.

`r_task_review.py` reconstructs sampling inputs from their pinned train or
invented sources and replays synthetic labels independently. Corrected noisy
inputs must match every accepted user turn exactly. A legacy clean row declared
noisy is retained only as a diagnosed quality failure; mixed or unattributed
speech is rejected. Preserve old versions and compare the corrected manifest,
labels, initial states and original quality exclusions before a new C26 verdict.
This checks sampling inputs, not later sampled trajectories or RFT targets.

For v25.1 C22, refresh every 15-minute wake, within 20 minutes of a new complete
file, and at Sunday 07:15/10:15 and Monday 00:00/06:45 VN. Set `C22_BEST` to the
current explicitly scored BEST file; retain the file hashes and score evidence.
Run from this worktree with `LIFEMATE_DATA_ROOT` pointing at the original kit:

```sh
nice -n 10 .venv/bin/python work/c-rehearsal/refresh_public_diffs.py \
  --data-root "$LIFEMATE_DATA_ROOT" --best "$C22_BEST" \
  --public-transcripts \
  outputs/kaggle/v22b-c1178-wpm-public-p0-01/collected/public.traces.jsonl \
  outputs/kaggle/v22b-c1178-wpm-public-p1-01/collected/public.traces.jsonl \
  --publish
```

The command validates each local public file with the official kit, computes
the complete symmetric `C2A.public_pairwise[sha256][sha256]` identity matrix,
and stores its timestamp, source pins, aliases and score-status evidence in
`public_pairwise_meta`. This is a superset including historical unscored files;
A still owns eligibility and upload selection. It never derives score status
from membership in an older comparison list. Pending scores and adoption
thresholds are not scores. Raw sample data never leaves analysis quarantine.

Each `public_diffs` entry has scored/unscored comparisons, `near_duplicate_of`
at inclusive 97%/80% reference thresholds, and all nine BEST-to-candidate
transitions overall and by `new_apps`/`old_apps_only`. Empty means no calls;
ask means the final call is `sys.ask_missing_info`; act means other nonempty
calls. Prior parent, twin and timing evidence is preserved. For a newly arrived
file, first use `public_diff.py` with its documented parent/twin/traces when
available; do not guess a parent or interpret the matrix as a quality score.

Every refresh stages the aggregate bus, runs the unchanged strict leak checker
over its exact bytes and the comparator code/tests, rechecks the input pins,
then replaces only the C-owned bus under its lock. Concurrent bus edits abort
publication. Snapshots and the chronological report remain in
`C/analysis-public`; the scan receipt stays in C. Without `--publish`, the
command only stages and scans. Preserve failed receipts, and inspect excluded
files instead of silently calling an incomplete inventory current.

For a causal check of next-step admission, run `step_admission.py` with the frozen
`--context`, original train `--kit-root` and a fresh `--directory`. It uses the
real controller and ToolEnv with invented notes and a local controlled clock.
Two cases reach the same state at 19 seconds, with 8 seconds remaining, but differ
in the duration of the previous step. The checks establish whether the estimate
can discard a valid action taking 0.5 seconds; they also cover cold-prefill compensation,
a generation that reaches the soft deadline and a fresh sample. All supported
controller options come from the pinned release. The logical hard limit of 30
seconds and soft limit of 27 seconds remain unchanged; this is not a watchdog, model,
latency, GPU or image qualification. Source and imported-module hashes are
verified before and after execution. Preserve failed harness receipts separately.
For a corrected frozen context, add `--expect-fixed`: the same invented cases
must now retain the third action after the long previous reply, while an
overlong generation still stops at 27 seconds with its executed calls intact.
Run affected real-watchdog cases separately; the controlled clock does not test
process termination or elapsed wall time. Keep the original diagnosis receipts.
