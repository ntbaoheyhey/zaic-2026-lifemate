# Lane C final handoff

Updated 2026-11-13T21:44:51.746241+07:00. C-owned ASR diagnostics and fixed-candidate experiments are complete. **No inference fix passed its registered development gate; no shipping flag or public file is proposed.** B's independent train-only augmentation run remains active.

## Gold-data findings

| Recognizer / panel | Clips | CER % | Broken / eligible literal arguments | Samples with broken arguments |
|---|---:|---:|---:|---:|
| W-PM e4 / ASR_DEV | 534 | 6.630 | 10/66 | 9 |
| W-PM e6 / ASR_DEV | 534 | 6.019 | 8/66 | 7 |
| ASR2 / ASR_DEV | 534 | 12.915 | 19/66 | 17 |
| W-PM / held-out crossfit | 5036 | 6.191 | 134/779 | 124 |
| ASR2 / held-out crossfit | 5036 | 12.871 | 254/779 | 225 |

The W-PM crossfit broken-argument breakdown is E1 names 83/411, E2 numbers/time/money/codes 20/213, E3 domain keywords 27/148 and E4 English/brand 4/7. Classes are heuristic. Literal current-turn arguments miss implicit values, logic flips and some history effects; zero counted damage in another class does not establish harmlessness. Perfect gold-informed choice between recognizers could reduce crossfit loss from 134 to 100, with span reachability 93; these are ceilings, not deployable results.

No dev clip has RMS below -30dBFS or full-scale clipping. Loudness and rate correlations with CER are weak. Crossfit regional-word clips have CER 6.896% and 21/87 broken arguments, compared with 6.094% and 113/692 elsewhere. The disfluency tag has 6.355% CER and 8/52 broken arguments, versus 6.183% and 126/727 elsewhere. Lexical tags do not verify acoustic accent. The 300 trained-on clips have CER 3.879%, below held-out 6.630%; this is a generalization gap, not proof of memorization.

Public suspicions and listening notes remain only in `analysis-public/`: `c3-clusters.md`, `c3-nghe.md`, `user-listening-notes.md` and `user-listening-summary.md`. The 13 selected user observations retain medium confidence; no individual correction, class precision or population error rate is established. No public-derived text becomes training data, a rule, a lexicon, a prompt term or a test fixture.

## Fixed candidates and decisions

| Candidate | Measured result on 534 held-out clips | Decision |
|---|---|---|
| Runtime snap | CER 6.618%; 10/66 broken, unchanged | Drop: slot gate fails |
| Context-supported fusion | CER 6.608%; 10/66 broken, unchanged | Drop: slot gate fails |
| Runtime context prompt | CER 6.781% versus paired off 6.639%; 10/66 broken, unchanged | Drop: CER and slot gates fail |
| Six audio preprocessing transforms | Best descriptive CER 6.514% versus paired none 6.636%; broken 10 to 9 | Drop all: best CER gain 0.122 < required 0.3 points |
| Learned enhancer | Bounded feasibility review; no model downloaded or run | Not admitted; no measured accuracy claim |
| Train-only augmentation for B | CPU implementation accepted; B run active, 8-clip smoke has zero empties | Handed off; raw inference unchanged; no shipping recommendation |

All measured transforms have zero empty transcripts. Normalization (alone or with trim) also fails the added-latency estimate; stretching slightly exceeds it. Context and preprocessing receipts bind the original selected W-PM e4 FP16 export to exact runtime input hashes and unique clip/source/turn coverage. Both local scorers ran once; no GPU or public inference was replayed. Their A30 timings are estimates, not full-pipeline certification.

The augmentation proposal uses only training clips with random gain, speed, synthetic noise/reverb and SpecAugment, retaining a raw fraction. Optional lexical cohort upweighting is a separate, deferred B decision. Implementation: `scripts/c_train_augmentation.py`, commit 8b7b582d. Integration recipe and validation: `c1b-augmentation-integration.md`, `c1b-augmentation-cpu.json`, `c1b-augmentation-proposal.json`. B owns training, any public evaluation, adoption and the Sunday freeze; C closes without changing those jobs.

## Closeout boundary

C5's fixed candidates stop at their first failed gate. C6 applies after consecutive dev failures: no untested C-owned candidate retains expected gain of at least one public point; the deferred decode-only option is below that threshold. Existing gain assumptions are unchanged in `analysis-public/c4-gain-estimates.md`. B-owned accepted augmentation is already handed off and continues independently. No request is made to rerun completed experiments, alter thresholds or release an account.

Kept C inference settings: **none**. Keep the selected shipping ASR settings unless B's own public measurements clear its existing adoption gate. C has no public score to log, no public file to submit and no GPU claim. The current recorded public reference is 45.98; C did not change it.

The strict leak checker is unchanged. Independent raw dev hypotheses coincidentally matching excluded public six-grams were moved, byte-for-byte and after scoring, into the analysis-only quarantine. Hash-bearing relocation receipts remain at their original C locations; B's original collections are untouched. Only aggregate scores, hashes and paths leave quarantine. The listening detector retains 50 short/full phrases and also catches Unicode-escaped strings. Final leak status is recorded in `leak-check.json`; C6 is marked done only after it passes.

Evidence: `c1-summary.json`, `c1-fit300-score.json`, `c1b-gpu-score.json`, `c5-runtime_snap-dev.json`, `c5-fusion_context-dev.json`, `c5-context_bias-dev.json` and the per-fix Markdown reports. All new lane files total well below 300MB, with no audio copies, local model or retained temporary work. Existing unrelated worktree edits are preserved.

## v24 C20 synthetic closeout (2026-11-14T13:05:59.170806+07:00)

Final batch c52: 1533 training rows (1093 clean, 440 noisy), 100 held-out rows, manual audit 20/20, validator 1200/1200, six prior-batch near-duplicates and one strict-leak candidate rejected, leak check pass. The handoff contains 51 delivered C batches and 116327 training rows; historical exclusions remain authoritative, c18 rejected and c38 withheld. Mass generation stops here. No c53 without A request. Teammate intake and requested targeted batches remain eligible until Sunday 06:00 VN.


## v24 native-tokenizer follow-up (2026-11-14T14:53:29.751390+07:00)

C21-011 is an open wrong-output finding: invented large catalogs exhaust the source context reducer deadline with the real local tokenizer before generation. Three other native cases and two controlled regressions pass; 30 support tests and Ruff pass. Rehearsal report and C2B contain evidence. Source freeze, tar verdicts and final dossier remain pending; this is not C25 closeout.

## v25 follow-up at 2026-11-14T15:09:18.777093+07:00

C21-011 now passes all four native-tokenizer source checks; the large catalog completes the two scripted samples in1.782s and1.779s instead of about27s without calls. This is CPU source evidence only. D card-function rehearsal passes three of four required groups; C21-012 records the missing-file fallback defect and has been sent to D and B.

The comparator accepts a SHA256-pinned no-cards twin and reports both app groups. The hard-example publisher verifies exact leak-receipt coverage and mirrors one entry to A and D. All32 support tests (including native tokenization) and Ruff pass. Strict scanning passes for all12 handoff/source files. C26 requests, A measured hard results, B frozen S1 and tar handoffs remain pending; no review pass, tar verdict or final dossier is inferred.

D follow-up 2026-11-14T15:11:19.460984+07:00: C21-012 is fixed in b1a3bfc8 and independently rechecked at4/4 passing groups. This supersedes the earlier open defect, preserving its original receipt. No C26 content verdict has been issued; B integration and frozen-source qualification remain pending.

## Current C24/C26 checkpoint 2026-11-14T15:33:56.786007+07:00

Unsealed source full rehearsal: 44 cases, 41 pass, 3 cosmetic assertions (memory growth and old-context path receipts), zero crashes and zero wrong-output failures. Frozen S1 and tar verdicts remain pending. Exact D cards-v1 data passes the independent 122-schema/20-card review with a byte-identical rebuild; its Python authoring file is separately unqualified by the unchanged strict source scanner. No D data pack is requested. Reproduction remains a partial draft pending A sources/pins and B executed merge. This is not C25 closeout.

## Measured hard-example delivery 2026-11-14T15:40:24.662650+07:00

669 unchanged clean labels from2374 measured synthetic sources passed the ToolEnv validator and20-row manual review. All2626 unobserved sources remain excluded. The current1909 quality exclusions and all synthetic holdouts have zero overlap. Strict leak check:pass. The exact same entry is handed to A and D; path:`C/hard-examples/mined-p01-328c603b/hard-examples.jsonl`;SHA256`b2b6a497aabea09e81bda4eef8f56d1fafb4e9be9459d30ff9ab7e491306788c`. No new synthetic batch is generated and no S1 usage is claimed. A later measured result may supersede this partial pack before Sunday09:00.

## Tar inspection preparation 2026-11-14T15:44:23.833988+07:00

Commit389e67c2 replaces quadratic inventory rescans with a path tree while preserving all-layer text/weight scanning. Fifteen focused parser tests and Ruff pass. An invented40,000-entry memory-only archive is parsed in0.9913s;4,000 entries improve from0.6751s to0.0985s. These timings cover parser fixtures, not B image bytes, decompression throughput or runtime. B has received the preparation receipt. Frozen S1, both tar verdicts and final dossier dependencies remain open; no completion marker was added for them.

## Four-shard hard-example and C26 handoff 2026-11-14T16:20:33.711885+07:00

The 1,339-row measured-failure pack replaces the earlier 669-row pack with 670 new rows. All original labels validate, 20 fresh manual samples pass, and all 5,100 holdout sources and 1,909 exclusions are disjoint. All 133 unobserved mining sources remain excluded. The expanded strict scan covers 39,838 transcript segments with zero violations. A and D receive identical entries; do not concatenate the overlapping packs. Evidence: C/hard-examples/mined-all-e3bdc434/handoff.json.

The pinned 10,036-row D card-pool review passes on verified train-only provenance and exact allowed-card changes. Its original strict NOISY scan failure remains visible and was not converted to a scanner pass. Commit43d748cc records the independent pool verifier with eight focused tests and Ruff passing. Candidate reproduction inputs and the remaining D request are in C/reproduction-supplements/v25-data-preflight; the pinned partial S1 dossier is unchanged. Frozen S1, tar verdicts, final selection and final dossier remain pending. This is not C25 closeout.

## Complete hard-example handoff

The final measured pack contains 1,371 original accepted labels from all 5,000 pinned synthetic sources. The residual run adds 32 failures from 133 previously unobserved sources; 101 pass. All 4,867 earlier outcomes and all 1,339 previously delivered rows remain unchanged. Original-label validation accepts all 1,371, the 20-row addition audit passes, all 5,100 synthetic holdout sources and 1,909 quality exclusions are disjoint, and the strict leak scan passes. Identical C2A/C2D entries replace the earlier overlapping packs. Evidence: hard-examples/mined-complete-8377385d/delivery.json. Residual intake code 07339adb passes 11 targeted tests and Ruff.


## Frozen S1 and executed merge supplement 2026-11-14T18:46:44.253965+07:00

The frozen source rehearsal completed 44 cases: 42 pass and two C21-008 memory cosmetics, with zero crash or wrong-output findings. Four additional affected cases pass on the complete final serialized tokenizer; all calls and state hashes match the base-tokenizer fixtures, and all 59 critical source pins remain identical. The metadata-only attempt is retained as an invalid harness run. Commit964da6dc rejects missing tokenizer payloads before any case, with 16 targeted tests and Ruff passing.

The C24 draft now has 72 indexed files and 11 measured stages, including the exact executed F5 merge command and new output hashes. Independent receipt checks cover 475 frozen source files, 10 base files, three adapter files, and 16 declared model files totaling 11,924,776,957 bytes; C did not rehash the model weights. The unchanged strict guard passes all 79 dossier/code files. Historical LLM source, exact remote F5 dataset versions and original I13/C2 data lineage remain open. The dossier remains partial; GPU parity, image/tar verdicts and final selection remain pending. This is not C25 closeout.

## C24 original input and partial source refresh

The draft now contains 530 files, including 490 cleared source files. All five F5 remote versions are bound to local execution membership; 964 decoded input files and 7,490 training-row instances match original G1 ancestry. Eleven historical source versions match Git bytes. The merge stage includes 453 of 475 original files; 22 strict-scanner flags remain withheld, as do the seven historical LLM snapshots with 70 flagged stage files. No scanner policy or original source was changed. The eleven-stage descriptor passes the frozen schema, but this is explicitly a partial dossier, not a complete training_code handoff or reproduction run. Code e5fcff8d passes 15 focused tests and Ruff; the 533-file handoff scan passes. Current C2A/C2B entries bind the exact manifest and evidence.


## S1 source dossier completed — 2026-11-14T20:25:30.664452+07:00

The exact selected S1 stack now has all1,096 original source files across11stages, with1,141 indexed dossier files including manifests. C independently verified22merge findings,70historical stage findings,11Git versions and24contemporaneous references. Every lexical collision has allowed train/catalog evidence; manual source-context review found no test-derived logic. The separate source-origin decision is PASS for these exact bytes. Raw strict FAIL receipts and original source bytes remain unchanged. The final pre-handoff scan verified1,148files with92reviewed findings,0exclusive and0unreviewed findings.

`reproduction.json` passes B's frozen schema and complete exact source membership. The original merge notebook, preflight and source-release descriptor are included;73embedded source overrides match the frozen release pins. Input ancestry remains964expanded files and7,490row instances. Tests:27targeted unit tests andRuff PASS; C commit10aec47e. C2B receives the attachable S1-scoped dossier; C2A receives the resolved-source evidence. This is neither a training rerun nor an image/timing/tar verdict. S2 final selection remains pending Monday.


## Installed S1 documentation recheck — 2026-11-14T20:58:31.773963+07:00

C23-001 is resolved in C2B. All 39 supplemental files equal the cleared immutable C dossier, all 15 documented receipt references resolve, all 1,611 installed source pins and 1,096 stage-source files match, and the eleven-stage DAG is byte-identical. The 59 critical inference files still match the completed frozen-source rehearsal. Obsolete draft files are absent. The pre-handoff strict scan passes against 97 known transcript files; no original scanner failure or source byte was changed. Evidence: `dossier-installed-documentation-recheck.json` and `dossier-documentation-recheck-handoff-leak.json`.

No new public file, D review request or teammate batch is pending. B has not handed over an S1/S2 tar; the requested ten-sample CPU diagnostic path also remains pending. This documentation result issues no image, GPU parity or tar approval. Exactly one current-chat fifteen-minute schedule remains active. No code changed or completed rehearsal was repeated. This is not C25 closeout.
