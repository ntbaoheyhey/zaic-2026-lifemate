# C synthetic delivery results

This ledger records new verified deliveries after the C40 resume. Earlier
batch evidence remains in `outputs/handoff/v22/C/synth-intake.md` and C2A.
Counts describe synthetic data checks, not model accuracy.

## C40 — 14 November 2026, 08:39 VN

- Delivered 1,525 trainer rows: 1,093 clean and 432 noisy; 100 separate holdout rows.
- Manual semantic audit: 20/20. Independent ToolEnv trainer replay, A row
  contracts, normalized text separation and source-parent separation passed.
- A reported `AS1_PASS` at 08:36 VN. `DONE-C13-c40` is recorded.
- File: `outputs/handoff/v22/synth/accepted/synth-c40-accepted.jsonl`.
- SHA256: `3f2cacb091a65f65982c72153f4fc40754ea4c27a4ef84230c9bf83940ec81db`.
- Evidence: `outputs/handoff/v22/C/c13-c40-delivery-verification.json`,
  `outputs/handoff/v22/synth/accepted/synth-c40-receipt.json`.
- Eligible cumulative C data: 92,920 rows after A-rejected batches and recorded
  semantic exclusions; 66,763 clean and 26,157 noisy, covering all 34 tools.
- CPU-only execution; no generator code changed for this batch. Completed
  intermediate files will be archived losslessly before the next batch to
  stay within C13's 3 GB storage limit.

## C41 — 14 November 2026

- Delivered 1,532 trainer rows: 1,097 clean and 435 noisy; 100 separate holdout rows.
- All 1,200 sources replayed successfully; three near duplicates were withheld.
  The manual audit of 20 random accepted sources passed 20/20, including the
  available noisy views, historical corrections and conditional reads.
- Independent replay of every delivered trainer and holdout row, A entry/row
  contracts, normalized text separation and source-parent separation passed.
- File: `outputs/handoff/v22/synth/accepted/synth-c41-accepted.jsonl`.
- SHA256: `1e0a0ab35fadde15f0e34e599dd13f1828e37c8da338c401c827c9290a922106`.
- Evidence: `outputs/handoff/v22/C/c13-c41-delivery-verification.json` and
  `outputs/handoff/v22/synth/accepted/synth-c41-receipt.json`.
- Eligible cumulative C data: 94,452 rows; 67,860 clean and 26,592 noisy,
  covering all 34 new-app tools. Counts exclude prior quality rejections.
- Thirty-two completed intermediate files were archived losslessly, saving
  126,598,351 bytes with decompressed SHA256 verification. Delivered artifacts
  and the accepted source files used for deduplication were preserved.
- C13 footprint after delivery: 2,815,143,583 bytes; Mac free space above
  264 GiB. No generator code changed; data validation and audit are the checks.

## C42 — 14 November 2026

- Delivered 1,533 trainer rows: 1,096 clean and 437 noisy; 100 separate holdout rows.
- Resumed 854 validated sources after expanding status-condition banks by 160
  authored phrasings. All 1,120 status/wording cases preserved solver labels,
  history reuse and state effects. No generator code changed.
- All 1,200 generated sources replayed; intake excluded three near duplicates
  and one leak-guard match. The 20-source manual audit passed 20/20, including
  all eight available noisy views. Status-condition examples were also read.
- Independent replay of every delivered trainer/holdout row, A entry and row
  contracts, normalized text separation and parent separation passed.
- File: `outputs/handoff/v22/synth/accepted/synth-c42-accepted.jsonl`.
- SHA256: `30c1ad8c005d201dac72edfea4b276835407e9de290295871671b3e4a2912cf1`.
- Evidence: `outputs/handoff/v22/C/c13-c42-delivery-verification.json`,
  `outputs/handoff/v22/C/c13-c42-status-bank-validation.json`, and the receipt.
- Eligible cumulative C data: 95,985 rows, with 68,956 clean and 27,029 noisy;
  all 34 tools covered. Previous quality exclusions remain in force.
- C13 footprint including all C2A bytes conservatively: 2,895,805,846 bytes
  before archival. Generation stayed on CPU at nice 10, with two validators.

## Source archival — 14 November 2026, 09:12 VN

- Generation and intake now read either plain or gzip-compressed source files.
  Deduplication pins hash the decompressed bytes under the original logical
  filename. Two representations of the same source fail closed.
- Archived 41 completed source files losslessly, saving 254,318,819 bytes.
  All 76,268 source rows and logical file hashes match the migration receipt.
  The 82 delivered trainer/holdout artifacts retain their original hashes.
- Targeted generator, resume, intake and delivery-guard tests: 41 passed;
  targeted Ruff and the code leakage comparison passed.
- Conservative C13 footprint is 2,619,680,762 bytes, including all C2A bytes
  but excluding A-owned intake copies. Mac free space exceeds 264 GiB.
- Evidence: `outputs/handoff/v22/C/c13-source-archive-migration.json` and
  `outputs/handoff/v22/C/c13-source-archive-reverification.json`.
- C43 resumes its retained checkpoint with the authored portfolio wording
  expansion. No A/B artifacts, jobs, accounts or solution files changed.

## C43 — 14 November 2026, 09:16 VN

- Delivered 1,538 trainer rows: 1,091 clean and 447 noisy; 100 separate holdout
  rows. Generation resumed 720 existing sources and replayed all 1,200.
- The nine source-family quotas were preserved. The batch adds 37 combined
  total-budget cases and 16 trip/booking joins, including conditional no-ops
  and history-grounded cancellations. Portfolio wording gained 20 phrasings.
- Intake withheld eight prior near duplicates and one leakage-comparison
  match. All 20 randomly selected sources passed manual semantic review,
  including their six available noisy views. Four focused examples were
  additionally inspected without changing the random audit denominator.
- Independent ToolEnv replay and A entry/row contracts passed for all 1,638
  delivered rows; normalized text and parent separation also passed.
- File: `outputs/handoff/v22/synth/accepted/synth-c43-accepted.jsonl`.
- SHA256: `ce33d97df23cc0b25182be536c0ea2afda5e429db383439024bcd2ecb28439f6`.
- Evidence: `outputs/handoff/v22/C/c13-c43-delivery-verification.json`,
  `outputs/handoff/v22/C/c13-c43-corpus-coverage.json`, and the batch receipt.
- Eligible cumulative C data: 97,523 rows, with 70,047 clean and 27,476 noisy;
  all 34 new-app tools covered. Previous quality exclusions remain in force.

## C44 — 14 November 2026, 09:26 VN

- Delivered 1,537 trainer rows: 1,095 clean and 442 noisy, plus 100 separate
  holdout rows. All 1,200 generated sources replayed; generation took 82.12 s.
- Preserved all nine family quotas and balanced primary apps to 100–122
  accepted sources each. Added 42 joint budget/availability conditions,
  10 total-budget cases and 16 observed trip/booking joins.
- Intake removed four prior near duplicates and one strict leak-comparison
  match. Manual random audit passed 20/20, including 12 noisy views. Six
  focused budget/join examples were also inspected; the audit denominator
  remains 20.
- Independent ToolEnv replay, A entry/row contracts, text uniqueness and
  parent split separation passed on all 1,637 delivered rows.
- File: `outputs/handoff/v22/synth/accepted/synth-c44-accepted.jsonl`.
- SHA256: `007ace18858d31721f3c093184105b369c00704621eca295ce731476d49ea13a`.
- Evidence: `outputs/handoff/v22/C/c13-c44-delivery-verification.json`,
  `outputs/handoff/v22/C/c13-c44-corpus-coverage.json`, and the batch receipt.
- Eligible cumulative C data: 99,060 rows, including
  71,142 clean and 27,918 noisy; previous quality exclusions retained.

## C45 — 14 November 2026, 09:36 VN

- Delivered 1,542 trainer rows: 1,098 clean and 444 noisy, plus 100 separate
  holdout rows. Added 40 translator phrasings and retained all nine families.
- Intake accepted 1,198 of 1,200 sources; random manual audit passed 20/20.
- Independent replay, A entry/row contracts, normalized-text uniqueness and
  parent split separation passed for all 1,642 delivered rows.
- File: `outputs/handoff/v22/synth/accepted/synth-c45-accepted.jsonl`.
- SHA256: `6fec888a443b65caebb3088fda7f6a7ae16916194245896f76c8f579a9fbeb78`.
- Evidence: `outputs/handoff/v22/C/c13-c45-delivery-verification.json` and
  `outputs/handoff/v22/C/c13-c45-corpus-coverage.json`.
- Eligible cumulative C data: 100,602 rows; prior exclusions retained.

## C46 — 14 November 2026, 10:06 VN

- Delivered 1,537 trainer rows: 1,098 clean and 439 noisy, plus 100 separate
  holdout rows. All 1,200 sources replayed; intake removed two prior near
  duplicates. Random manual audit passed 20/20 after repairing 24 noisy views.
- Added parking closure contrasts: unknown ID needs lookup, an ID observed
  in history allows direct closure, and an already ended session needs no
  repeated action. Fixtures preserve unrelated active and ended sessions.
- Protected scope nouns in noise generation; calls and state remain solver
  outputs. The labels, environments and histories were unchanged by repair.
- Independent ToolEnv replay, A entry/row contracts, text uniqueness and
  parent split separation passed for all 1,637 delivered rows.
- File: `outputs/handoff/v22/synth/accepted/synth-c46-accepted.jsonl`.
- SHA256: `491e2853612b5c7f5a090f0d88feee5dcefc4ca328252ab2098731b1c06737a3`.
- Evidence: `outputs/handoff/v22/C/c13-c46-delivery-verification.json` and
  `outputs/handoff/v22/C/c13-c46-corpus-coverage.json`.
- Eligible cumulative C data at delivery: 102,139 rows; prior exclusions
  retained. Historical scope-noun review follows as a separate quality check.
- Validation: 36 targeted tests passed; changed-file Ruff passed. No solution
  build, packaging, GPU job or A/B artifact changed.

## C46 scope-noun follow-up — 14 November 2026, 10:12 VN

- Scanned 28,801 eligible noisy views for changes to four scope nouns.
  The 943 flags are diagnostic candidates, not an estimated semantic error rate.
- Read all 20 changed occurrences of the noun/operator `loại`, plus 16
  stratified scope-noun examples. Three noisy views lose an exclusion operator;
  their IDs were added to future-preparation exclusions. Clean parents and
  immutable trainer files remain unchanged, as do already launched snapshots.
- Eligible cumulative C data becomes 102,136 rows. Evidence:
  `outputs/handoff/v22/C/c13-scope-noun-exclusions.json` and
  `outputs/handoff/v22/C/c13-scope-review-corpus-coverage.json`.
- Archived completed C43–C46 intermediates losslessly, saving 87,036,501 bytes.
  Logical source pins, all trainer pins and all holdout pins remained identical.
  C-owned footprint after archival: 2,793,786,915 bytes; A-owned intake excluded.

## C47 — 14 November 2026

- Delivered 1,530 trainer rows: 1,095 clean and 435 noisy; 100 separate holdout rows. All 1,200 generated sources replayed. Intake withheld two prior near duplicates and two strict leakage-comparison matches.
- Manual random audit: 19/20. One translation source was removed because its noisy request verb became ambiguous. A targeted scan found no further instance of that ambiguity in this batch. Eight additional portfolio cases were read without changing the random audit denominator.
- Added 120 authored portfolio/history phrasings. Fifty-six accepted sources derive sale quantities from current or historical holdings, including summing fragmented positions and no order for an absent or zero position. Other symbols and holdings stay unchanged. All nine source-family quotas were retained.
- Generation resumed 1,098 sources after a near-duplicate wording exhaustion; no duplicate threshold was lowered. Targeted replay/generator/resume/text-index tests: 32 passed; Ruff passed.
- Independent trainer/holdout ToolEnv replay, A entry and row contracts, and normalized-text/source-parent separation passed for all 1,630 delivered rows.
- File: `outputs/handoff/v22/synth/accepted/synth-c47-accepted.jsonl`.
- SHA256: `ea40b9f28df526b675e923eadfb535f266ab226d4d58c9f3549d4e3d280de584`.
- Evidence: `outputs/handoff/v22/C/c13-c47-delivery-verification.json`, `outputs/handoff/v22/C/c13-c47-corpus-coverage.json` and the batch receipt. Eligible cumulative C rows: 103,666 after earlier exclusions.
- The unchanged strict scanner passed the added code, new module/test and authored bank. The separate full shared-file scan remains FAIL for pre-existing generic train/spec words already present at the baseline; no detector was weakened. Exact scope and both hashes are recorded in `c13-c47-code-scan-scope.json`. Every delivered row separately passed intake leakage checks.
