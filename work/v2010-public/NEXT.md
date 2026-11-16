# Conditional I15 public handoff

Do not prepare public inputs or launch while I15 is pending or failed.

After scripts/v2010_i15.py yields the actual I15_PASS report, retain it in RESULTS/FINDINGS/BOARD/NOW first. It does not authorize G3.

1. Freeze the measured evaluation source with scripts/v208_prepare_public.freeze_source using kaggle/jobs/v20-i15-heldout-01/plan.local.json. Never reuse the old F1 public snapshot.
2. Use scripts/v208_public.prepare_reference with the collected I15 g1-spec and actual I15 report. Require diagnostic I15-I13, complete H150/A152, the exact checkpoint and no training pass.
3. Register one public candidate (two ordinal shards, one eventual submission) in BOARD. Use v208_prepare_public.prepare for v20-i15-public-01-s0 and s1; fixed317 samples each, at most4h per shard. Choose the cap from measured I15 audio time before preparation. Never tune by ID.
4. The actual sealed-plan preflight must verify every source/spec/reference/archive hash, exact notebook bootstrap and isolated imports before setting cpu-preflight.passed. Set local preflight worker_file to public-worker.py. No model allocation is needed for this CPU check.
5. write NOW before launching; launch-i15.py acc12 v20-i15-public-01-s0 and then acc14 v20-i15-public-01-s1. This is a prepared operational helper, not an already-validated live launch. It refuses a missing/nonpassing I15 verdict before authentication, then reuses private-source reads, one-account claims, live quota/inventory and group Editor verification. If source access fails, diagnose it without repeating any push.
6. Preserve launch receipts, then collect only light public files. Use existing actual-shard union/validation helpers; no missing-row fill or sample retry. The user uploads the final file. BEST stays unchanged until the public/promotion rule is met.

For a guarded S/I18 model, use scripts/v2010_epoch_public.prepare instead of the I15 diagnostic path. No public files or datasets have been prepared by this handoff.
