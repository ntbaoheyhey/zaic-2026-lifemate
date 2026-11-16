# User-requested disk cleanup — 15 November 2026

Completed: 2026-11-15T12:10:18.842632+07:00.

- Reclaimed **12.920 GiB** measured immediately around cleanup.
- Free space: **102.608 → 115.529 GiB** during cleanup; **115.277 GiB** at final verification.
- Converted **583** verified duplicate files (**12.957 GiB** of logical copies) to APFS copy-on-write clones.
- All file paths, file contents, modification times, permissions and extended attributes were preserved. The copies remain independently writable.
- No source file, dataset, model, checkpoint, submission archive, virtual environment, Git metadata or worktree was deleted.
- No Docker images, containers or volumes were modified; Docker was not running. No files outside this repository were modified by cleanup.

## Verification

- All **583** changed files matched their recorded SHA256 after cleanup; all recovery sources remain present.
- All **304** protected large files retained their size, modification time and inode.
- BEST metadata and both canonical ASR2 weight hashes matched the baseline.
- Git status and tracked diffs were unchanged in all **7** checkouts.
- The identical full unittest command ran before and after: **2,131 tests; 9 existing errors; 41 skips**, with exactly the same failing test identifiers and no new errors.
- The suite is not fully green: the existing default environment lacks optional Torch/PEFT/Accelerate dependencies, and mock imports surface those errors. An alternate existing environment also showed one pre-existing CPU-offload gradient assertion failure in 35 targeted tests. Cleanup did not change code or dependencies.

## Evidence and recovery

- `clone-actions.jsonl`: exact paths, retained source, bytes and SHA256 for every clone.
- `clone-summary.json`, `verification.json`, `test-comparison.json`: measurements and checks.
- `tests-before-corrected.log`, `tests-after.log`: complete before/after test logs.
- No deleted artifact needs restoration. Each file still exists with the same bytes; the action log also identifies its retained identical source.
- Shared cleanup ledger: `outputs/cleanup/ledger.jsonl`.

The cleanup lock is released at closeout. Active jobs, schedules and shared research state remain unchanged.
