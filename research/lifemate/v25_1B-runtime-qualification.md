# S1 runtime qualification checkpoint

Recorded 14 November 2026 at 22:33 VN. S1 still uses F5-c1646 alpha1 and
W-PL all5036 epoch 4, the stack with a measured public score of 52.35.

The original frozen source (`f6e0a694`) matched all 317 research predictions
on its first P50 shard. Its independently executed notebook also matched
all 317 predictions on that shard. These are partial-panel measurements,
not full-634 qualification or permission to seal an image.

The original P30 comparison failed on five strict call prefixes whose
original P50 duration was below 27 seconds. Comparing the entire independent
notebook repeat still left one such discrepancy. Both complete measurements
and the original failed gate are retained; no favourable rows or repeats
replace the registered comparison.

C independently reproduced a generic admission bug: the controller could
reject a feasible short next action using an estimate based on earlier
steps. Commit `2eba07d5` uses the measured remaining deadline instead, while
retaining the 27-second internal and 30-second hard limits. The full suite
passed 2,132 tests with 48 skips, and Ruff passed. C's corrected-source
review passed 14 controlled checks and 105 checks across 13 affected cases.
These checks use CPU fixtures and do not establish GPU quality or latency.

Two complete paired P50/P30 shards and one full notebook shard have been
submitted for the corrected frozen source. Each paired shard runs both
limits on the same GPU. Model weights, sample order and acceptance rules
remain unchanged. Complete GPU qualification, final image smoke testing,
archive verification and C's independent tar GO are still pending.

The v25.1 policy freezes ASR and reserves no ASR portal slots. A Docker
prediction file requests T2-5 only if more than three of 634 P50 predictions
still differ after diagnosis and a timely repair is impossible. Sunday has
one solution test for verified S1; Monday has one for a verified final image.
The user performs the uploads and reports the organisers' result.

At the registered 23:00 queue review, corrected paired shard one was still
queued. Its exact notebook version and session were resolved through the
authenticated output-download API. Only that queued session was cancelled;
its terminal receipt was collected before an identical second attempt was
submitted on another owned slot after fresh inventory and quota checks.
The notebook differs only in its job label. Source, weights, all 317 ordered
samples, both watchdog settings and acceptance rules are unchanged. The
other running GPU jobs were preserved. Account quota consumption overlaps
another job, so no per-job GPU usage is inferred from its quota delta.

The corrected package and model layers are cached locally. The final image,
CPU smoke, archive and independent tar verdict still require complete GPU
qualification. The current runbook names the replacement pair explicitly;
the cancelled attempt cannot be used as qualifying evidence.

At 00:12 VN on 15 November, the corrected-source notebook was collected
and all recorded file hashes were verified. Its complete ordered shard
matches the scored research file on 317 of 317 predictions, comparing
tool calls and state hashes. This is a notebook-to-reference measurement;
the corrected CLI P50/P30 pairs and their notebook comparison remain
pending. No full-634 qualification, final image or tar GO is claimed.

The previous local collector and continuation had ended during a turn
interruption before review or build. Their receipts were preserved and
the same operations resumed after checking process liveness and operation
hashes. Remote jobs, frozen inference source and gates were unchanged.
The existing single lane-B schedule now explicitly reads the v25.1 slot
policy. A's scored F4 candidate is recorded for later prebuild planning;
S1 must be sealed and verified first.

At the registered 00:30 review, the second corrected shard-one attempt was
still queued. Its exact API session was cancelled and terminal collection
completed before an identical third attempt was submitted on an explicitly
loaned idle account. Fresh live inventory and quota checks passed, including
the runtime budget and reserve within the loan deadline. Source, weights,
all ordered samples and both watchdog settings are unchanged. The initial
observation of the replacement is queued; submission is not proof of running.

The collector and strict packaging continuation now reference this third
attempt. The previous local processes stopped before any review or build,
and their receipts remain preserved. The other running shard continues.
The user has API access only; exact session control was resolved through
the authenticated API without requiring a browser or account login.

At 01:30 VN on 15 November, corrected paired shard zero passed its partial
review. All collection hashes and runtime bindings match the frozen source.
P50 matches the scored research file on 317 of 317 tool-call and state-hash
predictions. P30 retains 282 identical predictions and 35 strict deadline
prefixes, each confirmed by its trace and a P50 duration above 27 seconds.
There are zero unexpected differences or production-evidence failures.
The executed notebook matches all 317 CLI predictions; each execution keeps
its independently measured milliseconds. All three outputs pass the kit.

P50 T4 median, p95 and maximum are 15.780, 31.334 and 41.544 seconds;
36 samples exceed 27 seconds and 21 exceed 30 seconds. P30 maximum is
27.365 seconds, with 36 above 27 seconds and none above 30 seconds.
These are measurements of one complete ordered shard, not the full panel.
Shard one remains queued. Full-634 qualification, image sealing and C GO
remain pending; the existing collector and continuation stay unchanged.
No inference source, weights, sample selection or acceptance rule changed.

The delayed original-source P50 shard one completed on 15 November and
was collected at 02:47 VN. The two original-source shards now match all
634 scored predictions and pass the kit validator. Their source remains
f6e0a694, and the original P30 failure is retained. This closes that old
measurement only: it cannot qualify the corrected source or authorize
sealing. Corrected source 2eba07d5 still awaits its existing shard one.

At 05:48 VN on 15 November, both corrected paired shards passed the full
qualification gate for source 2eba07d5. P50 matches all 634 ordered tool-call
and state-hash predictions from the 52.35 reference. P30 has 595 identical
predictions and 39 strict, trace-confirmed deadline prefixes on samples whose
paired P50 exceeded 27 seconds. No unexpected difference or production
evidence issue remains. The executed notebook matches all 317 CLI predictions
on its full shard. Independently observed milliseconds differ and are retained;
whole-file byte equality is not claimed. All required kit checks pass.

Across all 634 samples, P50 T4 median, p95 and maximum are 13.423, 28.458 and
41.544 seconds; 41 samples exceed 27 seconds and 23 exceed 30 seconds.
Production P30 median, p95 and maximum are 13.5235, 27.045 and 27.365 seconds;
41 exceed the internal 27-second boundary and none exceed the hard 30-second
boundary. No RTX 5090 timing or separately scored production result exists.

The existing third shard-one attempt was collected after a collection-lineage
guard repair, without another GPU launch. Full tests passed 2,148 cases with
48 skips and source Ruff passed before the unchanged continuation sealed the
qualified manifest and started the final image build. Image runtime checks,
three-sample offline CPU smoke, archive reload/checksums and independent C GO
remain separate pending gates. The original failed-source evidence is retained.
