# C13 CPU synthetic batches

The v23.3-C extension uses U2 program-invented fixtures and typed solvers. C-authored Vietnamese banks live under `work/c-synth/banks/`; corpus data and generated rows remain untracked. Generation uses seed ranges above one million and C IDs. Wording does not determine tool calls. Train-derived W-PM confusions create separate noisy views; numeric, temporal, polarity, entity and literal-content slots are protected.

Every delivered batch passes C8 replay, schema/enum checks, state/effect checks, minimality, train/REPLAY/prior-batch deduplication, comparison-only leakage checks and a recorded random 20-row manual audit. The stratified 100-source holdout keeps noisy twins and contrast groups together. Receipts record source per delivered row. C2A remains the delivery authority.

| Batch | Sources | Training rows | Clean | Noisy | Holdout | Audit | Status |
|---|---:|---:|---:|---:|---:|---|---|
| c01 | 1200 | 1542 | 1100 | 442 | 100 | 20/20 | Delivered |
| c02 | 1799 | 2374 | 1699 | 675 | 100 | 20/20 | Delivered |
| c03 | 1799 | 2379 | 1699 | 680 | 100 | 20/20 | Delivered |
| c04 | 1596 | 2087 | 1496 | 591 | 100 | 20/20 | Delivered after noise correction |
| c05 | 2199 | 2937 | 2099 | 838 | 100 | 20/20 | Delivered after direction/condition noise correction |
| c06 | 2000 | 2662 | 1900 | 762 | 100 | 20/20 | Delivered; missing required slots expanded |
| c07 | 2197 | 2940 | 2097 | 843 | 100 | 20/20 | Delivered; strict unit-price ceilings |
| c08 | 2399 | 3218 | 2299 | 919 | 100 | 20/20 | Delivered; varied installed apps and deferred history |
| c09 | 2124 | 2840 | 2024 | 816 | 100 | 20/20 | Delivered; deictic references to historical results |
| c10 | 2195 | 2931 | 2095 | 836 | 100 | 20/20 | Delivered |
| c11 | 2399 | 3226 | 2299 | 927 | 100 | 20/20 | Delivered |
| c12 | 2398 | 3214 | 2298 | 916 | 100 | 20/20 | Delivered |
| c13 | 2396 | 3213 | 2296 | 917 | 100 | 20/20 | Delivered |
| c14 | 2396 | 3205 | 2296 | 909 | 100 | 20/20 | Delivered |

C01 covers all nine requested families with their exact source proportions. Its complete generation and replay took 20.02 seconds, so the initial run finished before the requested ten-minute observation. No ten-minute rate is claimed. The delivered, manually audited 1542 rows already exceed the 1000-row deadline.

The pilot audit identified ambiguous noisy consumption wording; production locks the consumption verbs and units. Recipe conditions inspect the original serving count instead of requesting a rescaled count. C02's first attempt exhausted near-duplicate-safe empty wording; forty independently authored deferral phrasings were added to each app bank before the corrected attempt. No duplicate or leaked row was delivered from that failed attempt.

Validation: eight generator tests, seven intake tests and two U2 tests; targeted Ruff clean. Delivery verification is recorded under `outputs/handoff/v22/C/`. C uses CPU only and does not change A/B jobs, accounts or solution artifacts. C13 stops at 06:00 VN on 15 November; intake closes at 08:00.

C03 adds varied everyday literal translation fixtures. One candidate was excluded by the strict leakage comparison before handoff; no denied text was retained. C04 uses an explicit coverage-priority sampler inside the existing single/mixed quotas. All 34 tools now have at least 52 independent clean training examples after holdout. Per-run bank snapshots preserve exact generation inputs.

C04's initial audit was 19/20: one train-confusion insertion introduced a group of vehicles into a singular parking request. Three affected noisy views were removed before restaging; their clean requests and solver labels were retained. A fresh selected audit passed 20/20. Two noisy views from earlier deliveries are listed in `C2A.synth_quality_exclusions` for A to exclude; the original checksummed deliveries remain immutable. The noise filter now protects grouping and quantity words. Independent regression checks cover this insertion, missing-recipe clarification and near-duplicate comparison against a prior noisy view. Targeted tests: 21 passed; Ruff passed.

C05 adds 136 independently authored tool phrasings and 40 family frames, plus explicit no-action wording. Its initial random audit was 19/20: a noisy preposition changed the reservation time wording into a removal expression. The correction regenerates only noisy views, locking direction, polarity, action and condition terms. All clean requests, environments and solver labels remain unchanged. Corrected C8 replay passes all 2200 source rows; intake rejects one prior near-duplicate. A fresh checksum-selected audit passes 20/20 across clean/noisy wording, histories and state effects. The 100-source holdout retains contrast-group separation. Twelve generator tests, including independent direction/polarity/cancellation/condition regressions, and targeted Ruff pass.

The same issue prompted a conservative review of prior noisy views. `C2A.synth_quality_exclusions` now contains 255 noisy training row IDs across C01-C04, including the earlier two quantity flags. Some flags are ambiguous rather than proven incorrect; they are excluded before training. Clean parents, holdouts and original checksummed deliveries remain intact. Gross deliveries total 11319 training rows; 11064 remain after applying all listed exclusions. This is an auditable exclusion manifest, not a measured error rate.

C06-C09 retain all nine source-family targets and all eleven apps. C09 accepted 2124 of 2200 generated sources after prior-batch and leakage comparison filters. It contains 157 source requests that refer to an unambiguous historical record; pantry and habit lists use an explicit first-item reference. The requested action ID comes from the solver, not the phrasing. Its random twenty-source audit passed 20/20; three additional deictic examples were inspected separately. All 2840 training rows and the 100-source hold passed independent ToolEnv replay and A entry/row contracts. Twenty-seven focused tests and Ruff passed. Gross deliveries now total 22979 training rows; 22724 remain after the unchanged 255 noisy exclusions.

C13 adds 131 resolved-slot dialogues across ten apps. Actual historical missing-slot calls and their results precede a short answer supplying the required quantity, date or language. The independent solver still determines the current final action. The 2400-source run passed replay; intake excluded two prior near-duplicates and two strict leakage-guard matches. The checksum-selected twenty-source manual audit passed 20/20, including both clean and noisy views, with four additional clarification dialogues inspected separately. All 3213 training rows plus the 100-row holdout passed independent replay and A entry/row contracts. Thirty-five targeted tests and Ruff passed. Gross deliveries total 35563 rows; 35308 remain after the unchanged 255 earlier noisy exclusions.

C14 adds spoken clock minutes, half-hour and quarter-to forms, relative dates and weekdays with explicit week reference. Typed goals determine timestamps before wording is selected. All 2400 source rows passed replay; intake removed four prior near-duplicates. The random manual audit passed 20/20. All 3205 training rows and the 100-row holdout passed independent replay and A entry/row contracts. Thirty-nine targeted tests and Ruff passed, including month/year/week boundary checks. Gross deliveries total 38768 rows; 38513 remain after the unchanged 255 earlier noisy exclusions.

C21 recovers the exact rejected C18 artifact under fresh source IDs, removing a diagnosed noisy view and rechecking against every other delivered batch, including C20. Of 2394 replay-valid sources, 2345 survive current deduplication; the fresh random audit passes 19/20 and excludes one unnecessary repeated item lookup. The delivery has 2244 clean plus 890 noisy training rows and a separate 100-source holdout. Independent trainer replay, A entry/row contracts, and split checks pass. Intake now pins the complete prior-delivery set at stage and requires the same set before finalization; a late delivery forces restaging. Recovery is not counted as newly generated scenario diversity.

C23 adds two-item aggregate budgets whose complete observed cost controls both writes together. All 2400 generated sources passed per-row replay; deduplication retained 2381, and the random audit passed 20/20. The delivery contains 2281 clean plus917 noisy training rows and a separate100-source holdout. Independent trainer replay, A entry/row contracts, and parent/text split checks pass. The exact near-text candidate index preserves the exhaustive duplicate rule while reducing query work. C24 extends the observed-price solver with a joint availability predicate;60 independent boundary cases cover all four truth combinations, equality, and state effects. Twenty-four focused tests and Ruff pass. C-authored condition wording is checked separately from solver labels.
