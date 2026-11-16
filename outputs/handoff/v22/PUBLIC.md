
## Public scores reported by user, Fri 13/11 05:49 VN (files from outputs/public/v22-review/)
| file | model | alpha | empties/634 | A152@30 | public |
|---|---|---|---|---|---|
| v22-r1-alpha1-public.jsonl | R1 seg01 | 1.0 | 38 | 38.00 | 34.58 |
| v22-c2-c480-alpha1-public.jsonl | C2 c480 | 1.0 | 103 | 40.29 | 34.70 (best at that report) |
| v22-i22-alpha1-public.jsonl | I22 | 1.0 | 88 | 35.75 | 31.70 |
Notes: R1 alpha1 (34.58) > R1 alpha0.7 (33.38): WiSE is closed on 2507. C2 c480 wins despite 103 empties, so noise-robust training on top of C2-style fit should stack. Next public files: C2 c960 and c1178 alpha1. 2 submissions left for 13/11.

## A harvest 2026-11-13T05:56:37.566571+07:00

All files below passed the official kit validator. Retained v21 inference uses 30 s; A152@50 is not yet measured. Two upload slots remain today: prioritize C2-c960 alpha1, then C2-c720 alpha1. Alpha0.7 is a reserve.

| File | Checkpoint | A152@50 | Empty | Timeouts | SHA256 | Public |
|---|---|---|---:|---:|---|---|
| outputs/public/v22-c2-c960-alpha1-public.jsonl | C2-c960 alpha1 | pending | 98 | 10 | dbd61e37e9229f67a885f29d6983dbdcb14a9678ae974c1ac610d699fd5d8d56 | 34.86 |
| outputs/public/v22-c2-c720-alpha1-public.jsonl | C2-c720 alpha1 | pending | 112 | 9 | 6578b93ec6a089e4971c778a766d8ce75be6e9804e0b1227b0c181bf8778bc8a | 34.90 |
| outputs/public/v22-c2-c720-alpha0.7-public.jsonl | C2-c720 alpha0.7 | pending | 75 | 16 | 0aacf8186940a15ebc59513e93df87df0e1007e336a77be03e6331252319e4b7 | 33.74 |
| outputs/public/v22-review/v22-r1-alpha1-public.jsonl | R1-seg01 alpha1 | unmeasured | 38 | see retained traces | 76b968c593fe481db932fc945635dc4a3c28bb51105b56bce5930e8297c44c93 | 34.58 |
| outputs/public/v22-review/v22-c2-c480-alpha1-public.jsonl | C2-c480 alpha1 | unmeasured | 103 | see retained traces | ecf991375442de14c8f87351fcaa008bcc50275e8944f9e41851131453775cb4 | 34.70 |
| outputs/public/v22-review/v22-i22-alpha1-public.jsonl | I22 alpha1 | unmeasured | 88 | see retained traces | 5efd271e9da6c7f6c700e28e5af129d818fa67a7bf121514f90065d0234c0d31 | 31.70 |

## A user report 2026-11-13T06:01:50.526988+07:00

User supplied 34.86, 34.9, 33.74, mapped in handoff order to C2-c960 alpha1, C2-c720 alpha1, C2-c720 alpha0.7. Best reported public is C2-c720 alpha1, 34.90. No score wait blocks work. Upload dates were not stated.

## A C1 public handoff 2026-11-13T11:41:47.945544+07:00

Official kit validation passed for all 634 samples. C1178 uses a 50-second watchdog and sample-batched ASR2; historical C2 public files used 30 seconds and sequential ASR. Prioritize the next available upload slot. The remaining daily slot count is unknown.

| File | Checkpoint | A152@50 | Empty | Timeouts | SHA256 | Public |
|---|---|---|---:|---:|---|---|
| outputs/public/v22-c2-c1178-alpha1-public.jsonl | C2-c1178 alpha1 | 46.637427 (sequential ASR2 baseline) | 100 | 1 | 47dcbdf31ebacdba3bf2463f4080afe3322d327687fcd1b97271f50d3a42e6aa | 35.50 |

## A C1178 score reported 2026-11-13T12:35:46.115669+07:00

The user submitted C2-c1178 alpha1 and reported 35.50. This is the highest reported public score, +0.60 over C2-c720 alpha1 (34.90). This file uses 50 s and batched ASR2; the historical C720 score used 30 s and sequential ASR2, so the difference is not isolated to LLM training. Remaining daily portal slots are unknown.

## B W-PM public 2026-11-13T17:42:10.867862+07:00

outputs/public/v22-c2-c1178-alpha1-wpm-public.jsonl: 634 kit-valid samples; empty=65; timeouts=0; SHA256=a1c785a97242908c2711133d7eae4e506f5c2c6994cb2ce85a13fc1987514ba0. Same LLM as 35.50, only ASR changes. Await user score; W-PM ships at public >=36.00, otherwise ASR2 stays.

## B user report 2026-11-13T17:54:42.315622+07:00

W-PM epoch4 public45.98: user-reported score for outputs/public/v22-c2-c1178-alpha1-wpm-public.jsonl; SHA256=a1c785a97242908c2711133d7eae4e506f5c2c6994cb2ce85a13fc1987514ba0. Gain +10.48 vs C2-c1178 alpha1 + ASR2 (35.50), exceeding the36.00 threshold. Promote the exact measured epoch4 export to asr_final/asr_for_eval and select it for Solution2. Later epochs await Saturday paired A152 and public. Sealed Solution1 remains unchanged.

| B W-PM epoch6 | outputs/public/v23-c2-c1178-alpha1-wpm-e6-public.jsonl | C2-c1178 alpha1 | 634 | 60 (vs65) | 0 | Pending user score; adopt at46.28 | 2a8db44e194462f437a5fa2fb5292b1b04aa79397fb3a36b37506e8b3bb060d2 |

## v23.2-A public-file intake

Updated 2026-11-13T23:30:36.565393+07:00. Public scores are reported by the user; behavior counts are descriptive. Every complete kit-valid file is handed over.

| Path | Maker | LLM | ASR | Empty vs 65/60 | Last ask | Timeouts | Public | Status |
|---|---|---|---|---:|---:|---:|---:|---|
| outputs/public/v23-c2-c1178-alpha1-wpm-e6-public.jsonl | B | C2-c1178 alpha1 | W-PM epoch6 | 60 (-5 / 0) | 104 | 0 | 47.06 | scored; W-PL stays selected |
| outputs/public/v23-f4-seg1-alpha1-wpm-e4-public.jsonl | A | F4 segment1 c3216 alpha1 | W-PM epoch4 | 39 (-26 / -21) | 111 | 0 | pending | waiting for score |
| outputs/public/v23-f3-seg1-alpha1-wpm-e4-public.jsonl | A | F3 segment1 c2328 alpha1 | W-PM epoch4 | 31 (-34 / -29) | 118 | 0 | pending | waiting for score |

## Historical upload list — superseded by v25.1

Updated 2026-11-14T11:21:02.702632+07:00. Portal budget: zero uploads remain on 14 November; ten remain through the 16 November deadline, inferred from the user-confirmed previous total of eleven minus this scored submission. The user uploads. BEST public is **52.35**, F5-c1646 alpha1 + W-PL all5036 epoch4.

Today: no further upload. The handed-over file ending `742ac441-public.jsonl` scored 52.35000, +2.67 over the same F5 with W-PM epoch4 and +3.29 over C2-c1178 with the same W-PL all5036 epoch4.

Next decisions for Sunday/Monday: segment-two F5/F4/F3/F4syn with current asr_final; F4+F4s soup; the best D continuation at an epoch end; B4 ASR on the current BEST LLM. Rank actual ready files by expected gain and one open decision per slot. Record empties for every file; use them to compare ASR variants only with the LLM fixed.

Retired from upload ranking: F5 + heldout-trained W-PL e4, F4/F3 segment1 + W-PM e4, and C2-c1178 files. Preserve them as historical evidence.

## A F4 segment1 public handoff 2026-11-13T23:02:17.277048+07:00

Official kit validation passed for all634 samples. Measure the Friday final checkpoint against C2-c1178 with the recorded W-PM export. Empty reference65; last ask_missing_info reference101. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public |
|---|---|---|---:|---:|---:|---:|---|---|
| outputs/public/v23-f4-seg1-alpha1-wpm-e4-public.jsonl | F4-c3216 alpha1 | W-PM epoch4 | 39 | 111 | 0 | 19 | f2e9852bf9874af6e5ff643b30543c2a4f4685249efbaf819af9a8f0526ba7e7 | awaiting user score |

## A F3 segment1 public handoff 2026-11-13T23:30:09.599084+07:00

Official kit validation passed for all634 samples with matching checkpoint, source and ASR pins across both shards. Empty31 versus65; final ask_missing_info118 versus101; timeouts@50=0; over30-second trace diagnostic=12. Public score remains unknown.

| File | Checkpoint | ASR | Empty | Last ask | Timeouts@50 | SHA256 | Status |
|---|---|---|---:|---:|---:|---|---|
| outputs/public/v23-f3-seg1-alpha1-wpm-e4-public.jsonl | F3-c2328 alpha1 | W-PM epoch4 | 31 | 118 | 0 | 7b6ce992ba5f2aa356be28ee6a4857c19581b51790c2c1e6adb84563d24c256a | waiting for score |

## B W-PL public intake

| File | Maker | LLM | ASR | Empty vs65/60 | Last ask | Timeouts@50 | Status |
|---|---|---|---|---:|---:|---:|---|
| outputs/public/v23-c2-c1178-alpha1-wpl-public.jsonl | B | C2-c1178 alpha1 | W-PL epoch4 | 59 | 101 | 0 | scored 47.54; adopted; two T4 CUDA OOM samples |

SHA256: 99a58c8a97eb46003c799354140c51a60d9a5712f7027f57825e377120e94d2c. A independently checked 634 rows, the file hash and B's official-kit validation receipt. At intake the score was pending; W-PL was subsequently adopted at47.54, as recorded below.

## B W-PL runtime note 2026-11-13T23:48:16.214763+07:00

634 kit-valid samples, empty59 vs65/60, no50s timeouts; two samples hit CUDA OOM on T4. ASR T4 max7.1633s/sample; mean1.9391123s. Max ASR/2.5 + same-sample LLM/tool T4 including overhead36.81127426s (>30s). Observed total/2.5 max15.37012219s assumes a2.5x speedup for the whole pipeline; two failed samples mean this is not a complete A30 timing verdict. User handoff complete; public score pending, adoption threshold46.28. No predictions repaired or rerun.

## B W-PL public score47.54 — 2026-11-14T00:03:01.589965+07:00

| File | LLM | ASR | User score | Gain over prior ASR best | Decision | Runtime caveat |
|---|---|---|---:|---:|---|---|
| outputs/public/v23-c2-c1178-alpha1-wpl-public.jsonl | C2-c1178 alpha1 | W-PL epoch4 | 47.54 | +1.56 | Adopted in B2A.asr_final/asr_for_eval; threshold46.28 | 59empty,0timeouts,2T4CUDAOOM; A30 latency not established |

Exact file SHA256: 99a58c8a97eb46003c799354140c51a60d9a5712f7027f57825e377120e94d2c. User supplied47.54000. Selection record: outputs/handoff/v22/asr-final-wpl-epoch4.json. Next ASR adoption threshold47.84; B8 remains conditional on its latency gate. A owns upload-next reranking and global BEST updates. No packaging.

## A F5 segment1 public handoff 2026-11-14T01:00:30.437206+07:00

Official kit validation passed for all634 samples. Measure the Friday final checkpoint against C2-c1178 with the recorded W-PM export. Empty reference65; last ask_missing_info reference101. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public |
|---|---|---|---:|---:|---:|---:|---|---|
| outputs/public/v23-f5-seg1-alpha1-wpm-e4-public.jsonl | F5-c1646 alpha1 | W-PM epoch4 | 64 | 64 | 0 | 9 | ce67bc8230ce0edfe7e8fd816d29fa5f57acdb4e70cafbede6b6a8dfce6ac4a1 | 49.68 (user report) |

## A F5 public score49.68 — 2026-11-14T01:05:36.777989+07:00

User reported49.68000 directly after the F5-seg1 handoff. F5-c1646 alpha1 + W-PM epoch4 is the highest reported public score: +3.70 versus C2-c1178 with the same W-PM export (45.98), +2.14 versus C2-c1178 + W-PL (47.54). File hash ce67bc8230ce0edfe7e8fd816d29fa5f57acdb4e70cafbede6b6a8dfce6ac4a1. 634 kit-valid rows,64empty,64last ask_missing_info,0timeouts@50;9 traces exceed30s. No private-test score is inferred. B2A.asr_final remains the launch-time ASR authority.

## B W-PM epoch6 public score 2026-11-14

| File | Maker | LLM | ASR | Empty | Timeouts | Public | Decision |
|---|---|---|---|---:|---:|---:|---|
| outputs/public/v23-c2-c1178-alpha1-wpm-e6-public.jsonl | B | C2-c1178 alpha1 | W-PM epoch6 | 60 | 0 | 47.06000 | Scored by user; +1.08 vs W-PM e4, -0.48 vs W-PL e4. Keep shipping W-PL e4; B4 uses W-PM4+2 epochs. Earlier pending entries for this file are superseded. |

## A F5 segment1 public handoff 2026-11-14T05:23:07.654561+07:00

Official kit validation passed for all634 samples. Measure the Friday final checkpoint with the recorded W-PL export. Empty reference65; last ask_missing_info reference101. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public |
|---|---|---|---:|---:|---:|---:|---|---|
| outputs/public/v23-f5-seg1-alpha1-wpl-e4-public.jsonl | F5-c1646 alpha1 | W-PL epoch4 | 56 | 69 | 0 | 14 | 724e0ad30b1f0edf46a4110e22bd475520d9e13a82123ce01cb3dbd8e8580e06 | awaiting user score |


## A intake of B all-clips W-PL public — 2026-11-14T08:55:17.154659+07:00

A verified all634 unique sample IDs, exact assembled prediction equality with the two source shards, prediction/trace hashes, and the official kit receipt (634 lines,0 schema errors). This measures all-clips W-PL against the existing C2-c1178 ASR reference47.54. It is not a new best until the user reports a score.

| File | Maker | LLM | ASR | Empty vs65/60 | Last ask vs101 | Timeouts@50 | Over budget@30 | Public |
|---|---|---|---|---:|---:|---:|---:|---|
| outputs/public/v23-c2-c1178-alpha1-wpl-all-public.jsonl | B | C2-c1178 alpha1 | W-PL all-clips epoch4 | 55 | 88 | 0 | 13 | waiting for score |

SHA256:d7f31e2273ff3ad14ee9510e56470850f3bfa69642f3419bf8847f0c7f7ea679. Three execution-error traces remain in the unchanged predictions. T4 maximum38.80s; A30 compliance is unmeasured. B owns ASR adoption at47.84 or above; current B2A.asr_final stays W-PL heldout-trained epoch4.

B8 timing/error supplement: `outputs/public/v23-c2-c1178-alpha1-wpl-all-public.jsonl` has55 empty,0 timeouts and3 T4 CUDA OOM execution errors. T4 ASR mean1.9564s/max5.7125s; component-scaled A30 estimate<=15.62s for631 completed samples only. No full A30 runtime proof. Pending user score; same-LLM adoption>=47.84.

| outputs/public/v23-c2-c1178-alpha1-wpl-all-public.jsonl | B | C2-c1178 alpha1 | W-PL all5036 epoch4 | 55 | 0 | 49.06000 | B8 user score49.06000;same-LLM ASR+1.52;ASR adopted;overall BEST49.68 unchanged;three T4 OOMs;earlier pending B8 rows superseded. |

B user budget update (2026-11-14T09:04:15.787847+07:00): exactly one portal upload remains on14November. Overall BEST49.68 is unchanged. A coordinates the remaining slot; B4 continues without a reserved portal submission.

## A F5-seg1 first A3 public handoff 2026-11-14T10:59:48.555938+07:00

Official kit validation passed for all634 samples. Measure the authorized A3 checkpoint with the recorded W-PL export. Empty reference65; last ask_missing_info reference101. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public |
|---|---|---|---:|---:|---:|---:|---|---|
| outputs/public/v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | F5-seg1-c1646 alpha1 | W-PL epoch4 | 53 | 60 | 0 | 14 | d0ea865071547f5da3501e29685c621901bc7247038d451107d3004a8ebcd2cc | 52.35000 (BEST; user report) |

## A F5 all-clips ASR public score 52.35000

User explicitly reported 52.35000 for `outputs/public/v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl`; SHA256 d0ea865071547f5da3501e29685c621901bc7247038d451107d3004a8ebcd2cc. 634 kit-valid samples, 53 empty, 60 final ask_missing_info, zero timeouts at50s and zero execution errors. Same-LLM ASR gain +2.67; same-ASR LLM gain +3.29. Fourteen T4 traces exceed30s; actual A30 timing is unmeasured. No public data used for training or per-sample tuning.


## upload next — v25.1 with v25.2 CN-4 rule, authoritative

Sunday list sent at 2026-11-14T23:46:19.905851+07:00: CN-1 F4-final and CN-2 F4syn-final are now scored54.46 and53.99; CN-3 F5 is now scored54.26; CN-4 F5syn remains pending and retains its slot because54.26>=53.46. Repeat at Sun07:30; replacement deadline Sun10:30. Receipt: outputs/handoff/v22/v251A-Sunday-upload-list.json.

This user-approved policy supersedes every earlier slot table and slot amendment below. Saturday has no uploads left; Sunday and Monday have five each. All files use the frozen W-PL all5036 e4 ASR and the memory fix. Only validated 634-row files are ready. Uploads and reported scores remain user actions. No file at least 97% identical to an already scored file receives a slot.

| Slot | Upload window (VN) | Candidate and current readiness | Purpose |
|---|---|---|---|
| CN-1 | Sun 00:05 if awake, otherwise on waking by08:00 | outputs/public/v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl — SCORED 54.46;34 empty;95 asks;0 timeouts@50;23 T4 samples>30s;C45.8991% identical to BEST | F4 / no SYNTH |
| CN-2 | Same; readiness order | outputs/public/v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl — SCORED 53.99;49 empty;68 asks;1 timeout@50;34 T4 samples>30s;C45.1104% identical to BEST | F4 / SYNTH |
| CN-3 | Sun now / on waking by08:00 | outputs/public/v24-f5-c00004554-final-alpha1-wpl-e4-742ac441-public.jsonl — SCORED 54.26;32 empty;92 asks;1 timeout@50;21 T4 samples>30s;C49.2114% identical to F4 BEST | F5 / no SYNTH; more training vs52.35 |
| CN-4 | Same; readiness order | F5syn-final c4846 — collected21:39; public submitted22:05 within30min; QUEUED at23:44; missed23:30 file target; private and challenge-group shared | F5 / SYNTH |
| CN-5 | Aim Sun10:30–11:30 | Top cell>52.35: its passing W2a child; else positive SYNTH effect: F5-S50; otherwise soup(F4,F4s), or soup(F5-c1646,F5-final) if ready | Steer W2b before12:00 |
| T2-1 | Mon on waking by07:30 | Best W2b final | Main final_llm candidate |
| T2-2 | Mon on waking by07:30 | D KB registered byMon00:00 with gates and C pass; otherwise next eligible file | Base training with cards |
| T2-3 | Mon on waking by07:30 | Best soup of the winning line: W2b seeds, else two highest-scored same-line checkpoints | Keep the soup when candidates exceed slots |
| T2-4 | Mon on waking by07:30 | Most different eligible remaining candidate versus T2-1..3: SYNTH W2b, D R/K2 registered by07:30, or runner-up continuation; use C pairwise matrix | Independent comparison |
| T2-5 | Held back | Before12:30: plausible late challenger>=final_llm+1.0 (late KB registered before11:30 eligible); else Docker-source file differing on>3 samples; if unused20:00, user's preferred unscored file | Late/reserve; last option cannot change Docker |

Sunday CN-1..3 are scored. Under v25.2 CN-4 is conditional, and F5-final54.26 meets its53.46 condition: keep F5syn-final. A missing file at10:30 loses its slot. Sunday reserve order: runner-up child, soup(F4,F4s), F5-S50, another passing child, F4-lr-half. At21:00 report unused slots and the next eligible file. Lists: Sat23:45, Sun07:30, Mon00:15 and07:00. W2b launches bySun12:00 even if CN-5 is late.

W2a F4syn-c: terminal pilot FAIL (A15273.2289 vs parent75.6809; required74.6809), collected 2026-11-14T23:55:11.286112+07:00. This child is ineligible; parent F4syn-final is still CN-2.

Read scores as main effects: line=mean(F4,F4syn)-mean(F5,F5syn); SYNTH=mean(F4syn,F5syn)-mean(F4,F5). Three finals are scored: F4=54.46, F4syn=53.99, F5=54.26. All three exceed52.35. F5 continuation gains1.91 over its same-line baseline. The no-SYNTH recipe contrast F4-F5 is0.20; the only complete SYNTH pair is F4syn-F4=-0.47. Both differences are within the1.0 selection tie band. The two-line main effects require F5syn. F4 remains numeric TOP and the provisionally trusted line, without proof of statistical superiority; final_llm is not selected. CN-4 remains F5syn because54.26>=53.46 under v25.2. CN-5 remains the passing F4-c child after terminal collection. Sunday has two slots left, assuming no unreported uploads.

| Evidence | W2b decision |
|---|---|
| A cell>=55.35 | Trust that cell; TOP=cell; write A2B.best_llm_now |
| Top cell above52.35 by<3.0 and same-line sibling also above52.35 | Trust that line; TOP=top cell |
| Top cell above52.35 by<3.0 and sibling below52.35 | Undecided; run both lines |
| All four below52.35 | No further continuation; apply V5 rows2–3 |
| SYNTH effect>=+1.5 / <=-1.5 / between | All W2b arms use SYNTH / none / one with and one without |

Final choice Mon09:00, latest10:00, from publicly scored files only. Within1.0 of the highest, prefer a line with at least two files above the previous BEST, then soup, then SYNTH new-app data, then fewer T4 samples>30s. Cards require>=1.0 above best no-cards. Keep the earlier BEST if nothing beats it. S2 requires>=52.85. Late challenger requires>=final_llm+1.0 beforeMon12:30. Keep every running job; v25.1 permits one identical duplicate of each named queued F5 job, not a restart.

Current highest public score is F4-c6188 alpha1 + W-PL all5036e4,54.46 (+2.11 over prior BEST52.35);34 empty;95 final asks;0 timeouts@50;23 T4 samples>30s. F4syn-final53.99 (+1.64) corroborates the F4 line; both are inside the1.0 final tie band. Prior C comparisons below still name the52.35 reference; refreshed diffs requested. Sunday2 slots used,3 remain; Monday5 remain. Soup(F4,F4s) is a ready reserve,32 empty;93 asks;0 timeouts;24 samples>30s;C46.2145% identical to BEST and71.6% toF4-final.


| File | Maker | LLM | ASR | Empty | Timeouts | Public | Evidence |
|---|---|---|---|---:|---:|---|---|
| outputs/public/v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | B | F5-c1646 alpha1 | W-PM all5036 epoch6 | 59 (vs53 current BEST, same F5) | 0 | pending | B4;validated memoryfix;T4 max 44.98s;95e3ac7196e4f530138d0158ffa11480619a7b33117c73193e430d4a559b5f21 |

## v24 B4 evidence supplement

The complete B4 file remains outside the upload ranking because its 59 empties exceed B’s same-LLM threshold of 50. C’s aggregate comparison is descriptive and supplies no public score.

| File | LLM | ASR | Empty vs 53 | Final asks vs 60 | Timeouts@50 | T4 >30 s | SHA256 | C diff vs BEST |
|---|---|---|---:|---:|---:|---:|---|---|
| outputs/public/v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | F5-c1646 alpha1 | W-PM all5036 e6 | 59 (+6) | 63 (+3) | 0 | 23 | 95e3ac7196e4f530138d0158ffa11480619a7b33117c73193e430d4a559b5f21 | 58.6751% identical; new apps 49.5122% |


## Historical v25 amendment — superseded by v25.1

This supersedes conflicting v24 slot rows above. CN-1/F5-final, CN-2/F5syn-final and CN-3/F4-final are unchanged. Every contested slot prioritizes the largest plausible public gain over BEST, then evidence that changes the next training or packaging choice. Decisions are recorded in A2D.json; no candidate is ready until its actual file and required evidence exist.

| Slot | Priority and fallback |
|---|---|
| CN-4 | Same; readiness order | F5syn-final c4846 — collected21:39; public submitted22:05 within30min; QUEUED at22:58; private and challenge-group shared | F5 / SYNTH |
| CN-5 | Best among winning-line W2a child, D K1, and B ASR using the same LLM with empties<=50. |
| T2-3 | D best Sunday-wave file registered by Monday07:30; otherwise second W2b final or remaining B ASR file. |

Final selection Monday09:00 (latest10:00) includes A and D candidates. Copy any winning cards contract delta into A2B.final_llm. A challenger at least1.0 above final_llm before Monday12:30 is handed to B immediately as final_llm_late; B decides whether sealing and verification can finish by18:00.


## Historical v25 KB slot amendment — superseded by v25.1 — 2026-11-14T15:09:26.837970+07:00

The user reserves T2-2 (Monday00:05) for lane D KB if registered in D2A.candidates by Monday00:00. The best A soup moves to T2-5. This supersedes prior soup reservations for T2-2. Account acc5 transfers to D only after collecting its current D5 control; no further A job may use it. All file gates and the final selection rule remain unchanged. Decisions are recorded in A2D.slot_decisions.


| File | Maker | LLM | ASR | Empty | Timeouts | Public | Evidence |
|---|---|---|---|---:|---:|---|---|
| outputs/public/v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | B | F5-c1646 alpha1 | W-PL lowLR e6 | 55 vs53 | 0 | 73.1861% identical to BEST; no scored near-duplicate | ec917e5606c5f9ef40ec52ed3f5cfd4de70a76694012401981f2e729c7288753 |

## Historical CN-4 fallback — superseded by v25.1

Lane D reports K-P1 failed and K0/K-P2 closed in D2A.account_request. CN-4 therefore follows the existing fallback: F4syn-final if CN-2 beats CN-1; otherwise uniform soup(F4-final,F4s-final). The public scores and all complete-file gates remain pending. No public score is inferred from the pilot.


## Historical v25 CN-5 availability — superseded by v25.1

Lane D reports K1 closed after K-P1 failed. B closed ASR experiments: W-PM all5036 e6 has59 empties and W-PL lowLR e6 has55, both above the authorized50-empty slot threshold. CN-5 therefore currently awaits the winning-line W2a child; no new public score is available.

| File | LLM | ASR | Empty vs53 | Final asks vs60 | Timeouts@50 | T4 >30s | SHA256 | C comparison |
|---|---|---|---:|---:|---:|---:|---|---|
| outputs/public/v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | F5-c1646 alpha1 | W-PL lowLR e6 | 55 (+2) | 64 (+4) | 0 | 21 | ec917e5606c5f9ef40ec52ed3f5cfd4de70a76694012401981f2e729c7288753 | 73.1861% identical to BEST; new-app identity67.8049%; unscored |

## A F4 final v24 public handoff 2026-11-14T20:24:21.586628+07:00

Official kit validation passed for all634 samples. Measure the exact collected final checkpoint with the recorded W-PL export. Empty reference53; last ask_missing_info reference60. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public | C diff vs BEST |
|---|---|---|---:|---:|---:|---:|---|---|---|
| outputs/public/v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | F4-c6188 alpha1 | W-PL epoch4 | 34 | 95 | 0 | 23 | 739e6c3e5a6429e3451946691cee584a87aa0c8857b3c406b1b45983bcf9a3fb | 54.46 (user reported) | 45.8991% identical to BEST; new apps43.6585%; max49.3691% across13 scored files |

## A soup-F4-F4s final v24 public handoff 2026-11-14T20:57:23.993012+07:00

Official kit validation passed for all634 samples. Measure the exact collected final checkpoint with the recorded W-PL export. Empty reference53; last ask_missing_info reference60. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public | C diff vs BEST |
|---|---|---|---:|---:|---:|---:|---|---|---|
| outputs/public/v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | soup(F4-c6188,F4s-c5904) alpha1 | W-PL epoch4 | 32 | 93 | 0 | 24 | edd551333032735a2e3d7386e901e0ced8e014a571d11fbf620ad162148087c5 | awaiting user score | 46.2145% identical to BEST; no scored near-duplicate |

## A F4syn final v24 public handoff 2026-11-14T21:58:02.943931+07:00

Official kit validation passed for all634 samples. Measure the exact collected final checkpoint with the recorded W-PL export. Empty reference53; last ask_missing_info reference60. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public | C diff vs BEST |
|---|---|---|---:|---:|---:|---:|---|---|---|
| outputs/public/v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | F4syn-c6308 alpha1 | W-PL epoch4 | 49 | 68 | 1 | 34 | 01d9e81337ddf028f6473d177678c4a26db9ff97dca35e02fcd0aa1bbd274d7a | 53.99 (user reported) | C45.1104% identical to BEST |

## A F4-lr-half final v24 public handoff 2026-11-14T22:19:34.517211+07:00

Official kit validation passed for all634 samples. Measure the exact collected final checkpoint with the recorded W-PL export. Empty reference53; last ask_missing_info reference60. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public | C diff vs BEST |
|---|---|---|---:|---:|---:|---:|---|---|---|
| outputs/public/v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | F4-lr-half-c2752 alpha1 | W-PL epoch4 | 46 | 81 | 0 | 24 | 07bffeb222f4172f64202ee640a371d22e46633f7643ea459d802217b1c66258 | awaiting user score | 46.3722% identical to BEST; no scored near-duplicate |

## Sunday F4 pair scored — v25.1

User reported at 2026-11-15T00:06:27.710699+07:00: CN-1 F4-final54.46, CN-2 F4syn-final53.99, in the delivered order. Exact local files and validation hashes verified; portal bytes not independently observed. Gains against the fixed52.35 baseline: +2.11 and +1.64. F4 pair mean54.225; SYNTH contrast within F4=-0.47. Only one of the two planned pairs is scored, so the line main effect, SYNTH main effect and F5-final training effect remain unestimated. The v25.1 sibling rule supports F4 as the provisional line and F4-c as CN-5 priority. Neither statistical superiority over F5-final nor a harmful SYNTH effect is established. The two F4 files are tied under the1.0 final band; highest numeric score is not the final Docker selection. Evidence: outputs/handoff/v22/v251A-Sunday-effects.json.

## A F5 final v24 public handoff 2026-11-15T00:12:19.729729+07:00

Official kit validation passed for all634 samples. Measure the exact collected final checkpoint with the recorded W-PL export. Empty reference53; last ask_missing_info reference60. The 30-second count is a trace diagnostic, not a public score.

| File | Checkpoint | ASR | Empty | Last ask_missing_info | Timeouts@50 | Over budget@30 | SHA256 | Public | C diff vs BEST |
|---|---|---|---:|---:|---:|---:|---|---|---|
| outputs/public/v24-f5-c00004554-final-alpha1-wpl-e4-742ac441-public.jsonl | F5-c4554 alpha1 | W-PL epoch4 | 32 | 92 | 1 | 21 | dbbfbd0cc7dccad53d77493bcfa7e6a3617cf05a7f34cdbfe03955bea4d38e15 | 54.26 (user reported) | 49.2114% identical to F4 BEST; new apps42.9268%; label-free |


## Sunday CN-3 F5-final scored54.26 — 2026-11-15T00:20:15.687705+07:00

User explicitly associated54.26000 with CN-3 F5-final. The local634-row file hash matches its retained official-kit validation; portal bytes were not independently observed. F5 continuation improves over F5-c1646 with the same frozen ASR by1.91 points (52.35 to54.26). All three scored finals exceed52.35. F4-final remains numeric BEST54.46, only0.20 above F5-final; the recipe comparison is unresolved. The only complete SYNTH pair remains F4syn-F4=-0.47; neither the overall SYNTH effect nor the two-line main effect is estimable without F5syn. Under v25.2,54.26>=53.46 retains F5syn-final in CN-4; CN-5 remains F4-c after passing-pilot verification and terminal collection. Sunday has two uploads left, assuming no unreported uploads. The1.0 tie band contains all three files; no final Docker choice or private-test gain is established. Evidence: outputs/handoff/v22/v251A-Sunday-effects.json.


## [D] v26 F4 all-flags cap3 measurement — v26d-f4-public-all-02

Measured 2026-11-15T03:52:29.464294+07:00. NOT READY FOR UPLOAD: exact A152 delta -1.0034556087187667 fails the -1.0 floor;54 T4 samples exceed27.5s versus38, exceeding the allowed increase10. Official kit validation passes634/634 and timeouts@50=0. No deliverable was copied to outputs/public. Candidate bytes remain under work/v26d/public/v26d-f4-public-all-02/public.jsonl; SHA256 fabc198f074e57f999202b54a83bd23a3c6ba6bbe18b30521a8f1c770e876d5f. Matching cap1 public and A152 reruns were triggered; no public score is inferred.

| [D] Measurement | Empty-read samples/calls | Empty-then-ask | Read-only stops | Final asks | Recovery fired/nonempty | T4 >27.5s | Timeouts@50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F4-final baseline | 56/66 | 29 | 75 | 95 | 0/0 | 38 | 0 |
| F4 all-flags cap3 | 52/75 | 21 | 61 | 87 | 40/24 | 54 | 0 |

C's reproducible empty-then-ask baseline29 supersedes the earlier unreproduced32. Spurious-write proxy342 versus310 (+32) is reported for independent C review; it is a label-free warning, not a public score or an added delivery gate. Counter report: work/v26d/public/v26d-f4-public-all-02/counters.json. Exact gates and source/config binding: work/v26d/public/v26d-f4-public-all-02/delivery-gates.json.


## [D] v26 F4 recovery-only cap3 ready — v26d-f4-public-recovery-03

Ready 2026-11-15T04:21:51.361732+07:00, as the v26-D CN-5 recovery-only reserve. Exact F4-c6188 alpha1 + W-PL all5036e4; recover_empty_search=true, date_table=false, untranslated_fallback=false, max_recovery_calls=3. File: outputs/public/v26d-f4-public-recovery-03-public.jsonl. SHA256 d21f75e008baa7c99d6357a029349f54740f82ef464e16cf9dde7ca17955dabd. Official kit validator passes634/634; source/config binding and C controller GO453ae9f1 verified. Raw version1 Kaggle metadata confirms NvidiaTeslaT4. A15288.4336788942052 versus off88.19444444444446, delta+0.23923444976074393. No portal upload or public score is claimed; no final F5/G1 flags are selected.

| [D] Measurement | Empty-read samples/calls | Empty-then-ask | Read-only stops | Final asks | Recovery fired/nonempty | T4 >27.5s | Timeouts@50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F4-final baseline | 56/66 | 29 | 75 | 95 | 0/0 | 38 | 0 |
| F4 recovery-only cap3 | 56/83 | 18 | 69 | 83 | 43/26 | 45 | 0 |

The slow-count increase is7, within10. No recovery-cap1 rerun is triggered for this candidate. Spurious-write proxy338 versus310 (+28) is a lexical warning submitted to C, not an added gate or measured public error rate. Complete gate/binding receipt: outputs/handoff/v22/v26D-recovery-public-ready.json. All-flags cap3 remains NO-GO; its required cap1 pair is still running.


## [D] v26 F4 all-flags cap1 NO-GO — v26d-f4-public-all-cap1-01

Measured 2026-11-15T05:55:48.425636+07:00. Exact F4-c6188 alpha1 + W-PL all5036e4; all three flags enabled, max_recovery_calls=1; controller453ae9f1. Staged only: work/v26d/public/v26d-f4-public-all-cap1-01/public.jsonl. SHA256 d076cbe1eb0a97f7ac40016f642a7aead30deba22c7c4a7f8600d67d012feaa8. Official kit validator passes634/634. A15287.19098883572569 versus88.19444444444446, delta-1.0034556087187667: FAIL. T4 slow63 versus38 (+25): FAIL. No deliverable, portal upload, public score or slot reassignment.

| [D] Measurement | Empty-read samples/calls | Empty-then-ask | Read-only stops | Final asks | Recovery fired/nonempty | T4 >27.5s | Timeouts@50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F4-final baseline | 56/66 | 29 | 75 | 95 | 0/0 | 38 | 0 |
| F4 all-flags cap1 | 52/75 | 25 | 64 | 91 | 32/17 | 63 | 0 |

Spurious-write proxy331 versus310 is a lexical warning, not an added gate. Cap1 was already applied; no identical rerun is queued. C exact binding/counter review requested. Evidence: outputs/handoff/v22/v26D-all-cap1-public-result.json. Recovery-only cap3 remains the previously announced eligible CN-5 reserve.


## [D] CN-4 reassignment — user-approved recovery-only

At 2026-11-15T09:48:17.886742+07:00, the user explicitly selected the previously reviewed recovery-only file for CN-4. Job v26d-f4-public-recovery-03; file outputs/public/v26d-f4-public-recovery-03-public.jsonl; SHA256 d21f75e008baa7c99d6357a029349f54740f82ef464e16cf9dde7ca17955dabd. This supersedes only the earlier CN-5 reserve allocation. The file, original controller453ae9f1, recovery=true/date=false/fallback=false/cap3, retained validator and all measurement receipts are unchanged. C delivery GO remains bound to this exact file; all specified gates pass. T4 samples over30s: 28 versus baseline23; over27.5s45 versus38. No duplicate measurement is added. CN-5 is unselected pending the CN-4 score and D4 decision; no portal upload or public score is recorded. D3 is complete with the explicit user-approved fallback. Handoff: outputs/handoff/v22/v26D-CN4-recovery-user-handoff.json. Pending jobs and other D4/D5 work retain the prior user pause.


## [D] CN-4 public score — 55.62000

At 2026-11-15T09:51:38.243291+07:00, the user reported55.62000 immediately after the CN-4 recovery-only handoff. Bound job v26d-f4-public-recovery-03; file outputs/public/v26d-f4-public-recovery-03-public.jsonl; SHA256 d21f75e008baa7c99d6357a029349f54740f82ef464e16cf9dde7ca17955dabd; controller453ae9f1, recovery=true/date=false/fallback=false/cap3. The score is user-reported, not independently retrieved from the portal. Gain versus the exact F4 flags-off public54.46 is+1.16000. This exceeds the v26-D D4 threshold55.5, so CN-5 requires the best eligible refinement; no refined candidate is selected yet. Record: outputs/public/v26d-f4-public-recovery-03-public.score.json. This adds the newly reported score, not another measurement. Pending job execution remains paused; final G1/F5 flags and the controller freeze remain unselected.


## [D] F5 recovery cap3 — delivery NO-GO

2026-11-15T10:29:26.526262+07:00: v26d-f5-public-recovery-01, original controller453ae9f1, recovery=true/date=false/fallback=false/cap3. Validator634/634; empty-read samples/calls47/82 vs F4 56/66; empty-then-ask7 vs29; read-only stops57 vs75; final asks86 vs95; recovery fired/nonempty37/22 vs0/0; T4 >27.5s50 vs38; timeouts@50=1 vs0. A15289.69369446343131 vs matched F5 off89.2152255639098, delta+0.4784688995215163. Delivery NO-GO: public timeout and slow gates fail. Proxy346 vs310 is a warning only; missing trace/ASR fields belong to the watchdog sample. Exact public SHA256 91c363ebbb8a189c814158e49eb768f43b19db127de355840f28fbafb3ed3013. Matching original-source cap1 A152/public are sealed; C completed-measurement review requested. No upload or public score.

[D] F5 recovery cap3 over30 supplement: retained634 traces give30 T4 samples over30s versus F4 baseline23; same job/file/gates, no new measurement. Receipt: outputs/handoff/v22/v261D-F5-recovery-public-NOGO.json.


## [V27] Sunday collected wave 2026-11-15T14:23:08.291574+07:00

One row per measured file. G1 counters use the exact F4 recovery+date reference; D counters use CN4. All raw shard bytes, source/config bindings, kit634/634 and counts were independently rederived. A152 deltas are unrounded; mid A152 remains pending. No public correctness labels or public scores are inferred.

| Job | File | SHA256 | Empty→ask | Read-only | Write proxy | T4>27.5s | Timeout50 | A152 delta | Checker | Public score | Receipt |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| [V27] v26a-g1a-first-public-01 | work/v27/public/v26a-g1a-first-public-01/public.jsonl | 304022e26546e718a4c1b20dfbfd79143cbac72e329d4b7a62d863ff23840516 | 10 | 70 | 346 | 56 | 0 | 2.7977139819244883 | GO (v27.3 delivery) | unscored | outputs/handoff/v22/C/v27C-v26a-g1a-first-public-01-delivery-v273.json |
| [V27] v26a-g1a-mid-public-01 | work/v27/public/v26a-g1a-mid-public-01/public.jsonl | b70e7b263538585b3d9c3c587ecdd9319e987cb89e90f848f1cfdd837162ffbb | 7 | 65 | 348 | 56 | 0 | 2.7977139819244883 | GO (v27.3 delivery) | 56.0 | outputs/handoff/v22/C/v27C-v26a-g1a-mid-public-01-delivery-v273.json |
| [V27] v26a-g1b-first-public-01 | work/v27/public/v26a-g1b-first-public-01/public.jsonl | 5398a5303d1af965de3776acedc8a49a608d3d09650831fed80030200db14f8f | 9 | 66 | 354 | 60 | 0 | 2.000930356193507 | GO (v27.3 delivery) | unscored | outputs/handoff/v22/C/v27C-v26a-g1b-first-public-01-delivery-v273.json |
| [V27] v26a-g1c-first-public-01 | work/v27/public/v26a-g1c-first-public-01/public.jsonl | 1b98ec55c6979a4a941bd026b1b4c0af3c4e3d2114ac79b86f188dd40be4f688 | 4 | 76 | 352 | 49 | 0 | 1.5643274853801188 | GO (v27.3 delivery) | unscored | outputs/handoff/v22/C/v27C-v26a-g1c-first-public-01-delivery-v273.json |
| [V27] v26a-g1d-first-public-01 | work/v27/public/v26a-g1d-first-public-01/public.jsonl | daef9c3fddc2e085b37c000dc8613ac548b63dd4008f23f28fde99da9be1a5e0 | 2 | 67 | 366 | 69 | 1 | 1.3549498746867101 | GO (v27.3 delivery) | 57.65 | outputs/handoff/v22/C/v27C-v26a-g1d-first-public-01-delivery-v273.json |
| [V27] v26a-g1e-first-public-01 | work/v27/public/v26a-g1e-first-public-01/public.jsonl | 52c44e9768059dd272a4e9c16cee0caa69688b784bcaf347e10fca86f96979fd | 6 | 64 | 374 | 62 | 1 | 0.5738304093567166 | GO (v27.3 delivery) | unscored | outputs/handoff/v22/C/v27C-v26a-g1e-first-public-01-delivery-v273.json |
| [V27] v26a-g1f-first-public-01 | work/v27/public/v26a-g1f-first-public-01/public.jsonl | bb5d76a46e16630adbbe45256cc945a5d0287a1a54bdd2d95d74f44aa7fb51c8 | 5 | 67 | 377 | 66 | 2 | -0.7339845826687821 | GO (v27.3 delivery) | unscored | outputs/handoff/v22/C/v27C-v26a-g1f-first-public-01-delivery-v273.json |
| [V27] v26d-f4-public-recovery-date-01 | work/v27/public/v26d-f4-public-recovery-date-01/public.jsonl | 323fe1f59be6b4d7159cb68e1703ef3bf88582332ea14d3d06374b542dcd0ea0 | 21 | 61 | 342 | 49 | 0 | -1.0034556087187667 | NO-GO (v27.3 delivery) | unscored | outputs/handoff/v22/C/v27C-v26d-f4-public-recovery-date-01-delivery-v273.json |
| [V27] v26d-f4-public-token-recovery-01 | work/v27/public/v26d-f4-public-token-recovery-01/public.jsonl | f3102900535a7c256c1c41dd77b085b0f4a1e922f7996036baa029e431b4e834 | 11 | 72 | 344 | 43 | 0 | 0.23923444976074393 | GO (v27.3 delivery) | 55.6 | outputs/handoff/v22/C/v27C-v26d-f4-public-token-recovery-01-delivery-v273.json |
| [V27] v26d-f5-public-recovery-cap1-01 | work/v27/public/v26d-f5-public-recovery-cap1-01/public.jsonl | 6649af16b27fd8b98e8832b574fa0dfc2950a5a087e5c021f0ff8a9a3e6ba5d9 | 8 | 59 | 340 | 51 | 1 | 0.4784688995215163 | GO (v27.3 delivery) | unscored | outputs/handoff/v22/C/v27C-v26d-f5-public-recovery-cap1-01-delivery-v273.json |
| [V27] v26d-f5-public-recovery-date-v27-01 | work/v27/public/v26d-f5-public-recovery-date-v27-01/public.jsonl | 7abf64b0b067625cff05eec4e6eb6e51e0fee0d25ad8fe0cf436afbbe3253ed8 | 9 | 60 | 344 | 63 | 0 | reference | GO reference only | not for submission | outputs/handoff/v22/C/v27C-F5-matched-reference-public.json |


[V27.4/v27.5] Only three reviewer files were submitted: G1d-first57.65, G1a-mid56.00, F4 token-recovery55.60. Budget27/30 remains. Six held files are not delivery requests. Timing counts grant no Docker approval. Raw score/file/stack bindings: C/v27C-public-score-bindings.json.


## [V27.4] User-reported public scores 2026-11-15 18:12–18:13 VN (portal screenshot; recorded by reviewer)
| Job | SHA256 | Public score | vs BEST 55.62 |
|---|---|---:|---:|
| v26d-f4-public-token-recovery-01 | f3102900535a7c256c1c41dd77b085b0f4a1e922f7996036baa029e431b4e834 | 55.60 | -0.02 |
| v26a-g1a-mid-public-01 | b70e7b263538585b3d9c3c587ecdd9319e987cb89e90f848f1cfdd837162ffbb | 56.00 | +0.38 |
| v26a-g1d-first-public-01 | daef9c3fddc2e085b37c000dc8613ac548b63dd4008f23f28fde99da9be1a5e0 | **57.65 NEW BEST** | +2.03 |
Budget: 3/30 used (PUBLIC-BUDGET.md). Implications in codex-v27-single.md [v27.5].


## [V27] Final public wave — independently checked under §P

| Job | File | SHA256 | Empty→ask | Read-only | Write proxy | T4>27.5s | Timeout50 | A152 delta | Delivery | Public score | Receipt |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| [V27] v26a-g1b-final-public-01 | work/v27/public/v26a-g1b-final-public-01/public.jsonl | a4caa566939ede63b54abb554ee08f44a0bb35e542b26f88732bcdb6036dfba1 | 7 | 63 | 355 | 62 | 0 | 4.491959064327446 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-g1b-final-public-01-delivery-v277.json |
| [V27] v26a-g1d-final-public-01 | work/v27/public/v26a-g1d-final-public-01/public.jsonl | 904a3506471bd490169584c6bed48fae6506fa5f0f51818eab6860a1add664bf | 4 | 65 | 357 | 64 | 0 | 3.3545511506037684 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-g1d-final-public-01-delivery-v277.json |
| [V27] v26a-g1a-final-public-01 | work/v27/public/v26a-g1a-final-public-01/public.jsonl | 50d0874c8ed6bd10b5c21dd43cff18ebaff0cba987444b87224ca0dceff7728a | 8 | 61 | 351 | 66 | 3 | 5.095029239766049 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-g1a-final-public-01-delivery-v277.json |
| [V27] v26a-g1c-final-public-01 | work/v27/public/v26a-g1c-final-public-01/public.jsonl | 5003db4d8905b6cfce026291c73df3040c193c19638f1a40858b7fce0c382b02 | 5 | 58 | 369 | 59 | 0 | 4.62985114300902 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-g1c-final-public-01-delivery-v277.json |
| [V27] v26a-soup-g1a-g1b-public-02 | work/v27/public/v26a-soup-g1a-g1b-public-02/public.jsonl | 916b19f386d7082a4ee6f47a12e0456a509e10488697c0120a2f0a5741cfba2a | 8 | 57 | 356 | 60 | 0 | 5.533625730994132 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-soup-g1a-g1b-public-02-delivery-v277.json |
| [V27] v26a-g1d-c1440-public-01 | work/v27/public/v26a-g1d-c1440-public-01/public.jsonl | b046c68f9a8a97a7b8792bc2471ff24b44b6c39fa2a08a69aa42d984e0473db8 | 3 | 69 | 350 | 64 | 1 | 3.054511278195463 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-g1d-c1440-public-01-delivery-v277.json |
| [V27] v26a-g1f-final-public-01 | work/v27/public/v26a-g1f-final-public-01/public.jsonl | ebbc9a650eda77a2534980e9b197f3010d329ad5214cc8b3b67d31c6b96fef9f | 5 | 63 | 365 | 69 | 2 | 3.862307283359911 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-g1f-final-public-01-delivery-v277.json |
| [V27] v26a-soup-g1a-g1c-public-02 | work/v27/public/v26a-soup-g1a-g1c-public-02/public.jsonl | 786d71965bd0a4e61381ec3e64604cbdc74bc801aafb78058524207d5f156422 | 5 | 59 | 359 | 60 | 1 | 5.497076023391799 | NO-GO (§P) | unscored | outputs/handoff/v22/C/v27C-v26a-soup-g1a-g1c-public-02-delivery-v277.json |


## [V27B] v27.9 takeover — 2026-11-15 22:02:49 VN
The eight reviewer files in outputs/public/v27.9-nop-ngay/ were already handed. Their older delivery holds above are superseded by v27.9 section P; raw binding checker GO and kit validation remain required. No new score or submission confirmation has been reported to lane B. BEST stays 57.65 G1d-first. Sun remaining12/12; Mon20/20. Timing is a swap gate, not a public handoff gate.

[V27B] 2026-11-15T22:08:25.525886+07:00: user confirms none of reviewer01–08 submitted; they will identify later submissions. Sun12/12, Mon20/20; no new scores.


## [V27B] Checked handoff 2026-11-15T22:24:10.879282+07:00
| Job | File | SHA256 | Empty→ask | Read-only | Write proxy | T4>27.5 | Timeout50 | A152 basis/delta | Checker | Public score |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| [V27B] v26a-g1g-first-public-01 | outputs/public/v27.9-nop-tiep/09-g1g-first.jsonl | b05ff93c1133edf47b795999753f61a1ab9f94d54f4e7c7e7cedde1017d2dc81 | 3 | 66 | 362 | 59 | 2 | PILOT_PASS 1.7167919799498748 | GO (outputs/handoff/v22/C/v27C-v26a-g1g-first-public-01-delivery-v279-r01.json) | Unscored; not charged |
Public handoff follows v27.9 section P. Timing is recorded only as a ship gate. No portal submission or score is inferred.


## [V27B] Corrected user score batch 2026-11-15T22:32:32.225860+07:00
User corrected chronological order to06→04→05→08→07. Prior verbal mapping08→07→06→05→04 is void.

| File | Job | Submitted VN | SHA256 | Public | Delta vs57.65 | Timeouts50 | T4>27.5 | A152 delta |
|---|---|---|---|---:|---:|---:|---:|---:|
| 06-g1a-final.jsonl | [V27B] v26a-g1a-final-public-01 | 2026-11-15T22:25:12+07:00 | 50d0874c8ed6bd10b5c21dd43cff18ebaff0cba987444b87224ca0dceff7728a | 55.83 | -1.82 | 3 | 66 | 5.095029239766049 |
| 04-soup-g1a-g1c.jsonl | [V27B] v26a-soup-g1a-g1c-public-02 | 2026-11-15T22:25:41+07:00 | 786d71965bd0a4e61381ec3e64604cbdc74bc801aafb78058524207d5f156422 | 56.68 | -0.97 | 1 | 60 | 5.497076023391799 |
| 05-g1c-final.jsonl | [V27B] v26a-g1c-final-public-01 | 2026-11-15T22:26:10+07:00 | 5003db4d8905b6cfce026291c73df3040c193c19638f1a40858b7fce0c382b02 | 56.01 | -1.64 | 0 | 59 | 4.62985114300902 |
| 08-g1f-final.jsonl | [V27B] v26a-g1f-final-public-01 | 2026-11-15T22:26:28+07:00 | ebbc9a650eda77a2534980e9b197f3010d329ad5214cc8b3b67d31c6b96fef9f | 56.65 | -1.00 | 2 | 69 | 3.862307283359911 |
| 07-g1b-final.jsonl | [V27B] v26a-g1b-final-public-01 | 2026-11-15T22:27:15+07:00 | a4caa566939ede63b54abb554ee08f44a0bb35e542b26f88732bcdb6036dfba1 | 55.52 | -2.13 | 0 | 62 | 4.491959064327446 |
User-authoritative balance: Sun8/12, Mon20/20. No file meets58.15; BEST57.65 remains; LB2A unchanged.


## [V27B] Checked handoff 2026-11-15T22:51:28.051667+07:00
| Job | File | SHA256 | Empty→ask | Read-only | Write proxy | T4>27.5 | Timeout50 | A152 basis/delta | Checker | Public score |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| [V27B] v26a-soup-g1d-first-final-public-01 | outputs/public/v27.9-nop-tiep/10-soup-g1d-first-final.jsonl | 5aa6e97321ca926d29181b4a0c7e15612c095cfb3a846b905ca05684793e1689 | 4 | 64 | 362 | 64 | 3 | MEASURED 3.2189849624059974 | GO (outputs/handoff/v22/C/v27C-v26a-soup-g1d-first-final-public-01-delivery-v279-r01.json) | Unscored; not charged |
Public handoff follows v27.9 section P. Timing is recorded only as a ship gate. No portal submission or score is inferred.


## [V27B] User submission queue 2026-11-15T22:57:06.788987+07:00
Files01/02/03/09/10 are user-queued for submission; reserve them and prepare only two additional Sunday files. No new public score or portal submission timestamp was supplied. Exact file hashes: `outputs/public/v27lb-user-queue-20261115-2255.json`. Monday20 unchanged.


## [V27B] Last two Sunday handoffs 2026-11-15T23:15:22.304077+07:00
| File | Job | SHA256 | A152 basis | Timeout50 | T4slow | Checker | Score |
|---|---|---|---|---:|---:|---|---|
| outputs/public/v27.9-nop-tiep/11-f5-recovery-date.jsonl | v26d-f5-public-recovery-date-v27-01 | 7abf64b0b067625cff05eec4e6eb6e51e0fee0d25ad8fe0cf436afbbe3253ed8 | The explicitly requested F5 baseline itself; delta0 is an identity, not an improvement. | 0 | 63 | GO outputs/handoff/v22/C/v27C-v26d-f5-public-recovery-date-v27-01-delivery-v279-r01.json | Unreported |
| outputs/public/v27.9-nop-tiep/12-g1c-first.jsonl | v26a-g1c-first-public-01 | 1b98ec55c6979a4a941bd026b1b4c0af3c4e3d2114ac79b86f188dd40be4f688 | Exact earlier date-only pilot PASS permitted by v27.9 section P | 0 | 49 | GO outputs/handoff/v22/C/v27C-v26a-g1c-first-public-01-delivery-v279-r01.json | Unreported |


## [V27B] Last two Sunday scores 2026-11-15T23:30:02.475476+07:00

| File | Job | SHA256 | Public | Delta vs57.65 | Timeout50 | T4slow |
|---|---|---|---:|---:|---:|---:|
| outputs/public/v27.9-nop-tiep/11-f5-recovery-date.jsonl | v26d-f5-public-recovery-date-v27-01 | 7abf64b0b067625cff05eec4e6eb6e51e0fee0d25ad8fe0cf436afbbe3253ed8 | 55.69 | -1.96 | 0 | 63 |
| outputs/public/v27.9-nop-tiep/12-g1c-first.jsonl | v26a-g1c-first-public-01 | 1b98ec55c6979a4a941bd026b1b4c0af3c4e3d2114ac79b86f188dd40be4f688 | 55.93 | -1.72 | 0 | 49 |
User-reported scores; portal timestamps unspecified. No remaining unallocated Sunday slots; five queued reservations unchanged. BEST57.65 and LB2A unchanged.


## [V27B] Five reserved-file scores 2026-11-15T23:40:13.866069+07:00

| File | Job | SHA256 | Public | Delta vs57.65 | Timeout50 | T4slow |
|---|---|---|---:|---:|---:|---:|
| outputs/public/v27.9-nop-ngay/01-g1d-final.jsonl | v26a-g1d-final-public-01 | 904a3506471bd490169584c6bed48fae6506fa5f0f51818eab6860a1add664bf | 58.14 | +0.49 | 0 | 64 |
| outputs/public/v27.9-nop-ngay/02-g1d-c1440.jsonl | v26a-g1d-c1440-public-01 | b046c68f9a8a97a7b8792bc2471ff24b44b6c39fa2a08a69aa42d984e0473db8 | 57.72 | +0.07 | 1 | 64 |
| outputs/public/v27.9-nop-ngay/03-soup-g1a-g1b.jsonl | v26a-soup-g1a-g1b-public-02 | 916b19f386d7082a4ee6f47a12e0456a509e10488697c0120a2f0a5741cfba2a | 55.67 | -1.98 | 0 | 60 |
| outputs/public/v27.9-nop-tiep/09-g1g-first.jsonl | v26a-g1g-first-public-01 | b05ff93c1133edf47b795999753f61a1ab9f94d54f4e7c7e7cedde1017d2dc81 | 57.29 | -0.36 | 2 | 59 |
| outputs/public/v27.9-nop-tiep/10-soup-g1d-first-final.jsonl | v26a-soup-g1d-first-final-public-01 | 5aa6e97321ca926d29181b4a0c7e15612c095cfb3a846b905ca05684793e1689 | 57.95 | +0.30 | 3 | 64 |
All12 Sunday files now scored. Sun0/Mon20 unchanged. Highest public58.14 is below fixed swap58.15; shipping default57.65 and LB2A unchanged. No new slot debit or portal timestamp inferred.


## [V27B] Monday checked handoff 2026-11-16T02:06:29.515095+07:00
| Job | File | SHA256 | A152 delta | Timeout50 | T4slow | Score |
|---|---|---|---:|---:|---:|---|
| [V27B] v27lb-soup-g1d-first-g1g-first-public-01 | outputs/public/v27.9-mon/14-soup-g1d-first-g1g-first.jsonl | 7fa2aa3560f1164c177efb9f5087a0ac76ada75e84e7733916995ffd287edc92 | 2.7185862383230415 | 3 | 64 | Unreported; not charged |

## [V27B] Monday first/c1440 measurement held, 2026-11-16T02:25:00+07:00

| Job | Raw measurement | Delivery | SHA256 | Matched A152 | Delta | Timeout50 | T4slow | Max scored identity | Public score |
|---|---|---|---|---:|---:|---:|---:|---|---|
| [V27B] v27lb-soup-g1d-first-c1440-public-01 | GO; kit634/634 | NO-GO: identity>=98% | 60e460ee665abdef7ad6705fa434d2954ade6298eb061c2fd9b2c38acede463b | 91.15829346092504 | 1.903195488721778 | 2 | 64 | 623/634=98.26498422712933% to scored file10 (57.95) | Unreported; not handed |

Separate raw checker: `outputs/handoff/v22/C/v27C-v27lb-soup-g1d-first-c1440-public-01-delivery-v279-r01.json`. Retained result: `.worktrees/lb/work/v27lb/results/v27lb-soup-g1d-first-c1440-public-01/r01/producer/public.jsonl`. The planned delivery filename13 was not created. Current sectionP's98percent gate blocks this handoff; timing is recorded separately and also fails the swap gate (2timeouts). No predictions changed, no score inferred, no public slot debited and no LB2A proposal. File14 remains the sole unreported Monday handoff.


## [V27B] Monday checked handoff 2026-11-16T03:21:04.829923+07:00
| Job | File | SHA256 | A152 delta | Timeout50 | T4slow | Score |
|---|---|---|---:|---:|---:|---|
| [V27B] v27lb-g1d-c720-public-01 | outputs/public/v27.9-mon/15-g1d-c720.jsonl | 599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a | 3.2668318523581377 | 0 | 62 | Unreported; not charged |


## [V27B] Monday checked handoff 2026-11-16T04:50:21.409607+07:00
| Job | File | SHA256 | A152 delta | Timeout50 | T4slow | Score |
|---|---|---|---:|---:|---:|---|
| [V27B] v27lb-g1d-c1080-public-01 | outputs/public/v27.9-mon/17-g1d-c1080.jsonl | f600d4c50624aa6101ca316add1181ee401e1ded665a378ca8e62fa804b9d1c5 | 3.547932330827038 | 0 | 61 | Unreported; not charged |


## [V27B] Monday user scores 2026-11-16T07:57:27.085844+07:00

| File | Job | SHA256 | Public | Delta vs57.65 | Timeout50 | T4slow |
|---|---|---|---:|---:|---:|---:|
| outputs/public/v27.9-mon/15-g1d-c720.jsonl | v27lb-g1d-c720-public-01 | 599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a | 58.33 | +0.68 | 0 | 62 |
| outputs/public/v27.9-mon/17-g1d-c1080.jsonl | v27lb-g1d-c1080-public-01 | f600d4c50624aa6101ca316add1181ee401e1ded665a378ca8e62fa804b9d1c5 | 57.89 | +0.24 | 0 | 61 |
| outputs/public/v27.9-mon/14-soup-g1d-first-g1g-first.jsonl | v27lb-soup-g1d-first-g1g-first-public-01 | 7fa2aa3560f1164c177efb9f5087a0ac76ada75e84e7733916995ffd287edc92 | 57.53 | -0.12 | 3 | 64 |
User chronology15->17->14 matches screenshot timestamps07:54:15/33/50. Three Monday slots charged once; Sun0/Mon17. c72058.33 qualifies for B1; separate score checker follows. No independent portal access or final image selection.

## [V28] Final-image P50 ready 2026-11-16T12:15:21.827884+07:00

| 2026-11-16T12:15:21.827884+07:00 READY | outputs/public/v28-final/18-c720-final-parity.jsonl | 1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552 | Exact sealed-image P50 parity output;632/634 identical plus2 verified timeout prefixes; score unknown. | Await user submission/score; no debit |

634 states and 1550 actual calls reexecuted by producer and separate checker. Image sha256:232f78b32cbbe364b2dd2dd85988780508d54bdc23c264af80f602209b528b1e; sealed release f7cae88c038108b4d7fc8dccb78aace882f8f90743eede9852dd9b836536f46c. Timing4timeouts@50/66T4slow; explicit shipping exception already approved. 58.33 is the earlier exact-stack reference score and is not assigned to this file. Monday balance unchanged; no upload or portal action performed.

[V28] 2026-11-16T12:16:01+0700: File18 handed to user with exact SHA2561a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552; no submission or score reported; no budget debit.

## [V28] File18 user score 2026-11-16T12:17:30.342803+07:00

User reported58.33000 for outputs/public/v28-final/18-c720-final-parity.jsonl, SHA256 1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552. This exact final-image P50 parity file now has public58.33, equal to the earlier c720 reference. Submission timestamp unspecified. Monday17→16 charged once; Sunday0 unchanged. Production30-second output and private score remain unmeasured.


## V281-SCORE-s82-9214fe1010ce01308aab1f06b3e055ec9d1fa1b04a0a182c6bf5876ba8174d8c

User reported 59.02000 at 2026-11-16T17:04:43.530394+07:00 for outputs/public/v28.1-mon/20-s82-c720-final.jsonl, SHA256 9214fe1010ce01308aab1f06b3e055ec9d1fa1b04a0a182c6bf5876ba8174d8c. Monday 16 -> 15, charged exactly once; submission timestamp unspecified. No production30-second or private score is inferred.


## V281-SCORE-s83-f596502a0f3bdbe3b1b3ccc129d119a74bbd9fc963c9226fa96ea74ee113883e

User reported 58.36 at 2026-11-16T17:06:23.544386+07:00 for outputs/public/v28.1-mon/21-s83-four-checkpoints.jsonl, SHA256 f596502a0f3bdbe3b1b3ccc129d119a74bbd9fc963c9226fa96ea74ee113883e. Monday 15 -> 14, charged exactly once; submission timestamp unspecified. No production30-second or private score is inferred.


## V281-SCORE-s81-a612908970a594acb4a364d640ead77791c9fa578379ced2e411b7c72965cc54

User reported 58.18 at 2026-11-16T17:06:23.789880+07:00 for outputs/public/v28.1-mon/19-s81-c720-c1080.jsonl, SHA256 a612908970a594acb4a364d640ead77791c9fa578379ced2e411b7c72965cc54. Monday 14 -> 13, charged exactly once; submission timestamp unspecified. No production30-second or private score is inferred.


## V281-REMAINING-USER-REQUEST-20261116

User explicitly requested all remaining files to try. Eight complete634 measurements; no upload, score or slot debit inferred.
The selected c720 Docker archive is unchanged. Late/near-duplicate measurement handoff does not override any parity/image failure.

| File | SHA256 | Purpose and limitations | Score / submission |
|---|---|---|---|
| outputs/public/v28.1-remaining/22-s82-p30.jsonl | 615d465eb49c50e0f2acc92c2c6227f06c5fe8b974a0652d685b0018c3a14261 | Production 30-second output; the s82 full-parity verdict is NO-GO. | Unreported; no debit |
| outputs/public/v28.1-remaining/23-c720-p30.jsonl | f934103125cce89cbb0b184d6ebeeb941cac872e7c842b2c483645fa04f7e4a3 | Production 30-second output of the selected final model; this exact file has no public score yet. | Unreported; no debit |
| outputs/public/v28.1-remaining/24-s81-p30.jsonl | d27a9190d3303a23827a56a58d9427d9b504e8c90fe5b2dd8c4ed21ec606c564 | Production 30-second output; the s81 full-parity verdict is NO-GO. | Unreported; no debit |
| outputs/public/v28.1-remaining/25-s83-p30.jsonl | cb7259cc69bed8de62b26182d47f6a9b0f23cec70a5489e086d3ccb635b76e0f | Production 30-second output; the s83 full-parity verdict is NO-GO. | Unreported; no debit |
| outputs/public/v28.1-remaining/26-s81-p50.jsonl | 1c1646be2f0d409edf4cad874606987afd57015a130329a13e35b7b79c11c4ef | 50-second parity output; 633/634 predictions match its scored reference; full parity NO-GO. | Unreported; no debit |
| outputs/public/v28.1-remaining/27-s83-p50.jsonl | b94b61ac79306f5b973c5e8496448345ae0e936d49b3bd8236a64aa307a9f327 | 50-second parity output; 633/634 predictions match its scored reference; full parity NO-GO. | Unreported; no debit |
| outputs/public/v28.1-remaining/28-s82-p50.jsonl | 992951b9dcc2331f427fcd492d4bd9bd3e11355f52d6733b20c9cde93b85607f | Known failed P50 run: 56 model_unavailable rows after restart exhaustion; full parity NO-GO. | Unreported; no debit |
| outputs/public/v28.1-remaining/13-soup-g1d-first-c1440.jsonl | 72682bf22c10d7140057e5df26de8062585cf90f6cf551eb75f3fb152a6ce575 | Previously held for 623/634 final states matching scored file10; raw/kit GO, old delivery policy NO-GO. | Unreported; no debit |

Independent checker: outputs/handoff/v22/C/v27C-v281-remaining-public.json. Bundle: outputs/public/v28.1-remaining/lifemate-remaining-public-20261116.zip. All5072states/11747actual calls replayed.
Public-score replies for files13/22-28 are distinct from the final Docker portal test. Charge a slot only once on actual user confirmation.
