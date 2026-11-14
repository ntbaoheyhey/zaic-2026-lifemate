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
