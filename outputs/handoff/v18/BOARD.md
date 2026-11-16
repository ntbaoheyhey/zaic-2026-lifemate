# v18 BOARD

| id | change | S1 (ORIG / RN) | S2 (empty / unseen-tool rate) | A152 | public | decision |
|---|---|---|---|---|---|---|
| BEST-C1-C19 | Frozen main200 and ASR2 with C1+C19 | 77.49 / 74.68 tool;61.38 / 57.42 exact | 22 / 41.875% | 33.847118 | 29.81000 | Previous reference retained as fallback |
| W1-a050 | Base plus0.50 main200 delta | Old S1 ERROR; partial preserved; no further S1 | 18 / 42.500% | 33.777673 | 31.51000 | Previous BEST retained; superseded by a035 public32.65 |
| W1-a070 | Base plus0.70 main200 delta | Old S1 complete arm preserved | 23 / 40.000% | 33.960422 | 30.10000 | Not promoted; public below a050 |
| W1-a085 | Base plus0.85 main200 delta | Old S1 partial preserved | 23 / 40.625% | 34.168755 | 30.10000 | Not promoted; public below a050 |
| W1-soup | Equal main200 and B1ep1 weights | S1 acc4 cancellation blocked by missing session ID | 36 / 32.500% | Guard running acc3; stop blocked | Not submitted | REJECTED:125/634 empty and36/160 versus22 reference |
| A3 | Continue ASR2 checkpoint792 with evaluation sources excluded | Pending | Pending | Pending | Pending | Checkpoint50 REJECTED: CER worsens0.1254pp; names17/26 to15/26; no S3/S4 |
| D1-group | Filter demos by installed app group | Not required | 19 / 45.000% | 33.847118 | Not submitted | REJECTED S2:2 timeouts vs1; full634 has63 empty and9 timeouts |
| D1-half | Halve demo budget to1024 for unseen apps | Not required | 25 / 40.625% | 33.847118 | Not submitted | REJECTED S2:25 empty vs22; full634 has75 empty and5 timeouts |
| T1 | Function masking with leave-app-out validation | Old acc5 CANCEL_ACKNOWLEDGED observed; v2 retry on acc9 | Pending | Pending | Pending | Preserve30/44; only public after v2 RN gate |
| F1-ASR-data | All1545-source final ASR corpus | Pending | Pending | Not applicable after full-data fitting | Pending winner | Local5036-audio corpus prepared; no upload or training |

| W1-a035 | Base plus0.35 main200 delta | Not required | 10 / 43.125% | 35.093463 | 32.65000 | BEST; public+1.14 versus a050; A152+1.315789;13 public T4 timeouts disclosed |
| W1-a060 | Base plus0.60 main200 delta | Not required | 20 / 41.250% | RUNNING acc7 | 31.42000 | Not promoted; below a050 and a035; guard already running |

B1 was COMPLETE before the v18.1 stop check. B1/B2 are closed with no further GPU work. All team accounts acc1-acc8 are now authorized under the claim lock. Legacy T053/T048 notebooks remain untouched; the older account exclusions recorded below are historical and superseded.

W1 shard0 submitted at 07:40 VN on acc4 and shard1 on acc6. Each notebook contains all four variants and requires a clean five-sample alpha1 identity smoke. All datasets and notebooks are private with the competition group verified as Editor. A transient pre-ready dataset lookup returned 403, then ready-state verification and sharing succeeded.

09Nov08:30 VN: W1 attempt01 on both shards failed before variant measurement after passing the exact five-sample identity gate. Corrected retry02 runs on acc4 and acc6. ASR3 is remotely RUNNING at08:29. Six eligible accounts remain occupied, so D1 shard1 precedes T1 in the queue. All1545-source ASR preparation is local only and cannot be used for the measured A3 split.

09Nov08:42 VN: Live quota is72.38h across the six eligible accounts, with no reset timestamp exposed. ASR3 completed200 updates with early stopping and selected checkpoint50; acoustic gates remain pending. Released acc8 now runs D1 public shard1, with private resources and competition-group Editor access verified. Acc5 and acc7 were not queried.

09Nov08:50 VN: User-requested read-only checks confirm 109.88101 GPU hours remaining across eight accounts, including 20.44540h on acc5 and 18.02436h on acc7. All six eligible-account jobs remain RUNNING with 71.41125h remaining. The five most recent notebooks per acc5/acc7 are terminal; this is not an exhaustive idle-account assertion. External plannerfit COMPLETE reconciles its stale local claim. No remote mutation or result download occurred. Acc5/acc7 launch exclusions remain. The quota API exposes no reset timestamp. Evidence: outputs/handoff/v18/quota-all-current.json.

User-requested cost audit at the08:50 quota snapshot: approximately107.78h across the recorded v15-v18 intervals, of which69.04h is B1/B2 with no promoted model. Recent public gain is0.13 points. Approximate attribution and all scope limits are recorded in outputs/handoff/v18/gpu-usage-audit-20261109-0850.md. Six current eligible jobs remain recorded RUNNING at08:50; no new run or score is asserted by this audit.

v18.1 is active. B1 was already remotely COMPLETE at the requested stop check09:11; no cancellation was necessary and no additional B1/B2 GPU work is permitted. The old200-update T1 launch queue is superseded by a60-update pilot and S1 gate. S1 and the fixed S2 reference precede new expensive inference runs. Existing W1 runs may finish.
| S1 | Teacher-forced ORIG/RN scorer | COMPLETE2054 decisions;77.49 / 74.68 tool;61.38 / 57.42 exact | Not applicable | Not measured | Not measured | Mac stopped by user; private 77.49 / 74.68 tool accuracy;61.38 / 57.42 exact call |
| E1 | Global first-token EOS threshold0.08148559927940367 | 402-source calibration complete | 79 / 21.875% | Pending gate | Pending gate | REJECTED S2:79 empty versus22; no S3/S4 |

09Nov09:25 VN: S2 BEST reference is running on acc3 with160 fixed IDs including110 unseen-app inputs; private sharing verified. D1 common A152 matches BEST exactly. S1 has402-source local preparation and a passing6-step FP16 smoke; full S1 is not measured.

09Nov09:36 VN: Five existing GPU jobs were verified RUNNING at09:32. The matched ASR2/ASR3 acoustic screen was submitted on acc1 at09:35 after four CPU input-layout checks, with private dataset/notebook and competition-group Editor access verified. Live quota across all eight accounts was106.91216h before this launch. All accounts are authorized, including acc5 and acc7; new T1 work still requires pilot/checkpoint packaging and new E1 inference awaits complete calibration. Exactly one current-chat hourly schedule remains ACTIVE, with the requested three-file prompt;13 older LifeMate schedules are PAUSED.

ASR3 retained checkpoints50/150/200 and optimizer/resume state have been preserved on the Mac with per-file SHA256 manifests. Their safetensors headers, resume ZIP CRCs, steps and training-data provenance passed verification. Checkpoint100 had already been rotated before the new retention policy. The new acoustic screen is confirmed RUNNING on acc1 at09:36.

09Nov10:08 VN: Seven GPU jobs remain RUNNING, including T1 pilot on acc5 and ASR acoustic retry02 on acc7. E1 calibration attempt01 failed after133 rows on rounded FP16 probabilities; retry02 renormalizes in FP32 and runs under the Mac lock. No quality or threshold result yet. Exact ASR base equivalence repair passed1515 tests with24 optional skips. All-account remaining quota is103.55658h.

09Nov10:21 VN: S1 main200 full ORIG/RN baseline is queued locally in16 fixed chunks after E1 completion and Mac lock release. Historical C19 replay validates S2 accounting:22 empty,67 unseen-tool-call samples,1 timeout and1 observed schema rejection with1 missing generation trace; this does not replace the running fixed-slice reference. Seven GPU jobs remain recorded RUNNING at10:13. No new quality or promotion result.

09Nov10:24 VN: The independent S2 BEST reference is COMPLETE with160 fixed inputs and110 unseen-app inputs:22 empty,7 ask,67 unseen-tool-call samples,1 timeout,0 execution errors. One schema rejection is observed and one hard-timeout trace is unavailable, so schema counts are a lower bound. Aggregate counts match the historical replay. Acc3 is released; downstream candidates remain gated.

09Nov10:35 VN: Matched ASR2/ASR3 acoustic screen is COMPLETE on acc7. ASR3 checkpoint50 fails both preregistered gates: CER12.9154percent to13.0408percent and names17/26 to15/26. Keep ASR2, preserve all checkpoint artifacts, and do not launch A3 S3/S4.

09Nov10:39 VN: Five GPU jobs remain RUNNING: W1 acc4/acc6, D1 acc2/acc8 and T1 acc5. The eight-account quota snapshot is100.51906h over10:34–10:38. E1 has200/402 rows without timeouts, and the full S1 baseline remains queued. W1 local weight-overlay tooling and checkpoint deletion protection pass1525 tests with24 optional skips; candidate S1 weights/results remain pending. No eligible downstream GPU job is queued while these gates remain incomplete.

09Nov11:57 VN: D1 both public shards completed with verified634-row provenance and zero execution errors. Group fails S2 timeouts2 versus1 and full-public timeouts9 versus6 maximum. Half passes full-public hygiene but fails S2 empty25 versus22. Neither file is ready for submission and no public score is inferred. Combined exclusive-account cost is6.056305 GPU hours.

E1 local calibration completed402 first decisions without timeouts. Its fixed threshold preserves23/25 true-empty decisions while incorrectly stopping85 actionable requests versus5 baseline. E1 S2 runs on acc3 with private group-Editor resources. S1 completed1/16 local chunks and continues. W1 acc4/acc6 and T1 acc5 remain RUNNING at11:56. One hourly schedule has the three-file prompt and13 older schedules remain paused.

09Nov12:15 VN: User explicitly permits302 H150+A152 ORIG/RN gold-prefix sources on private Kaggle for S1 evaluation only. Mac S1 is stopped with automatic restart disabled and its completed chunk preserved. The CUDA main200 baseline v181-s1-main200-cuda-01 is submitted on acc7 with2054 steps,30-second hard watchdog and verified private group-Editor sharing. No S1 quality result yet. E1 S2 attempt01 failed during worker startup without a measured result; the observed parent EOF does not identify its cause. W1 acc4/acc6 and T1 acc5 remain running.

09Nov12:51 VN: E1 attempt01 startup failure is reproduced in the exact frozen package as missing lifemate.prompt_render. Retry02 adds that module and sanitized worker-startup diagnostics while preserving model, controller, calibration hash, threshold and frozen160-input hash. Isolated worker imports and four Kaggle mount layouts pass. The private retry is submitted on acc3 with group Editor access verified. Full unittest passes1530 tests with24 optional skips and Ruff passes. W1 acc4/acc6, T1 acc5 and S1 acc7 remain RUNNING at12:47. No new quality result or promotion.

09Nov13:56 VN: E1 fails S2 with79 empty versus22 and35 unseen-tool-call samples versus67,1 timeout and0 execution errors. T1 reaches44 updates at its3h boundary, preserving30 and44 with optimizer states and SHA256 manifests. Planned45/60/75 checkpoints were not reached. W1 shard1 completes a050/a070/a085 then fails soup preparation startup budget. W1 shard0 and S1 baseline remain running. No candidate is ready for submission.

09Nov14:05 VN: Four private S1 candidate notebooks are confirmed RUNNING: base/a050 on acc8, a070/a085 on acc6, soup on acc3 and T1 checkpoints30/44 on acc5. S1 main200 remains RUNNING on acc7 and W1 public shard0 on acc4. All candidate packages passed four mount layouts and isolated imports with pinned weights and the unchanged302-source2054-decision panel. Full unittest1531 tests with24 skips and Ruff pass. No quality result or promotion is asserted.

09Nov14:26 VN cleanup status check: W1 public shard0 on acc4 and S1 T1 on acc5 report ERROR; causes and terminal outputs are not yet collected. S1 main200 acc7, low-alpha acc8, high-alpha acc6 and soup acc3 remain RUNNING. No job was cancelled or restarted. No downstream inference/training job is runnable before the complete S1 comparison and failure diagnosis.

User-requested cleanup removed22 obsolete heavy files,7.954GiB in total: rejected PhoWhisper/PhoASR weights and completed upload archives. BEST, every retained checkpoint, submissions, running-job files and all small provenance files remain intact. Evidence: outputs/cleanup/2026-11-09-user/.

09Nov15:19 VN: Registered team acc9/acc10 securely and verified private T4x2 CUDA plus Internet smokes. Each retains29.99h; both existing private model sources return403, so source-dependent launches await group access. Resources created by the new accounts are shared privately with verified group Editor access. W1 a050/a070/a085 each has634 provenance-verified rows but all fail fixed-slice S2; no A152 or portal score exists. Main200 and alpha S1 panels remain running for the mandated retrospective comparison. T1 retry02 runs with unchanged evaluation/checkpoint bytes; soup retry02 stages unchanged weights locally on Kaggle. BEST is unchanged.

09Nov15:50 VN heartbeat: main200 acc7, alpha batches acc6/acc8 and T1 retry02 acc5 remain RUNNING. Soup retry02 acc4 remains QUEUED with unchanged quota. No new complete S1 panel, failure, downstream-eligible candidate or submission file. Existing gates and BEST remain unchanged.

09Nov16:51 VN heartbeat: soup retry02 has started on acc4, and all five S1 notebooks remain RUNNING. No completed S1 result or new failure is available. Existing W1 S2 rejections and BEST remain unchanged. Acc9/acc10 source access still returns403. Mac model lock is absent and free disk remains above120GiB. No new downstream run is eligible.

09Nov17:49 VN: S1 soup retry02 is ERROR with no published files and only a notebook log ending after pinned checkpoint staging. Exclusive-account cost is1.356524 GPU hours. No completed S1 decision panel is recoverable and no root cause is established. Four other S1 notebooks remain RUNNING at17:49 VN; do not interrupt them. A separate startup-only diagnostic will retain the exact weights/interpolation and emit stage/resource logs with a1200s child ceiling, before any full-panel retry.

09Nov17:59 VN: At17:59 VN soup startup diagnostic03 is RUNNING on acc4 with private group Editor sharing verified. It reuses the unchanged private evaluation bundle and weights, generates no decisions, and has a1200s worker limit with direct stage/resource logging. Main200 acc7, alpha batches acc6/acc8 and T1 retry02 acc5 remain RUNNING. No downstream candidate is eligible and BEST is unchanged.

09Nov18:55 VN: Soup diagnostic03 successfully verifies frozen weights and loads/interpolates723 tensors in203.095s without generation. Its observed cgroup peak is29.4985GiB of30GiB, with zero observed OOM events, and cost0.164976 GPU hours. This does not identify retry02 failure or measure quality. Existing main200, alpha and T1 S1 jobs remain RUNNING at18:54 VN. The next soup attempt must reduce transient interpolation memory and stream progress; original failure cause remains unknown.

09Nov19:15 VN: Soup retry04 is submitted on acc4 with private dataset/notebook and group Editor access verified. It keeps all302 sources,2054 decisions, pinned weights, scorer and30s watchdog unchanged, but bounds soup interpolation temporaries and streams scorer/resource progress. Seven torch contracts and four mount layouts pass. Other S1 jobs are not stopped.


09Nov20:00 VN: Main200 CUDA S1 is COMPLETE and all2054 records are independently verified against frozen inputs, hashes and reply scoring. ORIG/RN tool accuracy is77.493606/74.680307percent and exact-call accuracy is61.381074/57.416880percent, with5 timeouts per panel counted as failures. EOS first decisions are286/302 and285/302 correct. Exclusive-account cost is7.225750 GPU hours, above the original3h launch estimate and15–25min funnel estimate. At19:59 VN low/high-alpha and T1 notebooks remain RUNNING; soup retry04 remains QUEUED with unchanged quota. No candidate has yet completed S1, no downstream job is eligible, and BEST remains unchanged.

09Nov20:47 VN: Private model and input source access is verified for team acc9/acc10. Submitted public634 a035/a060/soup as two317-row shards on acc9/acc10 and a035 A152 on acc1 under claim locks. All three notebooks remain private with verified Zalo AI Challenge2026 Editor access. Existing S1 jobs remain untouched per latest user direction. A050/a085/a070 A152 are queued at20:43 VN; no new metric or BEST promotion.

S1 v2 uses one causal transformer forward per trajectory with bounded vocabulary projection, zero generation and no ToolEnv/watchdog. Seven CPU contracts pass, including a tiny hybrid Qwen3.5 model compared against independent per-prefix forwards, right-padding, NLL, per-call exact and EOS probability semantics. All604 original/renamed transcripts cover2054 decisions with exact frozen prefix reuse and max15482 tokens. Full T4 runtime and main200/base ranking validation remain pending.

S2 implementation now uses v18.2 margins of6 empty,4 timeouts and2 schema rejections, with zero execution errors. Missing generation traces are reported without an extra veto. Historical E1/D1/A3 closures remain final.

09Nov22:20 VN user cleanup: the obsolete Docker pipeline is explicitly retired and is not an official submission artifact. Physical Docker storage falls95.599 to9.388GiB and free volume space reaches227GiB. Protected models/checkpoints and all active jobs remain. Full tests1536 with25 skips and Ruff pass. Evidence: outputs/handoff/cleanup-2026-11-09-deep.md. No new model score or promotion.

10Nov morning: A050 passes all promotion and hygiene checks with16 empty,3 T4 timeouts,0 execution errors,7 improvements and8 regressions. A035 and a060 public files each validate634 IDs with zero fills. A035 uses the explicit direct-public authorization and its13 T4 timeouts are reported without veto; the optional fixed-slice timeout check fails8 versus1. Soup fails the non-timing empty disaster gate and is not ready to submit.

S1v2 attempt01 failed before model loading at the generic row-ID reader. Retry02 preserves the exact604 transcripts and2054 decisions, using a dedicated source/panel reader; eight CPU tiny-model contracts pass. No T4 speed or v1/v2 ranking result is claimed yet. Existing base-v1 completed output is now preserved for the required ranking comparison.

Cancellation status: alpha S1 acc6/8 had already ended ERROR. T1 acc5 already reported CANCEL_ACKNOWLEDGED before intervention. Soup S1 acc4 and soup A152 acc3 cannot be stopped safely through the available API because no verified session ID is returned; do not guess IDs or overwrite notebooks. Local partial outputs and streamed logs are preserved.

10Nov05:19 VN: User reported a035 public32.65000 and a06031.42000. A035 is promoted to BEST with public gain1.14 over a050 and A15235.093463 (+1.315789),12 empty,1 timeout,0 execution errors,5 improvements and3 regressions. The13 public T4 timeouts are reported under v18.2 direct-public authorization. A060 is not promoted. Exact a035 source files match the measured package and the Solution2 recipe is updated; weight slots remain unfilled.
