# C13 CPU synthetic batches

The v23.3-C extension uses U2 program-invented fixtures and typed solvers. C-authored Vietnamese banks live under `work/c-synth/banks/`; corpus data and generated rows remain untracked. Generation uses seed ranges above one million and C IDs. Wording does not determine tool calls. Train-derived W-PM confusions create separate noisy views; numeric, temporal, polarity, entity and literal-content slots are protected.

Every delivered batch passes C8 replay, schema/enum checks, state/effect checks, minimality, train/REPLAY/prior-batch deduplication, comparison-only leakage checks and a recorded random 20-row manual audit. The stratified 100-source holdout keeps noisy twins and contrast groups together. Receipts record source per delivered row. C2A remains the delivery authority.

| Batch | Sources | Training rows | Clean | Noisy | Holdout | Audit | Status |
|---|---:|---:|---:|---:|---:|---|---|
| c01 | 1200 | 1542 | 1100 | 442 | 100 | 20/20 | Delivered |
| c02 | 1799 | 2374 | 1699 | 675 | 100 | 20/20 | Delivered |
| c03 | 1799 | 2379 | 1699 | 680 | 100 | 20/20 | Delivered |

C01 covers all nine requested families with their exact source proportions. Its complete generation and replay took 20.02 seconds, so the initial run finished before the requested ten-minute observation. No ten-minute rate is claimed. The delivered, manually audited 1542 rows already exceed the 1000-row deadline.

The pilot audit identified ambiguous noisy consumption wording; production locks the consumption verbs and units. Recipe conditions inspect the original serving count instead of requesting a rescaled count. C02's first attempt exhausted near-duplicate-safe empty wording; forty independently authored deferral phrasings were added to each app bank before the corrected attempt. No duplicate or leaked row was delivered from that failed attempt.

Validation: eight generator tests, seven intake tests and two U2 tests; targeted Ruff clean. Delivery verification is recorded under `outputs/handoff/v22/C/`. C uses CPU only and does not change A/B jobs, accounts or solution artifacts. C13 stops at 06:00 VN on 15 November; intake closes at 08:00.

C03 adds varied everyday literal translation fixtures. One candidate was excluded by the strict leakage comparison before handoff; no denied text was retained. C04 will use an explicit coverage-priority sampler inside the existing single/mixed quotas, with an overhold margin to achieve at least forty independent clean examples of each tool. Per-run bank snapshots preserve exact generation inputs.
