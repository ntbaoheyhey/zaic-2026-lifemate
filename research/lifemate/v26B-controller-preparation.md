# Provisional controller and config integration

D's initial controller change at `453ae9f1f3cafd4485cefbbfa2f75db458786f77`
is applied as a patch to the current S1-derived B source. This retains the
C21-013 deadline behavior and release handling for empty audio transcripts.
The source is preparation for the v26.1 rehearsal, not D's final frozen source.

The config reader now reaches the real release pipeline and native controller.
A synthetic integration fixture uses the actual release sample runner with ASR
and LLM callbacks and a tool journal. Turning recovery on through the pinned
config produces one additional real fixture call, respects a one-call recovery
cap, and leaves all-off behavior unchanged. Existing deadline, watchdog,
empty-history audio and controller tests remain in the validation set.

Validation: 76 targeted tests passed; the complete suite passed 2,187 tests with
48 skips, with the required data root; full source/scripts/tests Ruff passed.
The final fixture binding cleanup also passed its five-test module. Logs are in
`work/v26b/controller-preparation-*`.

B22 separately measures a fresh F4 weights download and an archive rebuild with
the exact qualified S1 inference source held fixed. Model and provenance
metadata change with the weights. That archive grants no production seal or
parity approval. After D's actual freeze, B must integrate the frozen commit,
revalidate, attach the exact F4 dossier plus four receipt copies, and run both
GPU proofs, production P30, notebook equality, CPU smoke and C's exact-tar review.
