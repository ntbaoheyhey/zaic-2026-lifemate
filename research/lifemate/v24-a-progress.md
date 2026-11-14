# v24 lane A progress

## Safety LLM handoff

F5-c1646 at alpha 1 is selected for B's safety Docker S1. Its measured public score is 52.35 with W-PL all5036 epoch 4. The exact 634-row file has 53 empty predictions, 60 final clarification calls, no 50-second timeouts and no execution errors; 14 T4 samples exceed 30 seconds. Grader timing remains unmeasured.

The V0 handoff in the shared bus contains the private adapter version and hashes, base revision and hashes, exact prompt and renderer identity, generation settings, watchdog semantics, tool execution path, and both retained trace shards. All 427 tracked source files match commit `742a8687d4b2b1f1660642c68120d5ae9f385636`; the source manifest also pins one unrelated untracked scoring helper. The public runner overrides the original 30-second spec to 50 seconds. The scored file predates ASR memory fix `4166941f`; new public runs require that fix, and B must verify Docker parity against the retained reference.

V0 is complete. B owns all packaging. The final LLM choice remains due Monday 16 November at 09:00 VN, no later than 10:00.

## Inherited D2 second-seed pilot

The completed 120-source pilot passes its preregistered v23 gate: A152 at 50 seconds is 58.9703 with 12 empty predictions and no timeouts; H20 is 69.6667 with no timeouts. The 30-second diagnostic is 58.0493 with four over-budget samples. Exact state receipts and light evaluation evidence were collected; tensors remain on Kaggle.

Under v24, this D arm stops after collection. No public file or continuation is scheduled for it. Fourteen inherited training runs were confirmed running and left unchanged.

## Final synthetic batch intake

C52 passes the 20/20 source audit and local leakage, tool-catalog, renderer and token-limit checks. All 1,533 rows are retained, with no test-source IDs, normalized-text overlap with train or replay, or overlength drops. Five rendered examples were reviewed, including masked historical assistant prose and unchanged clean/noisy call targets.

The immutable private dataset is shared with the challenge group; downloaded bytes match every input hash. The dataset bus and C feedback now pin 50 accepted batches. C52 is eligible only for a selected W2b recipe. W2a keeps the existing 49-batch, 4,389-row resample. No GPU job was launched for this intake.

## Measured hard-example pack

The four synthetic mining shards measured 4,867 of the original 5,000 sources and identified 1,339 failures. C retained their original labels and passed its 20/20 audit. Local intake confirms matching hashes, no test-source IDs, no normalized-text overlap with train or replay, no holdout overlap, and no overlength drops. Five rendered examples preserve the intended call targets while masking historical assistant turns.

The separate bounded inference job measured all 133 previously unobserved sources, with 101 passes and 32 failures. All 5,000 original sources are now measured exactly once: 3,629 pass and 1,371 fail, with no timeouts or execution errors. C delivered the complete replacement pack, and local intake passed at 16:51 VN with the same leakage and renderer checks. Its hash is `e5a5dcfca7c2157510916d80c5ade1c9cc2fa23e7c0b2a52097aad8e50adaf44`; all 1,339 previous records are preserved, with 32 additions. The 1,371-row pack is pinned for an optional selected W2b recipe and replaces overlapping earlier packs rather than being concatenated with them. The intake summary now matches the existing dataset pins and unique RESULTS measurement. Running jobs and W2a data remain unchanged. These are synthetic mining observations, not public scores.

## Saturday evening final collection

F4, D4, F3 and D3 completed within their registered 11-hour caps. Their exact final checkpoints are at 6,188, 5,976, 4,944 and 5,472 sources respectively. Collection verifies the final adapter, optimizer, cursor and input provenance from retained receipts; weights remain on Kaggle. All complete in-notebook panels are recorded once on the shared results bus. None of these four final checkpoints has a complete final A152 measurement, so no final A152 score is inferred from an earlier checkpoint or partial output.

F4's final public measurement is prepared with the frozen W-PL all5036 epoch-4 export, the validated memory fix, a 50-second watchdog and both public shards in one session. F4-c is prepared from that same exact final state with unchanged natural data and evaluation ASR, half peak learning rate, a fresh cosine schedule, the preregistered 720-source matched pilot and a sealed Sunday 04:00 VN stop. D4 and D3 stop after collection; their accounts have been released to lane D. F3 has no continuation. Public score 52.35 remains the best observed result.

## Early W2a launches

F5's exact final state is retained at 4,554 sources. Its complete earlier A152 panel at 4,144 sources scored 78.6184 with ten empty predictions and no 50-second timeouts; no complete final A152 measurement exists. The final public job was submitted at 18:37 VN with the frozen all-clips W-PL export, the memory fix and both shards. F5-c was submitted at 18:37 and F5-S50 at 18:39, both with half peak learning rate and the written matched first-checkpoint pilot. Their sealed stop times are Sunday 04:00 and 04:15 respectively. These are submissions, not pilot verdicts or public results.

At 18:44 VN Kaggle reports F4-c and F4-final public running; F4syn-c, F5-c, F5-S50, F4syn-final public, F5-final public and the optional F4-lr-half public job remain queued. Their submitted versions are preserved. Successful private, challenge-group-shared pushes and source-access receipts are retained; their redundant local staging has been removed. F4s is still running, so the uniform F4/F4s final soup awaits collection. The current chat has exactly one active 15-minute schedule.

## F4s final checkpoint

F4s completed and was collected at 18:45–18:47 VN. Its exact final checkpoint is at 5,904 sources, with adapter, optimizer, cursor and input provenance verified. Eleven complete measurements were recorded once; the final A152 evaluation remained unfinished, so its final score is unknown. The notebook's measured wall time was 10.9688 hours against an 11-hour cap. Its account quota delta exceeds the entire submission-to-completion interval and is retained as an attribution discrepancy, not treated as job runtime. Tensors remain remote. The uniform soup of F4-c6188 and F4s-c5904 is prepared with the frozen W-PL all-clips export and the validated ASR memory fix.

## Uniform final soup submitted

The uniform 50/50 soup of F4-c6188 and F4s-c5904 was submitted at 18:53 VN and confirmed running at 18:54. One private, challenge-group-shared session runs both public shards, with one GPU per process, the frozen W-PL all-clips epoch-4 export, the validated ASR memory fix and a 50-second watchdog. Source-access checks read both exact checkpoint receipts and the ASR evidence before launch. Live quota and complete account inventory were checked under the shared claim lock. The cap is four hours. No new training or public score is implied.

## W2b CPU readiness and original source evidence

At 20:09 VN, W2b preparation supports a named public-selected retained checkpoint, a second data-order seed while retaining exact optimizer state, the mandatory 720-source pilot, and the authorized six-hour fallback or 10.5-hour Sunday cap. Training commit `2c7c1bbd00a8a5382c19705a44b88d6d0d64233a` passed 2,017 full-suite tests (49 skipped) and Ruff with the data root set; ten focused tests passed after review. No W2b GPU job has launched.

The reviewed W2b resample contains 5,744 rows from 50 pinned batches, including 1,371 measured hard examples. The intake records zero over-length drops, test source IDs, or normalized duplicates against train and REPLAY; five rendered examples were checked. Public scores still determine whether and which W2b recipes run.

C independently closed the input-version and ancestry question: five F5 resources, 964 expanded historical files, and 7,490 row instances are verified. Eleven immutable Git source versions bind the 70 historical files flagged by the existing lexical guard. Twenty-two original test and documentation references supplement that evidence. This establishes historical context, not source-policy clearance; C retains the open source review.

The four submitted W2a children now have preregistered final-public entries. The existing selector requires terminal collection, exact final-state provenance, and an independently verified passing pilot. F5syn-c follows its parent collection. These entries create no GPU job or prediction file.

## Exact final-state inventory

At 20:17 VN, the retained final-state receipts for eleven completed parent arms were verified against their collected hashes. None of these exact final checkpoints has a complete A152 measurement in its collection. The handoff inventory therefore leaves final A152 unset and identifies earlier measurements by their actual checkpoint; no earlier score is substituted for a final score. The W2a matched-parent evaluator supplies the parent measurements for its pilot comparison. Public selection remains based on actual public scores.

All twelve open A claims were checked. F4-final public, the soup and F4-c are running; the other submitted evening jobs remain queued, and the three inherited continuation jobs keep running. The redundant soup staging was removed after preserving its sealed controls, notebook and launch evidence; about 225 GiB remains free. The next actions are to collect terminal public files and matched pilot results, then launch F5syn-final public and F5syn-c after the parent completes.

## v25.1 public slots and exact API session control

The user-approved v25.1 policy reserves Sunday's first four slots for the F4, F4syn, F5 and F5syn finals, unconditionally and in readiness order. Monday keeps the best soup in its own slot and holds the fifth slot for the stated late-file priorities. The public ledger and lane-D slot decision record use the new policy, the 1.0 final-selection tie band, the cards margin and the requirement for an actual public score. No new public score has been reported.

F4-c6188 and the uniform F4-c6188/F4s-c5904 soup each passed official validation for all 634 samples, with 34 and 32 empty predictions respectively and no 50-second timeouts. Both remain unscored; the soup is a Sunday reserve under v25.1. The explicitly authorized identical F5-final public duplicate was submitted at 21:38 VN. Both copies last reported queued; cancellation is permitted only after one complete file validates. The F5-c and F5-S50 duplicates have readable private inputs and sealed calendar bounds, and remain unlaunched until the 22:00 queue check.

F5syn reached its time cap and retained exact final checkpoint c4846 with optimizer state and finite logged loss. Its metadata was collected at 21:39 VN. The adapter and optimizer are being transferred through bounded-memory streams with original SHA256 checks, without local tensor files. Public inference and continuation await verified transport.

The authenticated public API now identifies the exact F4syn-c notebook session without browser access. The existing collection loop checks its registered 01:40 stop window, revalidates notebook identity and version, and only then requests cancellation before the 02:00 calendar cutoff. This resolves the earlier dependency on the user finding a session ID.

## F4syn final public file ready

At 21:58 VN, F4syn-c6308 passed official validation for all 634 public samples: 49 empty predictions, 68 final requests for missing information, one timeout at 50 seconds and 34 T4 samples exceeding 30 seconds. Its SHA256 is `01d9e81337ddf028f6473d177678c4a26db9ff97dca35e02fcd0aa1bbd274d7a`. The file retains its unconditional CN-2 slot under v25.1; label-free comparisons were requested from C. Its public score is unknown.

D5-seed2 completed and its exact c2684 state was verified after collection at 21:54 VN. The five complete H20 panels were recorded once, with no final A152 score imputed. The borrowed resource was returned to B with the collection evidence and live quota remainder.

## v25.1 evening continuation

F5syn-final public inference was submitted privately at 22:05 VN, within 30 minutes of its parent collection. The exact c4846 adapter and optimizer transport completed with all original hashes matched and no local tensor files. F5syn-c was submitted at 22:18 with the matched first-checkpoint pilot, unchanged pinned pools, half peak learning rate and the sealed Sunday 07:00 stop. The 22:00 continuation target was missed because optimizer transport was still finishing.

The queued F5-c original was confirmed running before its duplicate push, so no duplicate was created. F5-S50's planned duplicate failed live admission because the preceding public job had completed but its claim still awaited collection. That job was collected and the unsubmitted duplicate was reassigned to the free owned evaluation resource. No queued or running job was restarted.

The authenticated F4-c live log reports a passing pilot at c6908: A152 78.9141 versus parent 77.7592, eight versus seven empty predictions, and zero 50-second timeouts. Synthetic holdout is 94.55 versus 93.8. These are in-sample continuation checks, not public scores; final collection verification remains pending.

F4-lr-half-c2752 public inference completed and passed the official validator for all 634 samples: 46 empty predictions, 81 final information requests, zero 50-second timeouts and 24 T4 samples above 30 seconds. It remains a reserve under v25.1. The Sunday four-final order remains F4, F4syn, F5, F5syn; C reports F4syn is 45.1104 percent identical to BEST.

Kaggle inventory reads now retry HTTP 429 with bounded backoff before admission; writes are never retried by this helper. Fourteen targeted tests, the 2,026-test full suite (49 skipped), and Ruff passed. The tested training branch was merged into autopilot, preserving unrelated edits. BEST remains the publicly scored 52.35 stack.

## v25.1 duplicate resolution and overnight queue

The F5-S50 original was confirmed running, then its explicitly approved duplicate was cancelled by exact API session and collected at 22:30 VN. The collection reports zero GPU hours for the duplicate. No F5-c duplicate was pushed because its original had started. The F5-final public duplicate remains pending: neither public copy may be cancelled until one complete 634-sample file validates.

At 22:47–22:49 VN all five W2a originals were confirmed running. All five now have preregistered final-public entries, including F5syn-c; terminal collection and a verified passing pilot remain required. The original F5-final public run is running, while its duplicate and F5syn-final public run remain queued at their latest checks. The existing exact-session stop window for F4syn-c requires no user login or browser access.

C's latest hash-matched comparisons were incorporated into the public ledger: the F4/F4s soup is 46.2145 percent identical to BEST and F4-lr-half is 46.3722 percent. Neither is a scored near-duplicate. They remain reserves under the unchanged v25.1 four-final Sunday plan; no new public score is inferred.

## Sunday three-final public evidence

The user reported F4-final 54.46, F4syn-final 53.99 and then explicitly associated 54.26000 with CN-3 F5-final. The exact local submission hashes match their retained official validation receipts. F4 remains the highest observed public score, +2.11 over the previous 52.35 baseline. F5-final improves over its same-line, same-ASR baseline by 1.91 points; all three scored finals exceed that baseline. These observations support continuation, without establishing a private-test gain.

The no-SYNTH F4/F5 difference is only 0.20, and the only complete SYNTH pair, F4syn minus F4, is -0.47. Both are inside the 1.0 selection tie band. No reliable recipe winner or overall synthetic-data effect is established; the two-line main effects still require F5syn. The numeric leader was handed to B and D, while final model selection remains open.

The three scores, comparisons and two remaining Sunday slots are recorded in the public ledger and handoffs. Under the v25.2 amendment, F5-final meets the 53.46 threshold, so CN-4 remains F5syn-final; CN-5 remains the F4 continuation after terminal collection and pilot verification. F5syn public inference was still queued at 00:19 VN.

Uniform averaging of the two scored F4 finals was submitted at 00:21 VN as one private, challenge-group-shared paired-T4 public run with a four-hour cap. Fresh inventory, quota, source reads and input hashes passed admission. Its score is unknown. The validated F5 original's redundant copy was already cancelled and collected; no second score is inferred. F4syn-c self-stopped after its failed continuation pilot and was collected, so no user login or session ID is needed to stop it.
