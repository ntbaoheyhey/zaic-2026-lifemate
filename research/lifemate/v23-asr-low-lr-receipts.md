# Low-LR continuation receipt validation

The low-LR collector now checks the launched source, manifest and parent
checkpoint against collected provenance before accepting a result. Both input
receipts must attest verification of the original 4,502 training clips and 534
development clips. The development panel is in-sample for this experiment.

The checkpoint must retain model and training-state hashes, the registered
Adafactor schedule, and consistent epoch, cursor, successful-update and skipped
update counters. A clean budget stop is resumable. Completion additionally
requires the sixth epoch boundary and a matching completion receipt. A result
cannot refer to a different resume hash or relabel a partial checkpoint as done.

These checks run on collected metadata. Model tensors stay remote; the existing
remote resume path verifies every saved tensor hash before restoring the
optimizer, scheduler, scaler, sample order and RNG state. All ten training-source
hashes match the running pilot; the collector does not alter its training code.

Validation: 14 W-PL stage, pilot and receipt unit tests pass, including stale
completion markers, missing optimizer state, incorrect data counts, inconsistent
cursors and mismatched result hashes. Ruff passes for the new module and tests.
Pilot acceptance and any later public adoption still require their registered
measurements; passing receipt validation alone is not a quality result.
