# V20 gate board

| Variant | Hypothesis | Fixed gate | GPU-hour cap | State |
|---|---|---|---:|---|
| G0-A | Whole-trajectory all-layer rank64 can fit Qwen3.5-4B | Train exact >=95%; train rollout >=85; H50 descriptive | 1.5 | COLLECTED A03;TF191/501=38.12375% fails95;train rollout99/100;H50 1/50;INCOMPLETE;102 updates/10 skips;aggregate1.452223h;reruns exhausted;G1 closed |
| G0-B | Qwen3-4B-2507 fits and executes faster | Same G0 gate; choose H50 then speed within 2 points | 1.5 | USER-APPROVED v20.5 B03 FAIL: complete TF361/501=72.05589%<95;current251/319=78.68339%;train100=55.02381<85,19timeouts,0execution errors;H50 28/50 incomplete;211updates/5skips;actual1.3281575h,totalB1.4114103h<=1.5;three attempts used,no fourth run |
| G0-R | Original completed R2 gains from all-layer synthetic training | A152 alpha1/0.35; H50; public only after existing guard | 1.5 | DECIDED v20.5: R03 INCOMPLETE zero predictions; config uses12 PEFT suffix selectors but verifier expected248 full paths; original checkpoint hashes match;actual0.081695h,total0.207904h;3attempts used,no fourth run;quality unmeasured,not a model failure |
| G1 | Full fit generalises beyond training | H150 >=60; A152 >=34.393463; zero execution errors; stated fallback | 12 | G1-B02 epoch1 COLLECTED:3267sources/3260updates/7skips,6.062979GPUh;ASR hardlink ERROR after checkpoint save;five-file private transfer PASS;I10 full H150/A152 recovery pending. F1-I10 fixed fit PASS;early gate H150>=45/zero A152 errors required before continuation |
| G2 | Exact verified generation covers unseen apps | 5000–10000 verified tasks; per-batch audit >=18/20 | 0 | G2-a5225 unique tasks/56apps;accepted assembly04=5396rows:5225program+37wording+134teacher;all5366assembly03rows byte-preserved;30I07added,20I06anchors retained without duplication;not G3 frozen |
| G2-teacher-pilot | Pinned AWQ MoE loads on T4x2 and yields verified rewrites/trajectories | Exact locks + manual>=18/20; state hash + no extra writes; pilot before scale | 0.5 within batch1 cap4 | COLLECTED budget timeout;38/50 attempts,23 verified trajectories; rewrite audit15/20 FAIL;all62 quarantined; aggregate0.47957h; retry exhausted |
| G2-wording-01 | Revised by R-1: user-voice contract and semantic review; microbatch8; r27-qwen2507-card/r27-vllm-batch-code; potential>=5-point ceiling unmeasured | Exact locks + hash-selected manual>=18/20; fresh50 sources; no scale before pass | 1 within G2-c batch1 cap4 | PASS18/20;collected50/50;37 eligible,2 known bad excluded;actual0.24276h,parent0.72233h;old62 remain quarantined |
| G2-wording-scale-01 | Passed wording01 pilot18/20; extend same recipe to1000 fresh sources with exact locks and critic | Per-batch fixed manual>=18/20; exclude known bad rows; no G1 bypass | 2.25 within batch1 cap4 | FAIL16/20;1000/1000completed;542critic-approved allQUARANTINED;eligible0;actual1.39225h;parent2.11458h;no same-setup retry |
| G2-wording-intent-01 | Revised by R-1: scale16/20 failures;complete-request variants plus verb/condition/daypart exact locks;r1-apigen-mt-v3/r28-toolacemt-v1;ceiling>=5 unmeasured | Existing exact locks + manual>=18/20;fresh50;no scale before pass | 0.75 within batch1 cap4 | FAIL50/50attempts,0lexical:objects instead of strings;manual gate unmet;actual0.306363h;schema02FAIL:50/50,10lexical,7critic;manual5/7<18/20;all7quarantined;0eligible;actual0.217199h,pilotaggregate0.523562h<=0.75;retry exhausted |
| G2-trajectories-01 | Scale verified G2-c component:200fresh multi-call parents;prior23accepted/15distinct | Existing state hash,replay,no-unrequested-writes;only accepted rows | 2 within batch2 cap4 | COMPLETE VERIFIED200/200;119accepted/81rejected by unchanged state/replay/write checks;106pinsPASS;actual1.648221h<=2;all119 added to accepted assembly02 |
| G2-dependency50 | Revised by R-1: observation-linked cross-app arguments; r28-magnet-v1/r28-toolacemt-v1; potential>=5 unmeasured | Existing execution/replay/family checks; manual>=18/20 | 0 | PASS50/50 execute/replay;manual20/20;five conditional writes/five no-writes;code1620tests/Ruff PASS;retain50 |
| Track-A | Better Vietnamese ASR improves slot retention | CER <=9.9%; name/text and numbers no worse than ASR2 | 0 | 534clip FAIL: Zipformer12.2351%, PhoWhisper-small20.6803%, medium16.9718%, turbo20.1379%; retain ASR2 |
| G3 | Full-data winning recipe improves public | G1 held-out pass; public promotion and S2; zero errors | 12 | LOCAL candidate04=6980rows/gold1545;2094masked;both renders PASS via6948cached+32changed;A17.882756M/B17.086468Mtokens;G1 pass required;no freeze/launch |

G0-BUG static evidence: outputs/handoff/v20/g0-bug-static-01 (three decoded sources per base).
1. loss_mask: All decoded assistant targets and im_end supervised; prompt and observations masked.
2. truncation: No truncation; full rows 2601 to 7689 tokens; global cap 16384.
3. template: Identical shared renderer and system prompt. Qwen3.5 empty think scaffold is input; historical template omits it consistently. Qwen3-2507 has none.
4. eos: Tool closing tag followed by im_end; trailing template newline is excluded. Native XML/JSON parser agrees.
5. precision: FP16 plus unmerged adapter chosen. NF4/merged/MLX comparison pending a completed checkpoint; no equivalence claim.
6. optimizer: A03 completed102 updates/10 normal scaling skips;all249 LoRA B matrices nonzero;effective LR and finite successful-step gradients recorded.
7. tools: Training allowed_specs and native controller both sort the same names and retain name/description/parameters/returns.

DECIDED v20.6: actively test original initiatives, including evidence-based G0-G3 replacements, while preserving promotion, GPU, calendar and safety limits; user amendment authorizes these choices in advance.

DECIDED v20.6: launch I01/I02/I03 cheapest CPU screens now; their cards rank ceiling and fix tests before measurements. Historical objective dilution and tool-specialist transfer can change G1; reject compaction if savings<10%. Preserve running B03 and original training/evaluation data.

| Variant | Hypothesis | Fixed gate | GPU-hour cap | State |
|---|---|---|---:|---|
| I01 current-turn objective | Historical responses consume 62.3965% of B supervision; preserve full context, focus current calls | CPU PASS; quality current exact/train rollout >=B03+10pp,H50 within2pp,no new errors; G0 unchanged | 1.35 | DECIDED v20.5: launch paired B recipe with current-turn loss; CPU100 sources preserve all context and319 current spans; USER PRE-APPROVED v20.6; FAIL fixedG0:TF17.76447%/current27.89969%/train4.0/H504.0;all panels complete,0timeouts/errors;213updates;actual1.075173h<=1.35;paired H50 comparator incomplete;zero-call cause pending |
| I02 specialist base | Specialist tool transfer may improve fitting | Documented permissive licence/release/size, then H50 quality | 0 | CPU SCREEN CLOSED: three Hammer candidates lack the registered permissive licence evidence; no download or quality claim; choose runnable I01/I03 |
| I03 lossless compaction | Smaller native JSON may fit more updates per wall budget | CPU>=10% fewer tokens with identical schemas/actions; quality rollout noninferiority and measured throughput gain | 1.35 | DECIDED v20.5: prepare compact-only B recipe; CPU15.3903% B/14.9529% A token saving,100 schemas/501 actions retained; USER PRE-APPROVED v20.6; FAIL fixedG0:TF65.66866%/current68.02508%/train44.19048,11timeouts,0errors;H5038/50partial;240updates;209pairedsteps1.12459xspeed;actual1.329474h<=1.35;quality inferior,no compact G1 |

DECIDED v20.5: before its first launch, set I03 cap to1.35h (from0.75h) to match B03/I01 wall exposure; the existing worker reserves1800s for evaluation, so0.75h leaves an incomparable short training window after setup. Each pilot remains<=4h; no previous I03 GPU attempt exists.

DECIDED v20.5: waive the self-created3h quota cushion for I03 onacc7; fresh quota3.482711h covers its1.35h cap with2.132711h spare. The initial launch stopped before claim/push,consuming0GPU; fixed job/aggregate caps remain unchanged.

Calendar11Nov10:00VN MISSED: fixed G0/base decision lacks the terminal B03 measurement (latest remote09:53RUNNING);A03 failed. TrackA verdict is complete and retainsASR2. Two v20.6 quality pilots are active;G1 launch14:00 remains at risk,not waived.

DECIDED v20.5: accept the already-produced B03 FAIL verdict and throughput projection without rescoring or retraining; both fixed fit thresholds fail independently of partial H50. Keep G1 closed and evaluate the running I01/I03 pilots; use B03 as measured baseline.

This can change decision G0 recovery: inspect the completed B03 fit curve and the exact training/evaluation stack for a distinct actionable cause while I01/I03 run; no repeat of the static seven-item audit and no new GPU run without an initiative card.

DECIDED v20.5: start I04 CPU implementation/parity now because completed B03 establishes both underfitting and an over-budget G1 projection; DDP changes optimization and placement, not a fourth B03 retry. Pilot<=2.5h and original numerical G0/G1 gates remain; no long run before pass.

| I04 two-replica fit | Parallel complete trajectories may fit enough epochs within the cap | Unchanged G0>=95%/85; full H50 descriptive; G1 projection<=11h | 2.5 | USER PRE-APPROVED v20.6; CPU gradient/odd-tail parity and407pins PASS;1646tests/33skips,Ruff PASS;de74fb2 merged;COLLECTED ERROR/INCOMPLETE:actual1.344767h;outer killed4820s despite9000s metadata;no saved final/evaluation;remaining1.155233h;diagnose before retry |

DECIDED v20.5: I04 reserves2400s for teacher/train100/H50 evaluation instead of B03's1800s; defer optional A152-gold speed panel to preserve complete fixed quality evidence. GPU cap2.5h remains unchanged; no model-load or inference gain is presumed.

This can change decision I01 recovery and G0 pipeline: diagnose low training loss with immediate-stop rollouts using saved train-only predictions and renderer code; no repeat inference or public input.

DECIDED v20.5: retain all-turn objective after I01 fails;230/230 tool starts collapse toEOS,body-only131/230exact;loss weighting is unproven as cause. Do not spend remaining I01 budget on an undiagnosed fix. Evidence:work/v206-initiatives/i01-first-token-diagnosis.json.

DECIDED v20.5: prepare conditional G1 two-replica runtime while I04 runs;the existing builder would silently drop pilot parallelism. Preserve the measured recipe and unchanged G0/11h prerequisites before any long-run launch. This can change decision G1 readiness,not its numerical gates.

DECIDED v20.5: conditional G1 DDP path is ready after1648tests/33skips and Ruff;globalbatch2 and matched throughput persist,unsupported objective/template changes fail explicitly. No G1 launch before actual fixed G0 pass and<=11h projection. Evidence:work/v206-i04/g1-worker-readiness.json.

DECIDED v20.5: reject I03 for G1;measured1.12459x optimization speed is accompanied by10.83333-point train-rollout loss. Preserve standard native JSON in I04/G1. Evidence:outputs/handoff/v20/i03-compact-b-01-verdict.

DECIDED v20.5: reopen the previously deferred FunReason-MT transfer question because completed A/B/I01/I03 fail G0;the earlier deferral awaited B evidence. I05 measures a distinct pretrained tool specialist while I04 runs,using unchanged native256-token/30s limits and no extra reasoning prefix. Reuse r29 eligibility records;CPU compatibility first,then<=0.75h H50. No G0/G1 bypass.

| I05 specialist transfer | Already-trained multi-turn behavior may transfer better than the failed generic-base recipes | Complete H50>=60,0execution errors;unchanged runtime;G0 still required before G1 | 0.75 | USER PRE-APPROVED v20.6;02 FAIL complete50/50,score0.0,47timeouts,0errors,median30.264968s;actual02=0.344035h,aggregate01+02=0.706604h;no further retry or specialist training;G0/G1/BEST unchanged |

DECIDED v20.5: continue I05 inference-only after501/501 native-prefix parsing checks;the specialist template fails whole-trajectory fitting parity because empty-think placement depends on the final assistant position. Do not train it using the existing renderer. Preserve native generation prefix,256tokens/30s and cache-enabled inference as in G0. Evidence:work/v206-i05/cpu-readiness.json.

This can change decision G2 language/data: investigate whether same-request counterfactual observation pairs remove a shortcut left by independently phrased program tasks. Reuse accepted dependency50 evidence;do not census/re-audit frozen data. Primary research must select a concrete new data pilot or close the idea.


DECIDED v20.5: start I06 paired-state CPU pilot because generator code leaves request-only shortcuts untested; literature supports grounded supervision, not a LifeMate gain. Preserve prior data, fixed gates and I04/I05. Evidence:R-2.8 addendum and initiative card.

| I06 paired observed facts | Same request requires different observed arguments or write/no-write | Existing G2 acceptance plus registered pair experiment | 0 | USER PRE-APPROVED v20.6; PASS data eligibility:25pairs/50tasks execute/replay,50full-state negatives,30canonical mismatches;manual20/20;0GPU;no quality or training-launch claim |

DECIDED v20.5: I06 negative controls compare full simulator state as well as canonical hash; kit canon deliberately omits free-text content/title, so hash-only controls cannot test contact-to-note or note-to-SMS. This repairs our experiment assertion before data acceptance; fixed G2 execution/replay/manual gates unchanged. Evidence: train kit utils.canon and the pair10 unit fixture.

DECIDED v20.5: reconcile existing assembly03 without regeneration;all5316previous rows and21source pins match. This can change decision G3 mixture readiness: prepare candidate03 from accepted50I06 rows using cached gold and previous renders;no training or gate bypass.

This can change decision G1 recovery: determine whether source-normalized sparse assistant loss overweights terminal-only turns and whether an action-balanced objective has stronger evidence than another base swap. Use existing train-only outputs/code and primary-source loss-scaling evidence;no rerun of static mask checks or public data.

DECIDED v20.5: retain all-turn source-mean objective after CPU loss-weight experiment;8.688x terminal coefficient difference is not a causal or quality result. Evaluate I04 before any new objective pilot;no I01 budget reset. Evidence:work/v206-loss-research/decision.json.

This can change decision G2 observation coverage: inspect kit-only search/clarification contracts for paired ambiguous and unambiguous entities. Existing I06 covers copying and threshold branches but not post-read clarification.

DECIDED v20.5: start I07 CPU post-read clarification pilot to cover a missing branch in accepted dependency data;kit defines read results and state-free ASK. Preserve I06 and both running GPU jobs;no model-quality or long-run inference from data acceptance.

| I07 post-read ambiguity | Read results decide write versus ASK with same request | Existing G2 execution/replay/exclusion/manual>=18/20 plus paired contrast | 0 | USER PRE-APPROVED v20.6;PASS data eligibility50/50 execute/replay,manual20/20,50negative controls;30new rows+20existingI06anchors;0GPU;quality unmeasured |

DECIDED v20.5: reject I05 native specialist transfer at the fixed H50 gate;all50 rows time out. Inspect collected outputs/runtime only to decide whether a diagnosed repair fits the remaining original cap;no blind retry or G0/G1 bypass. Evidence:i05-specialist-h50-01-verdict.

DECIDED v20.5: retain I07 paired anchors by reference and admit only30new tasks;20 unique-match sides exactly match accepted I06 semantics. This avoids duplicate weighting without changing data gates. Evidence:g2-ambiguity50-01/existing-anchors.json.

This can change decision G3 mixture readiness: extend candidate03 with30accepted I07tasks via cached gold/render rows;no old replay and no training authorization.

This can change decision I05 retry: inspect pinned template and saved timing evidence for a concrete inference-contract defect;all50native rows timed out before a committed call. Original0.75h total cap remains,unused0.387431h.

DECIDED v20.5: repair I05 ignored enable_thinking=False with a pinned empty-think suffix, then one same-H50 attempt capped0.38h;prior0.362569h+reserved0.38h=0.742569h<original0.75h. CPU501/501 prefixes preserve every input and add only4tokens. This diagnoses a rendering-contract defect, not the timeout cause; bounded token telemetry will distinguish prefill from generation. Preserve30s/256tokens and fixedH50>=60/zeroerror gate;no training. Evidence:work/v206-i05-timeout/diagnosis.json.

This can change decision G1 immediate launch: check live account GPU quota and existing private input path while I04 is running;training and evaluation code already tested,so do not repeat runtime audits or prepare gated inputs before fixedG0 pass.

DECIDED v20.5: prepare a smaller G1 hard cap because live12:29 quotas leave no account with12h (acc10 current10.492h while I04 running;acc9 current9.380h while I05 running). Choose2or3 complete epochs from measured I04 throughput within both fixed11h projection and available cap;waive the self-created3h cushion if needed,retain setup/save allowance. No partial-coverage workaround or launch before fixedG0 pass. Evidence:work/v206-g1-launch-readiness/decision.json.

DECIDED v20.5: register user-supplied acc11/acc12/acc13 after unique identity and live quota checks (30h each); verify actual private input access and GPU availability before use. Direct scoped Viewer access may be granted to these user-authorized accounts while preserving private resources and existing group Editor rights. No broad sharing or limit change. Evidence:work/v206-accounts-11-13/quota.json.

DECIDED v20.5: defer new-account GPU probes because live inventory verifies5runningGPU kernels,including4external n2sub jobs and I05-02;2external jobs shareacc5. Claims alone undercount live work. Preserve all external jobs,continue authorized read-only access checks and CPU work,and require live total<4 plus idle account before any GPU launch. Evidence:work/v206-accounts-11-13/active-details.json.

This can change decision I04 recovery: inspect exact notebook wait timeout against the declared9000s and saved4820s wall result; reuse collected evidence, no repeated GPU execution.

DECIDED v20.5: accept existing I04 terminal-diagnosis instead of treating the4820s bootstrap mismatch as a sufficient cause. Saved evidence already finds prior rank0/rank1 collective divergence, no continuation checkpoint, and1.155233h remaining; do not issue a blind restart or reset its budget. Evidence:work/v206-i04/terminal-diagnosis.json.

DECIDED v20.5: acc11-13 integration complete after1656tests/33skips and Ruff645PASS;3/3direct privateG2 file reads match owner SHA256,90GPUh added. Keep CUDA verification pending until a live GPU slot is free;private access is source-specific. Existing G2 group Editor binding was absent and is now restored and verified. Evidence:work/v206-accounts-11-13/access.json.

DECIDED v20.5: close I05 after no-thinking repair fails fullH50 at0.0 with47timeouts;remaining0.043396h cannot complete another H50 panel. Preserve all outputs;do not reset the0.75h budget. Provenance verified against exact bootstrap JSON bytes,all input pins and model match. Evidence:outputs/handoff/v20/i05-specialist-h50-02-verdict/report.json.

USER-APPROVED v20.7: remove the global four-job cap and legacy per-session count caps at 2026-11-11T13:16:16.159068+07:00; retain one job per account, live inventory/quota/source checks, original per-job GPU-hour budgets, all fixed gates/calendar/safety limits and external jobs. This supersedes the earlier live-total<4 launch deferral; acc11-13 CUDA probes may proceed on idle accounts. Evidence: explicit user instruction in the current chat; research/lifemate/codex-v20.7-bo-tran-gpu.md.

DECIDED v20.7: use the removed concurrency cap to complete the previously blocked CUDA readiness checks for acc11-13; all three already have verified private-source reads and 30h quota. Each private no-data/no-model probe has a 180s code watchdog, 360s kernel limit and 0.1 GPU-h cap; recheck live idle state/quota and claim before push. External jobs remain untouched.

| Variant | Hypothesis | Fixed gate | GPU-hour cap | State |
|---|---|---|---:|---|
| v20-acc11-gpu-smoke-01 | Newly authorized acc11 can execute on T4x2 | CUDA tensor operation, two T4s and Internet; private/group Editor verified | 0.1 | PASS T4x2/CUDA/Internet; private/group Editor verified; actual0.00773444h; quota29.992266h; COLLECTED |
| v20-acc12-gpu-smoke-01 | Newly authorized acc12 can execute on T4x2 | CUDA tensor operation, two T4s and Internet; private/group Editor verified | 0.1 | PASS T4x2/CUDA/Internet; private/group Editor verified; actual0.00743111h; quota29.992569h; COLLECTED |
| v20-acc13-gpu-smoke-01 | Newly authorized acc13 can execute on T4x2 | CUDA tensor operation, two T4s and Internet; private/group Editor verified | 0.1 | ERROR COLLECTED: nvidia-smi absent before CUDA detection;0GPUh;30h quota;private preserved;group sharing HTTP403;CUDA unavailable until diagnosed,no blind retry |

DECIDED v20.5: acc13 has two external CPU-only kernels, verified enableGpu=false and zero reserved GPU quota; they do not occupy its one-GPU-job allowance. Preserve both, correct the smoke preflight to distinguish CPU from GPU inventory, and launch the preregistered0.1h probe. Earlier stop occurred before claim/push and consumed0GPU. Evidence:work/v207-gpu-readiness/acc13-live.json.

DECIDED v20.5: use CUDA-verified acc11/12 for future gated work; acc13 remains unverified after the smoke fails before CUDA detection and owner IAM403. Preserve its two external CPU kernels and private probe. Quota alone is not GPU readiness; do not infer a phone-verification cause or retry without evidence. Evidence:work/v207-gpu-readiness/acc13-diagnosis.json.

This can change decision I04 recovery: replay only the saved notebook bootstrap against an exact deadline fixture and locate the first uncompleted paired step from existing step records. A repaired outer timeout alone cannot explain the earlier NCCL stall; do not launch a blind retry or reset its1.155233h remaining budget.

DECIDED v20.5: the exact saved I04 wait expression fails the8960s deadline fixture because it uses4820s; an in-memory corrected expression passes, but this does not explain the earlier NCCL stall. First uncompleted attempt277 uses two rows each successfully processed five times; no rank0 traceback establishes a cause. Remaining original budget4158.84s leaves at most1658.84s for training before setup after the existing2400s evaluation reserve and100s margin. Keep I04 retry deferred; no checkpoint recovery, budget reset, quality claim or G1 launch. Evidence:work/v207-i04-recovery/diagnosis.json.

USER-APPROVED v20.8 (2026-11-11T13:54:42.628040+07:00): supersede lifetime-budget exhaustion and the G0 prerequisite for G1-B. Select Qwen3-4B-Instruct-2507; close new Qwen3.5 training; one GPU/process, one job/account. B03 rising fit is insufficient exposure, not convergence. Preserve historical verdicts and all promotion/safety gates.

| Variant | Hypothesis | Fixed gate | GPU-hour cap | State |
|---|---|---|---:|---|
| F1 real fit | Ten epochs can test the still-rising B03 fit curve | TF>=95% and train100>=85; TF every epoch, rollout/H50 at4/7/final | 6 | USER-APPROVED v20.8;COLLECTED FAIL:epoch6 TF95.00998 passes95,train10078.57576<85 with12timeouts;H5026.63333/22timeouts,0errors;loss0.032539;4.927038h<=6;I10 recovery next |
| F2 LR sweep | LR4e-4 fits faster than B03 LR2e-4 | Same fit metrics asF1; compare epoch3 and5 | 4 | USER-APPROVED v20.8; COLLECTED FAIL:4full epochs,TF89.82036%/train10069.66667<95/85;H509.8;12/23timeouts,0errors;3.135927h<=4;LR winner awaits matched F1;no plateau |
| G1-B | Full3267 trajectory fit generalizes; early gate replaces launch prerequisite | Epoch1 stop H150<45 or A152 errors; pass H150>=60/A152>=34.393463 | 12 | USER-APPROVED v20.8; B01 CUDA OOM collected0.629645h; B02 RUNNING acc11 from15:35VN;fresh12h cap;input-autocast memory repair;30%masking/singleGPU retained |

DECIDED v20.8: reuse existing G0/G1 manifests, clean inference-only evaluation inputs and tested native scoring; implement only epoch fit reporting and the authorized early-stop gate. This can change the G1 continuation and LR decisions; do not rebuild accepted data or repeat completed runs.

DECIDED v20.8: G1-B uses a resumable epoch-one job boundary because H150/A152 labels remain local. Save adapter, optimizer, scaler, RNG and schedule; emit inference-only predictions, score on the Mac, and continue only if H150>=45 and A152 execution errors=0. Charge any continuation to this same 12h attempt. Evidence: scripts/v208_fit.py; 1661 tests/33 skips and tracked-file Ruff pass.

DECIDED v20.8: launch F1 on acc12 (6h), F2 on acc10 (4h), G1-B on acc11 (12h); fresh quotas at14:01VN are29.992569/10.492254/29.992266h. Acc11 ASR2 scoped private read verified. Use full native JSON, one visible GPU/process and exact outer deadlines; final rollout time reserved within each cap.

LAUNCHED v20.8: F1 v20-f1-b-01 on acc12; live RUNNING 2026-11-11T14:22:13.521471+07:00; private/group Editor verified; cap 6.0h; one visible GPU/process; next status14:35VN. Evidence: outputs/kaggle/v20-f1-b-01/launch/privacy.json.

LAUNCHED v20.8: F2 v20-f2-b-01 on acc10; live RUNNING 2026-11-11T14:22:13.521471+07:00; private/group Editor verified; cap 4.0h; one visible GPU/process; next status14:35VN. Evidence: outputs/kaggle/v20-f2-b-01/launch/privacy.json.

LAUNCHED v20.8: G1-B v20-g1-b-01 on acc11; live RUNNING 2026-11-11T14:22:13.521471+07:00; private/group Editor verified; cap 12.0h; one visible GPU/process; next status14:35VN. Evidence: outputs/kaggle/v20-g1-b-01/launch/privacy.json.

This can change decision G1 continuation: prepare the local epoch-one scorer and remote-only resumable handoff while the three approved jobs run; preserve exact H15045/A152-zero-error early stop, the original12h attempt cap, and all promotion gates. No inference labels or intermediate weights leave their approved locations.

DECIDED v20.8: use the completed local curve/epoch-one scorer (76fb5b0;1665tests/33skips,Ruff PASS) as soon as light remote evidence is available. CONTINUE at H150>=45 with zero A152 errors is separate from unchanged final G1/public gates; charge continuation to the same12h attempt. Actual startup/training progress remains unmeasured because live logs return404 and running output listings are empty. Evidence:work/v208/scoring-readiness.json.

This can change decision inference stack for the running B fit jobs: test whether tying the output-head base to input embeddings prevents a function-preserving LoRA merge. B configuration ties the151936x2560 matrix and the current all-linear recipe adapts lm_head;19/100 B03 rollouts timed out. Investigate a faster merged stack without mutating input embeddings; preserve all running jobs and exact30s watchdog.

| I08 untied merge | Preserve embedding function while removing adapter runtime overhead | Tiny fp32 logits<=1e-5 and exact embeddings;20train actions identical and faster median,no new errors | 0.75 | USER PRE-APPROVED v20.6; CPU PASS:5.36442e-7 max logit error,exact greedy/embeddings;naive tied merge changes embeddings and greedy;I08-01 input ERROR0.004770556h;dataset stream+CPU mount/hash PASS;I08-02 COMPLETE0.213553h;strictFAIL:2baseline timeouts/1changed timeout source;18/18completed calls/states identical;train20+10,median21.05%faster,errors0;full-gate exception below |

DECIDED v20.5: prepare I08 paired20 inference pilot after CPU PASS; PEFT0.21.2 naive safe_merge changes the shared embedding Parameter, while explicit head detachment preserves fp32 logits. Use B03 remote adapter and hash-selected train sources; cap0.75h,one GPU/process; retain existing F1/F2/G1-B gates. Evidence:work/v208-i08/cpu-report.json.

DECIDED v20.5: I08 preflight found acc9 lacks private B03 source access (HTTP403),before claim or GPU push. Grant scoped Viewer from the B03 owner to the authorized acc9 and preserve/verify competition-group Editor,then retry the same unlaunched probe. Evidence:work/v208-i08/launch.log.

DECIDED v20.8: G1-B01 OOM is a diagnosed runtime memory cause,not an H150 gate failure. Test disabling redundant LoRA input upcasts inside autocast and enabling expandable allocator segments; keep FP32 trainable adapters,exact rows/loss/schedule,one GPU/process and30s inference. A repaired fresh attempt is authorized; no budget exhaustion stop. Evidence:outputs/kaggle/v20-g1-b-01/collected/training-001.log.

LAUNCHED I08: v20-i08-merge-b-01 on acc9 at15:13VN;cap0.75h,private/group Editor verified;source B03 scoped Viewer and small-file hash verified;single GPU/process. CPU algebraic parity is not a CUDA/quality result. Evidence:outputs/kaggle/v20-i08-merge-b-01/launch/privacy.json.

DECIDED v20.8: B02 repairs the diagnosed G1 LoRA input-cast OOM with PEFT disable_input_dtype_casting spanning both autocast forward and checkpointed backward,plus expandable allocator segments. Tiny fp16 CPU tests preserve logits/loss/FP32 gradients exactly and remove29 redundant allocations. Preserve all3267 rows,order,rank64,LR2e-4,epoch schedule and G1 epoch-one gate; fresh12h attempt on acc11 after tests. Do not infer full-size CUDA memory pass from CPU parity. Evidence:work/v208-g1-memory/cpu-parity.json.

LAUNCHED v20.8: G1-B02 on acc11 at15:35VN,live RUNNING15:37VN,private/group Editor verified;fresh12h cap. Same3267 trajectories,order,loss,LR and gates;1669tests/33skips,Ruff and exact CPU forward/backward parity passed. First dataset status403 cleared on a later read of the same reference;no duplicate create/push. CUDA memory pass remains unmeasured. Evidence:work/v208-g1-memory/live-status.json and outputs/kaggle/v20-g1-b-02/launch/privacy.json.

USER-APPROVED current chat: add acc14 and acc15; authenticated15unique accounts,remaining24.030896944h and29.171181389h. DECIDED v20.5: verify both with private no-data/no-model CUDA/Internet probes,0.1GPUh each,180s code watchdog and360s kernel cap;live idle/quota check and claim required,external jobs preserved. Evidence:work/v208-accounts-14-15/quota.json.

| v20-acc14-gpu-smoke-01 | Newly authorized account can execute on T4 | CUDA operation/Internet,private/group Editor | 0.1 | PASS,COLLECTED;actual0.007044722h;remaining24.023852h |
| v20-acc15-gpu-smoke-01 | Newly authorized account can execute on T4 | CUDA operation/Internet,private/group Editor | 0.1 | PASS,COLLECTED;actual0.006859444h;remaining29.164322h |

DECIDED v20.5: admit acc14/15 to the ready pool after2/2CUDA/private-group PASS and1669tests/33skips,RuffPASS. Acc14 inventory had one ancient no-ref placeholder dated2010-04-01;skip only that exact non-resource sentinel,check every real kernel and preserve external jobs. Combined53.188174h remain;no new training without preregistration.

DECIDED v20.5: diagnose I08 with one private CPU-only mount probe on idle acc9,0GPUh,180s alarm/360s kernel cap. Source API lists exactly one B03 adapter and its config/README hashes match;the failed worker found no unique pinned directory without recording candidates. Test actual mounted paths/symlinks and all three file hashes before another GPU attempt;no training,model load or output-weight download. Evidence:work/v208-i08/b03-adapter-inventory.json and adapter-metadata-check.json.

LAUNCHED I08 diagnostic: acc9 v20-i08-mount-cpu-01,private/group Editor verified,CPU-only0GPUh;preserve F1/F2/G1-B02.

DECIDED v20.5: I08 failed because Kaggle rejected its B03 kernel source (invalidKernelSources),not because hashes or symlinks differ. Test an explicit version1 binding with a private no-run save before any GPU retry;0GPUh. Preserve G1-B02 because its ASR source is present in server metadata and has no rejected sources. B03 terminalERROR may explain binding refusal but is not yet causal evidence.

DECIDED v20.5: explicit B03 version1 binding is also rejected (1 invalid source,0 attached,private no-run,0GPUh). I08 will use a completed attachable F1/F2 checkpoint; do not repeat B03 mounts or change G1-B02. Evidence:outputs/kaggle/v20-i08-bind-v1-01/launch/binding.json.

DECIDED v20.5: preserve already-complete acc14/15 registration and CUDA probes; current15/15 distinct identities authenticate,acc14/15 retain53.188174h combined at16:16VN. No duplicate accounts or probes. Prepare G1 continuation while F1/F2/G1 run,retaining the exact local epoch-one gate and original attempt budget. Evidence:work/v208-resume-1618/quota.json.

DECIDED v20.8: G1 continuation implementation ready after1675tests/33skips and Ruff;training0648ad6 merged. It checks the saved local epoch-one decision,identical evaluated adapter,remote optimizer hash/base pins and original12h remaining budget,then resumes epochs2/3 without replaying epoch1. No GPU/quality result or continuation launch;wait for real parent evidence. Evidence:work/v208-resume-1618/continuation-readiness.json.

DECIDED v20.5: verify scoped private ASR2 read access for ready acc15 while F1/F2/G1 run;this prepares the user-approved optional G1-B2 arm if F2 wins. Keep all inputs private and preserve existing group/owner permissions. No training launch before measured LR evidence.

DECIDED v20.5: recover I08 now by streaming exactly the three hash-pinned B03 adapter files from authorized kernel output into a private acc9 dataset; no intermediate checkpoint on Mac disk, no evaluation labels/states. Official blob upload plus private dataset APIs avoid the rejected kernel-source binding. Verify hashes, group Editor and actual server attachment before the repaired <=0.75h paired20 GPU probe. Evidence: work/v208-i08/b03-adapter-inventory.json and prior invalidKernelSources receipts.

DECIDED v20.5: private B03 adapter transfer PASS,all three hashes match;launch acc9 CPU-only dataset mount/hash verification,0GPUh,180s code/360s kernel cap. Repaired I08-02 retains the same20inputs,worker,base and adapter;exact CPU notebook preflight PASS. Evidence:work/v208-i08/dataset-transfer/transfer.json and kaggle/jobs/v20-i08-merge-b-02/cpu-preflight.json.

DECIDED v20.5: F2 final fit gate FAIL while TF rises74.05->89.82 at epoch4;keep F1 and G1-B02 running,do not extrapolate convergence or select LR4e-4 from unmatched curves. Prioritize I08 because final F2 has12train/23H50timeouts under the fixed30s watchdog. Evidence:outputs/handoff/v20/f2-b-01-verdict/report.json.

DECIDED v20.8: repaired I08-02 on acc9 is now launchable:private dataset runtime mount and all3B03hashes PASS at17:37VN;fresh0.75h attempt fixes rejected kernel attachment,not a repeated unchanged run. Keep original20sources,strict paired gate,worker/base/adapter,30s watchdog and running F1/G1. Evidence:outputs/kaggle/v20-i08-mount-dataset-02/collected/collection.json.

LAUNCHED I08-02: acc9 at17:39VN,cap0.75h,private/group Editor and accepted dataset attachment verified. Repair changes only input transport and job identity;original strict paired20 gate retained. Evidence:outputs/kaggle/v20-i08-merge-b-02/launch/privacy.json.

This can change decision G1 inference recovery: quantify repeated prefill in completed F2 train traces and compare the FittedGoldSample path with the already-tested sample-local cache used by BEST; no repeated inference or held-out/public tuning.

DECIDED v20.5: register I09 and start CPU parity now; F2 train-only telemetry confirms repeated uncached prefill consumes32.35% of sample wall time and the B fitted path omits the sample-local cache already used by BEST. This is a distinct quality-recovery hypothesis,not a rerun of a frozen latency benchmark; preserve running F1/G1/I08 and every gate. Evidence:work/v208-prefill/analysis.json and scripts/wiseft_audio.py versus scripts/v20_g0_cuda.py.

| I09 sample-local cache | Restore prefix reuse for multi-call B rollouts | CPU parity;train20 noninferior,0errors,>=10% faster median,no extra timeouts | 0.5 | USER PRE-APPROVED v20.6;CPU PASS5.96e-8 logits/exact greedy/reset;1678tests33skips,RuffPASS;COMPLETE PASS:train20+10,timeouts2->0,errors0,median13.29%faster,17/20cache reuse;0.105770278h |

DECIDED v20.5: preserve I08 strict FAIL and allow a subsequent full quality evaluation despite the self-created no-baseline-timeout/parity sub-gate. The only differing source was previously timed out;18/18 completed predictions are identical,train20 improves+10points,timeouts2->0,median21.05%faster,errors0 and embedding hashes exact. This is measured timeout recovery,not evidence of numerical action drift on completed sources; G1/public/S2 thresholds remain unchanged.

DECIDED v20.5: choose newly-idle acc9 for I09 because its exact private B03 dataset mount/hashes are verified and8.851014h remain;acc14 source read403 adds avoidable permission work. Launch only after code commit,exact notebook preflight,fresh idle/quota and claim lock;CPU parity and full1678tests/33skips,Ruff passed.

DECIDED v20.5: launch I09 now onacc9,cap0.5h;CPU parity,1678tests/33skips,Ruff and exact sealed-notebook preflight PASS. Reuse I08 unmerged20 predictions as the pinned baseline,not a duplicate control;same adapter/base/inputs and cache-only inference change. Evidence:kaggle/jobs/v20-i09-cache-b-01/cpu-preflight.json;trainingfac518a merged.

DECIDED v20.5: I09 passes its registered train20 quality/runtime pilot;test joint I08+I09 on the same20train sources against retained successful I08 merged evidence before full held-out deployment. Both repairs recover+10points and remove2timeouts,so overlap may eliminate extra benefit;cap0.5h,no baseline rerun. Preserve running F1/G1-B02. Evidence:i09-cache-b-01-verdict/report.json and i08-merge-b-02-verdict/report.json.

| I10 merge plus cache | Different measured overhead reductions may compose | train20>=66.785714,0errors/no extra timeouts,median>=10%faster than merged9.815577s | 0.5 | USER PRE-APPROVED v20.6;CPU PASS8.94e-8/exact greedy/embeddings/reset;sealed126pins PASS;1679tests/33skips,Ruff PASS;COMPLETE PASS:train20 66.785714 unchanged,0errors/timeouts;median9.815577->8.244418s(-16.01%);17/20reuse;0.091495h |

DECIDED v20.5: launch I10 combined merge/cache onacc9 after CPU exact greedy/embedding/cache-reset parity,1679tests/33skips,Ruff and exact126pin notebook preflight. Compare only against retained merged20;cap0.5h. Input sources already pass actual mount/hash;fresh idle/quota claim still required. Evidence:work/v208-i10/cpu-parity.json and kaggle/jobs/v20-i10-merge-cache-b-01/cpu-preflight.json.

This can change decision G1 checkpoint acceptance: prepare a standalone full H150/A152 evaluation worker for the measured I08 transform and conditional I09 cache,using hash-pinned remote checkpoints and the existing held-out visible-input bundle. It must keep the30s watchdog and all labels/scoring local;no new GPU run before actual checkpoint receipts and launch preregistration.

This can change decision G3 full-data epoch feasibility: inspect the active single-GPU trainer for unnecessary full-vocabulary loss materialization or resume-schedule resets using source code only while G1 runs. Do not repeat data/mask audits or change active jobs; any new training recipe still needs a registered short measured test.

DECIDED v20.5: standalone G1 H150/A152 worker ready after1684tests/33skips and Ruff;use actual checkpoint receipts and source access before preparing/launching its3h evaluation. The trainer already selects only supervised logits and restores global optimizer/LR counters,so those two proposed causes do not justify changing active F1/G1. Evidence:work/v208-i10/g1-eval-readiness.json and trainer-review.json.

DECIDED v20.5: I10 passes its preregistered train-only interaction gate;bind the measured merged+cached transform into the future G1 evaluator and receipts. Keep all H150/A152/public gates unchanged;do not modify or relaunch running F1/G1. Evidence:outputs/handoff/v20/i10-merge-cache-b-01-verdict/report.json.

DECIDED v20.5: select the passed I10 transform for the next full G1 evaluation;1685tests/34skips,Ruff and an additional real tiny-model alpha/cache isolation test pass,training92bc66e merged. The early gate remains H150>=45/zero A152 errors;promotion and full G1 numbers unchanged. Actual G1 checkpoint still pending.

DECIDED v20.5: repair ASR mounted-file verification before G1 evaluation. Code inspection finds stage_asr creates verified read-only symlinks,while verify_files rejects every resolved target outside staging;active evaluate_g1 still uses a cross-device hardlink. Preserve default containment for models/adapters and permit only pinned ASR links under the explicit Kaggle input root;add an end-to-end staging/verification test. This can change decision G1 epoch-one evaluation readiness;do not alter active jobs.

DECIDED v20.5: ASR staging repair is complete in training7ebe548/mergedffafe97 with1685tests/34skips,Ruff and5targeted tests PASS. Preserve active G1-B02;use the prepared standalone evaluator on its retained checkpoint if old embedded ASR staging fails. Hash pins and explicit input-root containment remain enforced. Evidence:work/v208-resume-1918/asr-link-readiness.json.

DECIDED v20.5: test I11 norm/MLP-only training fusion because F2 exposure remains budget-limited and the calendar requires more full-data fitting. Source review rejects default fused-head replacement: it could bypass lm_head LoRA and our assistant-position loss. Preserve active jobs;CPU contract then <=0.75h paired single-T4 gradient/runtime diagnostic on original clean G0 sources;no long run from numerical evidence alone. Evidence:v208-i11-liger-paper/code and work/v208-liger/source-pins.json.

| I11 fused training blocks | More fitting within wall caps without changed objective | six paired losses/gradients finite,loss<=0.001,relativeL2<=0.01,median>=10%faster,memory no higher | 0.75 | COMPLETE FAIL:all6gradient relativeL2=3.14%-13.19%>1%;loss max0.00051874,median10.72%faster,memory lower;0.125904h;no training adoption |

DECIDED v20.5: F1 reaches95%TF at epoch6 but rollout fails85 with12timeouts. Keep G1 LR2e-4:matched epoch3TF and epoch4rollout/H50 do not establish4e-4 as the better recipe. Evaluate the retained F1 checkpoint with already-passed I10 merge/cache before spending on more training;pause I11 implementation for this higher-value gate recovery. Preserve original F1 verdict and all numerical gates. Evidence:f1-b-01-verdict/report.json and f2-b-01-verdict/report.json.

| F1-I10 epoch6 | Recover measured timeout losses without further fitting | Same TF>=95% and train100>=85;full H50 descriptive;30s watchdog | 2.5 | COMPLETE PASS:TF476/501=95.00998%;train10088.66667,0timeouts/0errors;H5045.55873,2timeouts/0errors;0.706396h;no extra training,no BEST promotion |

DECIDED v20.5: launch retained F1 epoch6 evaluation on now-idle owning acc12 using passed I10;recompute all501TF targets on the same merged stack plus full train100/H50. No original result overwritten,no training,new2.5h attempt. SourceCOMPLETE and actual adapter-config hash read required before claim;private/group access verified after push. Trainingc5a51cd merged.

DECIDED v20.5: reconcile the successful F1-I10 launch receipt instead of launching again;G1-B02 and F1-I10 are RUNNING19:41VN. Resume I11 CPU preparation while both quality jobs run. Acc14/15 remain registered and authenticated with53.188174h;no new account or GPU probe needed. Evidence:work/v208-resume-1942/status.json and accounts.json.

DECIDED v20.5: launch I11 on acc9 after final1691tests/35skips,Ruff,4real-model/contract tests and exact52pin notebook preflight. Reuse the verified private B03 dataset;paired backward only,no optimizer or checkpoint. Warm both implementations at all three lengths,keep FP32 LoRA/head gradients and default attention/loss;cap0.75h. PASS would authorize only a short fit-quality pilot. Evidence:work/v208-i11/readiness.json.

DECIDED v20.5: diagnose I11 SaveKernel HTTP400 using a private no-run validation,0GPUh;fresh inventory has no matching notebook and quota remains8.653748611h/reserved0. Save the full sanitized API error before choosing a transport repair;do not repeat a GPU run or change diagnostic data/recipe. Evidence:work/v208-i11/rejected-transport.json.

DECIDED v20.5: I11 no-run API diagnosis confirms source must be <1MB;the1.471MB notebook embeds the reviewed wheel. Preserve rejected files,fetch that same public wheel by exactSHA256 inside the worker,then replay exact bootstrap preflight and save to the title-resolved existing draft. No GPU run occurred;0.75h cap,data,adapter,numerical gate unchanged. Evidence:outputs/kaggle/v20-i11-liger-b-01/launch/slug-fixed-no-run-error.json.

DECIDED v20.5: preserve existing acc14/15 registration after20:18VN reauthentication;53.188174GPUh combined and0reserved. Prepare local I11 paired-result verification while F1-I10/G1 continue;no duplicate account or GPU readiness run. Evidence:work/v208-resume-2019/accounts.json.

This can change decision F1 rollout recovery after I10: decompose the completed train100 residual by timeout, state mismatch, call budget and output truncation using only existing training traces; no held-out/public tuning and no new inference.

DECIDED v20.5: F1-I10 passes the original fixed95%/85fit gate on retained epoch6 with unchangedTF and no additional training. Keep G1-B02 running and evaluate its actual checkpoint with measured I10;G1/public/S2 thresholds remain unchanged. Preserve I11 numerical FAIL;do not adopt fused training from runtime alone. Evidence:f1-i10-eval-01-verdict/report.json and i11-liger-b-01-verdict/report.json.

DECIDED v20.5: prepare explicit recovery of the G1 epoch-one continuation decision from the standalone I10 evaluation. The active sealed B02 worker uses os.link for mounted ASR before writing its spec/boundary, so a staging error can leave a complete checkpoint without those files. Bind recovery to the original epoch-one checkpoint and actual evaluation receipts, charge both jobs against the same12h attempt, keep H150>=45/zero A152 errors and never alter raw parent evidence. No continuation launch without the measured gate.

DECIDED v20.5: retain existing acc14/15 after20:49VN reauthentication (53.188174h combined,0reserved);no duplicate registration or repeated CUDA test. Gate-recovery trainingc85c600 merged after1698tests/35skips,RuffPASS;preserve raw parent evidence and charge standalone evaluation plus continuation to original12h. G1-B02 remainsRUNNING20:48VN;await actual checkpoint before evaluation launch. Evidence:work/v208-resume-2052/recovery-readiness.json and accounts.json.

This can change decision G1 epoch-one evaluation availability: prepare the previously verified private dataset transport for the exact parent checkpoint and receipts if its sealed ASR hardlink leaves the kernel inERROR; prior B03ERROR output was unattachable. No transfer or GPU launch before actual terminal file inventory.

DECIDED v20.5: start I12 CPU preparation now because F1-I10 has passed the original fit gate,opening the previously conditional G2-d direction. Full4972rollouts is not credible within3h;100 clean new-to-F1 gold sources x4 gives a measured yield/diversity test under the same3h cap. Require exact local full-score/state/no-extra-write verification and manual18/20;preserve active G1 and fixed gates. Transport fallback plan saved atwork/v208-resume-2052/g1-transport-plan.json;do not perform speculative source mutations.

| I12 verified sampled trajectories | Fitted B plus I10 can generate additional exact clean train histories | Local full state/call score1,zero errors/no extra writes,>=30distinct sources,manual>=18/20 | 3 | COMPLETE data gatePASS:400rollouts,127accepted/36distinct sources,manual20/20;36unique trajectories all duplicate existing gold call sequences;0added;1.223887h;no quality gain or unchanged scale |

DECIDED v20.5: launch I12 on owning acc12 after exact209pin notebook preflight and clean100source selection;reuse retained F1 epoch6 with measured I10,400sampled rollouts,3h outer cap,one GPU/process. Acc12 has24.359135h and0reserved at21:14VN;recheck inventory and claim before push. Gate recovery from actual G1 remains higher priority;G1-B02 RUNNING21:14VN. Evidence:work/v208-i12/readiness.json.

DECIDED v20.5: I12 local collector is ready after1705tests/35skips,Ruff and400synthetic CPU replay fixtures. Bind sealed source/base/adapter receipts,verify exact requested writes and full final state beyond the canonical hash,retain failed attempts,deduplicate accepted trajectories,and require the existing20row manual audit before inclusion. Gold-fixture replay rejected1original execution failure;this is collector validation,not model quality. Evidence:work/v208-i12/collector-readiness.json.

This can change decision G3 initialization/exposure: compare the frozen candidate token budget with measured F1/F2 training costs and primary evidence on continuing a successful task adapter versus restarting it. Use saved aggregate manifests/curves only;do not rerender data,change running jobs,or authorize G3 before the unchanged G1 gate.

DECIDED v20.5: add user-authorized acc16 after distinct-identity authentication and30h/0reserved quota; private no-data CUDA/Internet smoke<=0.1GPUh verifies readiness before assigning training. Preserve existing jobs,one GPU job/account and every gate. Evidence:work/v208-account-16/registration.json.

DECIDED v20.5: recover G1-B02 complete epoch1 (3267sources,3260updates/7skips,6.062979GPUh) through standalone I10 H150/A152;terminal ERROR is the diagnosed ASR cross-device hardlink after training,not a training failure. Actual config has fewshot_token_budget0,which the shared release validator incorrectly rejects;repair that no-demo contract without changing controller flags,checkpoint or gates. Cap evaluation3h charged to original12h. Evidence:outputs/kaggle/v20-g1-b-02/collected.

DECIDED v20.5: use the already-measured B03 private dataset transport for ERROR-parent G1 checkpoint recovery on its owning acc11,with exact provenance/epoch receipt/adapter hashes and no Mac weight files. Preserve the checkpoint directory tree;do not copy optimizer or labels. Evidence:work/v208-resume-2052/g1-transport-plan.json and work/v208-i08/dataset-transfer/transfer.json.

| G1-B02-I10 epoch1 | Recover the completed epoch after ASR staging failure | Early H150>=45 and zero A152 errors;full G1>=60/34.393463 unchanged | 3 within parent12 | INCOMPLETE_STOP: H1500.666667/117timeouts/0errors;A152startup mergeOOM,0rows;2.903413h,combined8.966392h;no public/G3 |

DECIDED v20.5: launch the prepared G1-B02 standalone evaluation on owning acc11 after exact sealed bootstrap and source-access checks;the measured private dataset transport preserves all five checkpoint paths/hashes. Reuse passed I10 and repaired ASR symlinks. Evaluation cap3h plus original6.062979h stays below12h;no new training or numerical gate change. Evidence:work/v208-g1-recovery/dataset-transfer/transfer.json.

DECIDED v20.5: actual private G1 dataset inventory exposes five flattened basenames,so preserve receipts and reconstruct the pinned checkpoint tree only in Kaggle temporary storage. Initial launch preflight stopped before any dataset or GPU mutation;repair the worker and retest before sealing03. No checkpoint,controller or numerical gate change. Evidence:outputs/kaggle/v20-g1-b02-i10-eval-02/launch/checkpoint-files.private.json.

DECIDED v20.5: acc16 CUDA readiness PASS at22:22VN;29.992638GPUh remain after0.007362h probe. Retain16accounts with one job/account and per-source access checks;do not repeat smoke.

DECIDED v20.5: launch G1-B02-I10 preparation03 after repaired flat-source staging passes1708tests/35skips,Ruff and588pin bootstrap. Preparations01/02 consumed0GPU;the first actual evaluation uses the same checkpoint/alpha1/I10/controller and3h cap within parent12. Evidence:work/v208-g1-recovery/staging-readiness.json.

This can change decision G1 continuation or a distinct lower-LR pilot: decompose saved epoch-one losses and gradients by chronology,gold/program source and masking using the existing3267step log and pinned training manifest. No model rerun,held-out tuning or corpus regeneration;do not alter the pending full H150/A152 evaluation.

DECIDED v20.5: register user-supplied acc17 after authenticated distinct identity,30GPUh/0reserved and0700/0600external credentials. Integrate shared selector/poller then private no-data CUDA/Internet smoke<=0.1GPUh on the idle account;preserve G1-eval03/I12. Evidence:work/v208-account-17/registration.json.

DECIDED v20.5: reconcile acc17 readiness without another registration. The failed launch stopped before claim/push: its recent existing notebook has no saved session (404), but authenticated metadata explicitly confirms GPU disabled and live quota is30h/0reserved. Preserve that CPU notebook;permit the preregistered private no-data smoke<=0.1h after fresh checks. Evidence:work/v208-account-17/inventory-diagnosis.json.

DECIDED v20.5: acc17 first private CUDA/Internet smoke is launched after resolving its preserved CPU-only draft;0.1h cap and competition-group Editor verified. Latest token is the same registered acc17;keep17accounts. I12 completed and was collected22:48VN for1.223887h;proceed to exact local replay/manual acceptance while G1 evaluation runs.

DECIDED v20.5: I12 passes its unchanged local/manual data gate but yields no novel action sequence:127/400accepted,36unique sources,manual20/20;all36already present as G3 gold. Preserve accepted evidence and candidate04=6980rows without duplicating easy successes. Do not spend on unchanged rejection sampling;prioritize the pending G1 held-out verdict. Evidence:outputs/handoff/v20/i12-rejection-b-01-verdict/decision.json.

DECIDED v20.5: saved G1 loss chronology justifies an optimizer/precision review before selecting continuation. Gold quarterly loss0.759/1.915/3.185/2.442 and U2loss0.044/1.413/1.915/1.146 rise together despite only7total skipped steps. Treat lower-LR stabilization as a hypothesis,not a gate verdict;keep full H150/A152 evaluation running. Evidence:work/v208-g1-recovery/epoch1-loss-diagnosis.json.

DECIDED v20.5: acc17 CUDA/Internet T4x2 PASS23:00VN,private/groupEditor verified,29.9919975h remain after0.0080025h. Retain17account pool;no duplicate account or repeated readiness probe. Existing CPU draft is preserved;check private sources for each future job.

DECIDED v20.5: preregister I13 lower-LR matched-prefix pilot because saved G1 loss jumps around source1400 across gold/U2;CPU exact1600-source order/pin/exclusion contract passes,projected training2.954h plus50x30s evaluation and setup fits4h. Keep pending G1 evaluation;develop one5e-5 arm without a control rerun,then unchanged G1/public gates. Evidence:work/v208-i13-lr/prefix-contract.json;USER PRE-APPROVED v20.6.

| I13 matched-prefix LR | Test optimization stability after the source1400 loss rise | all1600 sources;tail200 loss<=2.31955228;H50>=50;0errors | 4 | INCOMPLETE1546/1600sources;H50=61.866667/1timeout/0errors;3.552334GPUh;S2 uses5e-5+accum16 perv20.9 |

DECIDED v20.5: launch I13 on idle acc16 after fresh inventory/quota and private input checks. It has the highest CUDA-verified live quota29.992638h;preserve acc11 G1 evaluation and reuse saved baseline logs. One single-T4 process,1600-source prefix,LR5e-5,original9801-update schedule,H50 with I10,4h outer cap. Evidence:work/v208-i13-lr/readiness.json;trainingebaf87f merged.

DECIDED v20.5: I13 acc16 dataset creation succeeded but immediate GetDatasetStatus returned403 before any GPU claim/push. Subsequent authenticated metadata/files/status confirm the same private dataset ready with its two expected files;resume the existing launch and share/read it,without recreating the input or retrying a GPU run. Evidence:work/v208-i13-lr/dataset-diagnosis.json.

DECIDED v20.5: I13 first GPU attempt is submitted onacc16 after authenticated input read and private/groupEditor verification. The initial dataset-status403 resolved on the same dataset;no duplicate create or push. Exact1600-source prefix/5e-5/9801schedule/H50/I10,4h cap;G1 evaluation remains higher priority. Evidence:outputs/kaggle/v20-i13-lr-b-01/launch/privacy.json.

DECIDED v20.5: I13 local scorer ready after1714tests/35skips and Ruff;use exact matched baseline and full H50 local replay to decide scaling,never a training-loss-only pass. Keep original G1/public gates. Evidence:work/v208-i13-lr/scorer-readiness.json.

This can change decision next optimizer pilot: inspect primary-source evidence on small-batch LoRA stability/forgetting while I13 measures the lower-rate arm. Do not repeat closed ASR1.7B eligibility work or add another GPU arm without a distinct measured rationale.

DECIDED v20.5: retain I13 as the single-variable stability pilot after primary-source batch/optimizer review;batch1 is not itself a diagnosed defect and published LoRA optima depend on data scale. Saved preclip norm rises0.994to11.051 across chronology but does not identify cause. No new optimizer arm before actual G1/I13 quality. Evidence:work/v208-optimizer-research/decision.json;v208-opt-smallbatch-v2/code and v208-opt-lora-batch-v2.

This can change decision G1 public readiness: identify whether the retained Qwen3-2507 checkpoint and measured I10 stack already have an immutable public runner;prepare only missing gate-dependent plumbing while H150/A152 run. Do not launch public or inspect its task contents before local eligibility;no training data,controller or gate change.

DECIDED v20.5: prepare a G1 public entrypoint that imports the exact measured G1AudioSample and binds the checkpoint, alpha, ASR, controller and source hashes to the completed H150/A152 evidence. The existing public backend requires a Qwen3.5 FLA release package and cannot represent the measured Qwen3-2507 I10 stack. Keep public input staging/launch conditional on the unchanged PASS/FALLBACK_PUBLIC verdict; CPU fixtures only before that verdict. Evidence:scripts/kaggle_public_gate.py and scripts/v20_g1_evaluate.py.

DECIDED v20.5: restore all69 measured source files directly from the sealed G1 evaluation plan for public inference;two trainer files advanced after launch for I13,so copying the current checkout would break the measured snapshot. The74-file restored source imports in isolation and all69 measured hashes match;no public input read or GPU launch. Evidence:work/v208-public/source-readiness.json.

DECIDED v20.5: G1 public runtime is CPU-ready after1722tests/35skips,Ruff and isolated74-file import;training4b50209 merged. Restore measured69-source snapshot,then require actual PASS/FALLBACK_PUBLIC before opaque input staging/private two317sample jobs<=4h each. No public input read,launch,score or promotion. Evidence:work/v208-public/readiness.json.

This can change decision next full-fit recipe: inspect the existing function/parameter masking contract and its focused fixtures because masking is introduced for30% of G1 but absent from the passed G0 fit. Test only a concrete code-level mismatch if found;do not repeat a frozen-data census or launch an unmasked arm without evidence. Preserve running G1/I13.

DECIDED v20.5: retain17accounts because the latest supplied token exactly matches acc17;live authentication00:29VN confirms29.9919975h/0reserved. Preserve passed CUDA/private-group readiness without another registration or GPU probe. Evidence:work/v208-resume-0030/account.json.

DECIDED v20.5: retain existing30percent masking after focused code review and6fixture tests find no actionable schema/call/ASK mismatch. Do not infer masking quality or launch an unmasked arm;preserve G1/I13. Evidence:work/v208-mask-contract/decision.json.

DECIDED v20.5: prepare a conditional full G1 fit at5e-5 using the existing complete3267-source/9801-schedule/epoch-one-stop path,only after I13 actually passes its registered loss/H50 gate. I13 optimizer marks its1600-row subset as a complete epoch;the existing epoch continuation would skip1667sources,so do not reuse that continuation unchanged. One fresh<=12h attempt after PASS is covered by v20.8;no launch or inferred pilot result now. Evidence:scripts/v20_g0_cuda.py and scripts/v208_continue.py.

DECIDED v20.5: fix the I13 collector-to-scorer log reader before the running pilot finishes. The end-to-end preparation fixture reproduces KeyError:id:training logs contain source/epoch/attempt but the scorer used the sample JSONL reader requiring id. Use a training-log reader and retain exact order/attempt/loss/H50 validation;no GPU rerun or gate change. Evidence:scripts/v208_score_lr.py and tests/test_v208_lr_full.py.

DECIDED v20.5: I13 scorer fix and conditional full-fit handoff are ready after1725tests/35skips and Ruff,merged into autopilot. Preserve running jobs and require actual I13 PASS before preparing the original3267-source full fit at5e-5;I10 remains enabled for both held-out panels. Evidence:work/v208-lr-full/readiness.json.

This can change decision G3 one-epoch feasibility: update the existing21:42projection with now-collected G1-B02 timing and cached source lengths. Fit only observed step time versus token/target length,check held-back timing rows,and project the unchanged6980-row candidate. No rerender,quality inference,new GPU run or G3 gate bypass.

DECIDED v20.5: retain17accounts after latest user token matches acc17 exactly;live authentication01:08VN confirms29.9919975h/0reserved. Preserve existing CUDA/private-group evidence and external credentials;no repeated registration/probe. Evidence:work/v208-resume-0058/account.json.

DECIDED v20.5: use collected G1 timing to schedule G3:unchanged6980rows predict9.9969h for one epoch,19.9885h for two;held-back aggregate timing error<=0.502percent. A G1-style3h evaluation reserve cannot fit12h. Keep G3 conditional on real G1 PASS;design a G3-specific train/save boundary and budget final inference before launch,without silently truncating training or waiving numerical gates. Evidence:work/v208-g3-exposure/observed-projection.json.

This can change decision whether I12 has useful preference signal despite0novel accepted trajectories: inspect same-policy success/failure pairs on existing clean training parents,excluding timeout/execution-failure artifacts. Register CPU feasibility first;no new rollout,training or public data.

DECIDED v20.5: run I14 CPU paired-preference feasibility now;I12 zero novel accepted paths does not by itself exclude useful negatives. Require30distinct clean same-policy success/failure parents before development,no additional rollouts or optimizer change while G1/I13 run. Evidence:I14 card and existing I12 acceptance receipt;USER PRE-APPROVED v20.6.

| I14 reuse-only preferences | I12 success/failure distinctions may teach without new rollouts | >=30clean same-policy paired parents before GPU development | 0 | FAIL_CPU_DIVERSITY:10paired parents;26all-success/64all-failure;400rollouts preserved;no GPU or quality claim |

DECIDED v20.5: close I14 reuse-only scaling after10eligible paired parents<30. Gold-vs-failure or fresh sampling would be different hypotheses,not a waived data gate. Keep G1/I13 and candidate04. Evidence:work/v208-i14-preference/report.json.

DECIDED v20.5: prepare a conditional G3 train/save boundary while G1/I13 run;the unchanged6980-row candidate projects9.997training hours,so reusing the3h G1 held-out reserve would truncate the final epoch. Require a measured G1 PASS and matching recipe before any G3 preparation/launch,retain the12h cap,and evaluate G3 public separately under existing promotion gates. CPU fixture work only;no data regeneration,checkpoint download or GPU launch. Evidence:work/v208-g3-exposure/observed-projection.json.

DECIDED v20.5: stop G1-B02 development after complete H1500.666667<45 and117timeouts;A152 is unmeasured after merge-time OOM. Do not spend its remaining3.033608h to repeat failed gold inference or finish audio for this ineligible checkpoint. Diagnose the audio initialization order for future eligible recipes while I13 runs;retain all evidence and fixed gates. Evidence:outputs/handoff/v20/g1-b02-i10-eval-03-verdict/decision.json.

DECIDED v20.5: conditional G3 train/save runtime is ready after1730tests/35skips and Ruff,training7d87962 merged. Current G1-B02 is ineligible;keep candidate04 provisional and do not prepare/launch it. A future measured epoch-one G1 PASS must bind exact recipe and collection provenance before use. Evidence:work/v208-g3-runtime/readiness.json.

DECIDED v20.5: fix audio startup by attaching/merging the retained LLM adapter before allocating ASR2. Collected G1 H150 initialized successfully while A152 failed in LoRA merge;CudaAudioSample currently allocates ASR first. Preserve inference math,parameter limits,ASR and controller. Validate initialization order on CPU,then one private no-data CUDA startup probe<=0.25h;this does not rescue failed G1 quality or rerun its held-outs. Evidence:scripts/cuda_audio.py and collected G1 A152.log.

DECIDED v20.10: resume the merged user plan; preserve completed jobs and substantive historical edits. Commit only four banner-only changes. I13 is RUNNING02:01VN; implement S1/S3 with accumulation16,5percent warmup,clip1 and the fixed collapse guard. This can change decision S1/S3 launch and F1 audio readiness.

DECIDED v20.10: implement the mandatory collapse guard as resumable segments of at most800 sources, with optimizer/scaler/RNG/cursor retained remotely. Run the fixed20 H50 visible inputs with I10 before ending each segment; score only on the Mac, then require score>=30/timeouts<=4 and last200 loss<=1.25x running minimum before continuation. This preserves the no-evaluation-label upload rule. All segments and epoch evaluation count against the arm8h/12h cap; no source replay or schedule reset.

| S1 | Batch16 stabilizes full G1 | Fixed v20.9 collapse/epoch/G1 gates | 12 | STOP guard576sources: H20=25.25/6timeouts/0errors;loss200+30.51percent;1.3531375GPUh;no continuation or unchanged retry |
| S3 | Gold+B1/B6 without masking isolates synthetic exposure | Same fixed gates | 8 | First guard PASS800sources/H20=35.666667/1timeout/0errors/loss+2.497percent;2.958151h;seg02 RUNNING acc15 to finish1282-source epoch1;G1 pending |

DECIDED v20.10: runtime994d6b3 merged after1739tests/36skips,9targeted CPU Torch tests and Ruff. Exact model/AdamW save-reload parity PASS. Seal S1 onacc17 and S3 onacc15; both have full-arm quota. Reserve acc12 for the<=0.25h F1-I10+ASR2 no-sample startup probe. Evidence:work/v2010-guard/readiness.json and work/v2010-resume/quota.json.

| F1-audio-startup | Merge F1 epoch6 before ASR2 avoids the measured merge OOM | Initialization/I10/cache,LLM<5B,total<6B | 0.25 | PASS CUDA;total5.19385B,peak12.73857GiB;0.161604h;0samples,no quality claim |

| S4 | Ten-percent masking checks sensitivity versus S1 | Same fixed v20.9 collapse/epoch/G1 gates | 12 | STOP guard576sources:H20=28.333333/6timeouts/0errors;loss200+42.0989percent;1.534799GPUh;no continuation or unchanged retry |

DECIDED v20.10: repair observed HF429 with bounded Retry-After waits before S1/S3 new attempts;unchanged recipes/caps/guard,0sources previously trained. Repair audio source access under standing scoped-Viewer authorization before its first GPU attempt. Defer S4 until common downloader is fixed. This can change decision launch readiness.

This can change decision first Qwen3-2507 public eligibility: prepare an A152-only entrypoint for retained F1-I10 epoch6 while startup CUDA is pending. Reuse the fixed audio bundle, checkpoint hashes and G1AudioSample; require actual startup PASS before preparation and A152>=34.393463/zero errors before public. Do not rerun existing F1 gold panels.

This can change decision S-arm epoch-one continuation: the tested mid-epoch guard resume deliberately refuses completed epochs;add the missing full H150/A152 receipt and budget binding before allowing epoch2. CPU fixture work only;fixed45/zero-errors early gate and60/34.393463 full G1 thresholds remain.

This can change decision S-arm epoch-two continuation: complete the saved guard-to-H150/A152-to-resume binding and a sealed CPU roundtrip before any epoch transition;preserve all existing GPU runs and fixed thresholds.

This can change decision F1 diagnostic public readiness: bind A152-only scoring and the public reference to the retained epoch6 fit PASS under v20.9 section3. Do not require a nonexistent F1 H150 result or treat this diagnostic as a G1/G3 pass;unchanged A152 and promotion thresholds apply.

DECIDED v20.10: guarded epoch continuation is CPU-ready after1749tests/36skips and Ruff;training25ded6c merged. Retain sealed adapter/provenance and charge full held-out evaluation before epoch2. Next prepare F1 diagnostic scoring/public reference while five jobs run. Evidence:work/v2010-guard/epoch-readiness.json.

| F1-A152 | Retained fitted Qwen3-2507 may qualify for its first public diagnostic | A152>=34.393463,zero execution errors;promotion unchanged | 2 | FAIL corrected full152/152:A15224.846491<34.393463,6timeouts,0errors;0.830819GPUh;no public or unchanged retry |

This can change decision G3 warm-start readiness: the retained v20.8 G3 runtime starts from base and lacks the mandatory v20.9 guard. Prepare a conditional one-epoch path from the winning S-arm checkpoint,half its LR,full accepted data and the same800-source/loss/H20 guard. Require the actual clean G1 PASS and a feasible measured12h budget before freezing or launching;G3 probes are training diagnostics,not clean held-outs.

DECIDED v20.10: conditional G3 warm-start/guard path is CPU-ready after1757tests/37skips,Ruff,21CPU Torch tests and isolated76-source import;training26c85a7 merged. Require a real clean S-arm G1 PASS and measured training+segment-overhead+public evaluation<=12h before freeze or launch. Preserve candidate04. Evidence:work/v2010-guard/g3-readiness.json.

This can change decision G3 public readiness: the existing public reference requires A152/H150 from the candidate itself and cannot represent final G3 training that includes those sources. Bind a conditional final-checkpoint public reference to its clean source-arm PASS,complete guarded one-epoch receipt and cumulative12h budget;retain public score/replication/zero-error/S2 limits and never call G3 probes clean held-outs. CPU fixtures only until G3 is eligible.

DECIDED v20.10: I13 terminal INCOMPLETE does not meet its unchanged all1600-source gate;prepare S2 atLR5e-5+accumulation16 on now-idle acc16,12h arm cap with800-source guard,using the user-prescribed nonpass branch. Retain its measuredH50 and checkpoint;no unchanged rerun.

This can change decision F1 audio recovery and S-arm epoch evaluation: inspect the110input_error traces from the completed F1 A152 run and repair an identified input contract before any new GPU attempt. Preserve checkpoint,all outputs and numeric gates.

| S2 | Lower LR with batch16 after I13 incomplete prefix | Same fixed v20.9 collapse/epoch/G1 gates | 12 | STOP guard576sources:H20=34.0/6timeouts/0errors;loss+28.7632percent;1.357284GPUh;no continuation or unchanged retry |

DECIDED v20.10: F1 A152 input01 omitted382historical user WAVs for110samples;all110errors match exactly. Repair exporter and pre-GPU coverage check,retain every old artifact,create input02 with all511old files unchanged plus382missing WAVs,and rerun the same F1 checkpoint on the full fixed152panel. Two-hour diagnosed retry;no public,training or gate change. Use explicit input02 for future S-arm epoch prepare/score. Evidence:work/v2010-guard/audio-history-diagnosis.json,history-input-readiness.json.

DECIDED v20.10: conditional G3 public handoff is ready after1761tests/37skips,Ruff and isolated import. Preserve clean source-arm PASS,complete guarded final training and total12h including public;no actual G3 preparation before eligibility. Evidence:work/v2010-guard/g3-public-readiness.json.

This can change decision retaining an earlier lower-rate checkpoint as an inference-only candidate: inspect the already-collected I13 checkpoint and its H50=61.866667 evidence for full H150/A152 evaluation. Preserve INCOMPLETE1546/1600 pilot verdict and prescribed S2 accumulation16;no continuation training or G3 eligibility inferred.

| I15 retained I13 checkpoint | Lower-rate early checkpoint may already generalize | Reuse50exact H50;fullH150>=60/A152>=34.393463/zero errors;no G3 | 3 | FAIL full H15058.214286/A15229.142126;6/9timeouts,0errors;1.498984GPUh;no public or unchanged retry |

DECIDED v20.6: test retained I13 inference quality without rerunning training or its50completed gold predictions. Only100new gold+152audio after CPU parity;preserve I13 INCOMPLETE and S2 batch16. No G3 eligibility from this initiative. Evidence:I15 card and i13-lr-b-01-verdict.

DECIDED v20.10: I15 sealed inference-only runtime ready after1766tests/37skips,Ruff and30focused tests;trainingdd65430 merged. Preserve50exact prior gold predictions;100new gold+152audio<=3h. Complete scoped source read and live account/claim checks before launch onacc11;I13 remains INCOMPLETE and G3-ineligible. Evidence:work/v2010-i15/readiness.json.

This can change decision a distinct preference-learning pilot: assess gold-versus-failed complete training trajectories using already-verified I12 outcomes. Unlike closed I14, the chosen side is gold; do not label individual divergent actions wrong without branch evidence. Primary-source research and CPU serialization/ancestry/diversity only before any GPU or new objective.

| I16 gold-failure preferences | Verified whole-trajectory contrasts may learn from all-failure parents | >=30clean parents,exact native serialization,manual>=18/20 before GPU | 0 CPU | FAIL manual16/20<18;142 pairs/69 clean parents;four ambiguous negatives;all quarantined;no GPU |

DECIDED v20.10: close I16 gold-versus-failed scaling after manual16/20. Equivalent message/reminder wording, merchant aliases and commutative arithmetic are not reliable failure preferences despite exact scorer rejection. Preserve all142 pairs and prior I12 results;no training. Evidence:work/v2010-i16/audit-verdict.json.

This can change decision a preference-training pilot: test I17 structural witnesses after I16 identified semantically equivalent negatives. Reuse exact saved trajectories;no resampling of the failed I16 audit or new rollout.

| I17 concrete error preferences | A changed state plus a concrete write/typed-argument discrepancy removes ambiguous failure labels | >=30 clean parents;manual>=18/20;unchanged G1/public gates | 0 CPU | PASS data88pairs/45parents;manual20/20;9336max tokens;0GPU;objective/runtime gate pending |

DECIDED v20.10: I17 data passes20/20 after excluding35same-state and19free-text/no-witness pairs. Retain88pairs on45clean parents with exact saved observations and typed/write discrepancy;no new rollout or replay. Compare a bounded preference continuation against positive-only SFT before attributing any gain to preferences;fixed G1/public gates remain. Evidence:work/v2010-i17/audit-verdict.json.

DECIDED v20.10: retain the exact S1 guard STOP after576sources;all three fixed limits fail. Do not relax the guard or replay this recipe. Keep active S2/S3/S4 and I15;use the released account only for a distinct registered pilot after its CPU contract. Evidence:outputs/handoff/v20/s1-seg01-r02-verdict/report.json.

This can change decision I17 objective and GPU feasibility: validate exact memory-bounded sequential gradients for positive all-turn SFT plus current-trajectory preferences. Keep the unchanged positive-only arm as the control,all88fixed pairs,observations masked and EOS supervised;no new replay or manual audit.

| I17-P | Witnessed-error preference plus matched all-turn SFT | Joint pilot:P H50>=50/S+3,train45>=S+5;zero errors,no extra H50timeouts;complete88pairs | 2 | FAIL paired pilot:complete88pairs;H50=50.939683 equals S;train45=33.148148(+4.444444<5);0errors,0/2timeouts;19updates/3skips;1.231015GPUh;no scale |
| I17-S | Matched positive-only SFT control for I17-P | Same88pairs/22attempts/F1epoch6/45train+50H50;comparison required | 2 | COMPLETE retained control:train45=28.703704/H50=50.939683;0errors,0/2timeouts;19updates/3skips;0.846674GPUh;paired I17-P FAIL |

DECIDED v20.10: I17-P/S CPU runtime passes1771tests/40skips,Ruff and both sealed imports;traininga130506 merged. Launch matched88pair/22attempt arms from F1epoch6 on acc17/acc10 only after actual private source reads and live inventory/quota claims;2h each. Existing five jobs preserved. Evidence:work/v2010-i17/runtime-readiness.json.

This can change decision the next guarded stability pilot: use retained S1/F1/I13 optimizer and probe receipts to distinguish demonstrated loss divergence from insufficient early optimizer exposure under accumulation16. Preserve the exact S1 STOP and all fixed guard limits;do not relaunch any recipe or rescore completed panels.

This can change decision a stratified warm-start pilot: decompose the already-recorded S1/I13 loss windows by existing gold/synthetic/masked metadata and gradient norms. Test whether changing only training order would address observed composition drift;do not alter the guard or reverify frozen data.

DECIDED v20.10: preserve acc10 three unsaved drafts. The only GPU-configured draft has status404/currentVersionNumber null,latest metadata8Nov,and zero reserved GPU hours;the SDK defines reserved time as currently-running sessions. Treat this exact unsaved/no-session case as a preserved idle draft after fresh checks;do not waive checks for any saved or active GPU session. Resume the already-prepared I17-S first push onacc10 without changing another notebook. Evidence:work/v2010-i17/acc10-live-inventory.private.json and installed Kaggle SDK ApiAcceleratorQuota.

DECIDED v20.10: close F1 diagnostic public preparation after corrected A15224.846491 fails34.393463 with0execution errors;the input defect is repaired but this model is not eligible. Preserve S4 STOP at576/H20=28.333333/6timeouts and active S2/S3/I15/I17. Evidence:outputs/handoff/v20/f1-a152-02-verdict/report.json and s4-seg01-dlfix-verdict/report.json.

This can change decision the conditional I18 continuation pilot: bind the retained I13 adapter and actual1546-source prefix to the untouched3267-source G1 manifest,derive the complementary1721sources and verify clean ancestry without new replay. CPU only while S2/S3 verdicts are pending;never relax a failed guard.

| I18 retained-prefix completion | Learned I13 initialization plus new remaining coverage may avoid weak initial tool behavior | Existing guard,then fixed full G1/A152 gates;exact clean3267 coverage | 0 CPU;conditional4h pilot | STOP guard240sources:H20=70.666667/0timeouts/0errors;loss+31.715942percent;0.619284GPUh;no training continuation;checkpoint retained |

This can change decision G3 feasibility within12GPUh: combine the already-measured full-data training projection with now-completed guard segment overhead and corrected F1 audio throughput. Produce a bounded forecast,not a quality claim;do not rerender data or run a latency-only job. A launch still requires actual G1 PASS and feasible total training/guard/public budget.

DECIDED v20.10: G3 remains conditional after total forecast15.18-15.25h exceeds12h when measured guard and audio overhead are included. This is a forecast across different checkpoints,not a definitive runtime verdict. Reforecast only from a passing G1 arm;retain its public/fallback path and never exceed the cap. Evidence:work/v2010-g3-budget/forecast.json.

DECIDED v20.5: prepare and CPU-test only the I18 pilot runtime after its exact coverage contract passes;the condition on S2/S3 applies to the GPU launch,not reversible runtime preparation. Use a single1721-source tail epoch from retained I13 weights,fresh optimizer,unchanged800-source/loss/H20guard,then full clean H150/A152. No epoch2 or G3 launch is implied. Evidence:work/v2010-i18/coverage.json.

DECIDED v20.10: retain S2 STOP because its6timeouts and28.7632percent loss rise fail the unchanged guard despite H20=34.0. Finish conditional I18 CPU runtime while S3/I15/I17 run;do not launch I18 until both S2/S3 first guards are noncontinuable. Evidence:outputs/handoff/v20/s2-seg01-verdict/report.json.

DECIDED v20.10: conditional I18 runtime ready after1776tests/40skips,Ruff and exact154pin notebook/import preflight;training5a5def8 merged. Reuse completed tests,retain800-source guard and all numerical gates. S3/I15/I17-P/S remain RUNNING04:39VN;I18 GPU still waits for noncontinuable S3. Evidence:work/v2010-i18/runtime-readiness.json.

This can change decision whether constrained tool decoding merits a quality pilot: compare primary-source small-model structural-versus-semantic evidence and existing F1 train residual diagnosis;do not rerun inference or audit frozen data. Reject the idea if existing evidence supports only syntax repair with little local headroom.

DECIDED v20.10: keep native inference after new small-model constraint literature;no grammar pilot without a demonstrated local structural failure mechanism. Existing residual diagnosis reused,0GPU/no repeated audit. Prioritize running S3/I15/I17 and conditional I18. Evidence:work/v2010-decoding/decision.json.

This can change decision I18 full-gate/public readiness: inspect the existing epoch/public handoff against the retained-prefix completion contract. CPU fixtures only if a concrete missing binding is found;do not rebuild prepared inputs or bypass S3/quality gates.

DECIDED v20.10: bind the saved epoch guard and cumulative budget before the generic public-reference helper consumes its inner quality report. Add a local-only preparation bridge; do not change sealed I18 training inputs, inference, numerical gates or the S3 launch condition. Evidence:work/v2010-i18/epoch-public-gap.json.

DECIDED v20.10: use the tested local epoch-public bridge after a measured guarded S/I18 epoch;1779tests/40skips,Ruff PASS,training0f05000 merged. Exact prepared I18 source pins remain unchanged;no runtime rebuild or GPU. Evidence:work/v2010-i18/epoch-public-readiness.json.

This can change decision G3 feasibility within12GPUh: check whether two independent inference processes on the already allocated T4 pair reduce charged public evaluation time without DDP,extra predictions or changed sample behavior. Reuse existing quota/runtime receipts;do not launch a latency-only rerun or public inference before its quality gate.

DECIDED v20.10: no separate dual-inference latency pilot. Reuse existing G0 independent-GPU implementation if a passing G1 throughput forecast needs it;ideal public halving alone still forecasts13.78-13.85h>12. No GPU/public input/quality claim. Evidence:work/v2010-parallel-inference/decision.json.

DECIDED v20.10: close I15 public preparation after complete H15058.214286/A15229.142126 fails both registered thresholds. Preserve retained checkpoint,exact fifty-row reuse,I13 INCOMPLETE and active S3/I17. I18 remains conditional on the S3 guard,not on I15 quality. Evidence:outputs/handoff/v20/i15-heldout-01-verdict/report.json.

This can change decision whether I15 has a distinct runtime-recovery pilot: inspect only the nine newly collected A152 timeout traces and their existing scoring outcomes. Compute the maximum recoverable score before considering a change;no new inference,public inputs or frozen-data audit. Close if runtime recovery cannot meet the unchanged audio gate or lacks a concrete mechanism.

DECIDED v20.10: no I15 runtime-recovery pilot from empty timeout traces;the unchanged audio threshold requires8of9perfect recoveries without any other regression. Preserve native inference,30s watchdog,I15 FAIL and current S3/I17/I18 gates. Evidence:work/v2010-i15-timeout/decision.json.

This can change decision G3 training feasibility: inspect the pinned Qwen3 SDPA grouped-query dispatch against T4 support. Native GQA may choose math attention when Flash is unavailable;determine whether the current code already repeats KV heads and uses efficient attention before proposing any pilot. Read code and primary backend documentation only;no model load or repeat of I11 norm/MLP fusion.

DECIDED v20.10: reject the SDPA math-fallback hypothesis against current sealed custom attention;the proposed repair is already implemented. No runtime change or GPU;keep G3 feasibility conditional on measured winning-arm throughput. Evidence:work/v2010-attention-dispatch/decision.json.

DECIDED v20.10: conditional S3 resume preflight must compare against its resulting sealed source snapshot,not newer unrelated training files. Existing prepare_resume/freeze_source/preflight helpers suffice;no code change or actual resume before S3 CONTINUE. Evidence:work/v2010-s3-continuation/handoff.json.

DECIDED v20.10: retain completed I17-S despite3normal scaling skips;all88pairs/22attempts and95rollouts are complete. Evaluate the still-running preference arm before attributing a gain or authorizing development. Evidence:outputs/handoff/v20/i17-s-01-verdict/report.json.

DECIDED v20.10: close I17-P/S at the fixed joint pilot after complete matched arms;H50 difference0 and train45 difference4.444444 miss3/5 thresholds. Preserve all outputs and skipped-step evidence;no unchanged retry,scale or public eligibility. Continue actual S3 guard monitoring and conditional I18. Evidence:outputs/handoff/v20/i17-paired-01-verdict/report.json.

This can change decision the ASR recipe for a passing G1 candidate: investigate inference-time contextual ASR using only request-visible tool vocabulary and prior conversational text. Read primary-source gains and counter-evidence plus existing implementation;no test data,model load,per-ID rules or repeat of completed ASR screens. Close if the available ASR2 interface cannot support a distinct cheap quality pilot.

DECIDED v20.10: retain ASR2 after new context-quality evidence; the current visible-context interface already exists and its local rejection stands. No new model run or repeated screen. Evidence: work/v2010-contextual-asr/decision.json.

This can change decision a new inference-quality pilot on the retained Qwen3-2507 checkpoint: assess training-only retrieved demonstrations using existing native support and primary small-model tool-use evidence. This is distinct from closed per-demo filters and old Qwen3.5 selectors;require clean ancestry,existing30s/context limits and a fixed paired quality gate before GPU. No public inputs or repeated training.

| I19 | Existing clean MMR examples transfer to retained Qwen3-2507 | H50>=64.866667,complete50,0errors,no extra timeouts;CPU provenance first | 1 | FAIL H50=38.761905 versus61.866667;8/1timeouts,0errors;0.398973GPUh;no scale |

DECIDED v20.10: S3 first800-source guard CONTINUE:H20=35.666667/1timeout/0errors,loss+2.497percent,2.958151GPUh. Resume exact retained state within8h;I18 remains conditional. Evidence:outputs/handoff/v20/s3-seg01-r02-verdict/report.json.

DECIDED v20.10: resume S3 onacc15 as v20-s3-seg02 from800/1282sources after actual CONTINUE;sealed152pin/source-import/bootstrap preflight PASS. Segment<=3.5h,aggregate8h,full epoch H150/A152 next;no I18 launch.

S3 seg02 LAUNCHED acc15;482remaining sources in epoch1;3.5h segment/8h aggregate;private/group/access verified. Evidence:outputs/kaggle/v20-s3-seg02/launch/privacy.json.

This can change decision a distinct pretrained tool-transfer pilot: inspect primary-source evidence for native non-thinking Qwen3-2507 descendants below5B that already received broad tool training. Prior I05 fails under thinking-template/time limits;do not repeat it,change the fixed output budget,download weights or launch without exact licence/template/size evidence and a distinct measured mechanism.

DECIDED v20.10: I19 runtime ready after1782tests/40skips,Ruff,184pins and50initial-state parity checks. Launch acc16/v20-i19-demo-h50-01 under1h cap after actual private I13 read/live inventory/quota claim;no control inference repeated.

This can change decision S3 full-epoch evaluation cost and no-repeat compliance: inspect whether the final guarded H20 uses the exact epoch checkpoint and full-evaluation renderer. If identical, reuse those20 saved predictions and execute only the remaining130gold plus152audio;preserve complete H150,all fixed gates and cumulative8h cap. No new model inference or frozen-data audit.

DECIDED v20.10: twenty S3 probe inputs/initial states match fixed H150 exactly;the changed v20_g0_cuda file retains identical FittedGoldSample/align_adapter_inputs. Add a sealed reuse contract before actual epoch evaluation,retaining measured checkpoint/guard/input/source identity and all150gold/152audio outcomes. No source training/runtime rerun;S3 continues unchanged. Evidence:work/v2010-s3-epoch/decision.json.

DECIDED v20.10: exact final-H20 reuse is ready after1786tests/40skips,Ruff,format and77-pin sealed fixture;training9b7a88e merged. Preserve20measured outcomes and run only130new gold plus152audio after actual epoch CONTINUE. No repeated tests/inference or relaxed gates. Evidence:work/v2010-s3-epoch/runtime-readiness.json.

| I20 external native tool adapter | Broad API supervision may transfer without new training | H50>=64.866667,50complete,0errors,<=1timeout;full G1/public gates later | 1 | FAIL attempt02:complete50,H50=19.666667/9timeouts/0errors;0.466544GPUh;no scale;attempt01 ERROR0.020778h retained |

DECIDED v20.6: prepare I20 inference-only pilot from the pinned native Qwen3-2507 projection adapter after CPU eligibility PASS. Existing I10 merge requires a trained output head;this adapter has none,so preserve unchanged embeddings/head with safe projection-only merge and cache. No thinking-template repair,output-budget change,baseline rerun or training. Evidence:work/v2010-tool-transfer/feasibility.json.

DECIDED v20.10: I20 runtime ready after1790tests/41optional skips,4CPU Torch projection-merge tests,Ruff and183-pin sealed import/bootstrap/state checks;traininga31736c merged. Launch acc17/v20-i20-tool-h50-01<=1h after actual pinned-source read and live quota/inventory claim;no baseline rerun or training. Evidence:work/v2010-tool-transfer/runtime-readiness.json.

This can change decision I18 scheduling: compare the actual passing S3 first guard with retained I13 initialization and inspect the prepared launch condition. The first S3 H20 is35.666667 while the same retained I13 subset is63.166667;both have1timeout. Determine whether a parallel bounded continuation can measure a distinct useful candidate sooner without delaying S3 or changing any numerical guard. Do not recast S3 CONTINUE or I13 INCOMPLETE.

DECIDED v20.10: close I19 H50=38.761905/8timeouts. Repair I20 early import path and test the actual isolated worker before distinct retry;retain fixed1h/H50 gates. Evidence:outputs/handoff/v20/i19-demo-h50-01-verdict/report.json and I20 collection/log.

DECIDED v20.5/v20.6: replace the agent-created I18 wait-for-S3-failure condition with a distinct parallel4h pilot on releasedacc16 after actual S3 CONTINUE. Preserve S3 priority/8h,I13 INCOMPLETE,immutable1721-source tail,fixed800-source/loss/H20 guard and12h total. Refresh only the launch validator;no input regeneration or model rerun. Evidence:work/v2010-i18/parallel-decision.json.

DECIDED v20.10: launch diagnosed I20 attempt02 onacc17 after1791tests/41skips,Ruff and actual sealed-worker import PASS. Refresh only worker path plus job identity;retain original failed attempt,183pins,50inputs,1h cap and all quality gates. Evidence:work/v2010-resume-0619/i20-retry-readiness.json.

I20 attempt02 LAUNCHED privately onacc17 with fixed1h cap and unchanged H50 gate. Evidence:outputs/kaggle/v20-i20-tool-h50-02/launch/privacy.json.

DECIDED v20.10: I18 parallel launch ready after1792tests/41skips,Ruff and exact154-pin preflight. Launch acc16/v20-i18-seg01<=4h with12h total quota required,unchanged800-source guard;S3 continues independently. Evidence:work/v2010-i18/parallel-readiness.json.

This can change decision a distinct audio-domain adaptation pilot: inspect primary-source evidence and existing train-only ASR2 transcript assets for teaching the LLM to interpret ASR noise. This differs from closed ASR-model continuation and contextual-ASR inference. Exclude all A152/H150 ancestry,public/private inputs and semantically ambiguous substitutions;do not load a model or regenerate transcripts. First establish whether an eligible paired corpus already exists and whether gold/audio differences are actually measured on matching IDs.

I18 LAUNCHED privately onacc16 after live source/quota/inventory/claim checks. S3 preserved;4h pilot and12h total. Evidence:outputs/kaggle/v20-i18-seg01/launch/privacy.json.

| I21 ASR-noise continuation | Matched noisy versus clean agent training may improve audio | CPU64clean noisy sources/manual>=18of20;paired A152+3 and>=34.393463,H50>=59.866667,zero errors,no extra timeouts | 0 CPU;conditional2h per arm | FAIL manual10/20<18;127screened candidates all quarantined;0training rows/0GPU;no scale |

DECIDED v20.10: close I21 after fixed semantic audit10/20;numeric-digit and literal filters miss spoken-number loss and corrupted historical user requests. All-turn targets cannot safely be retained. Preserve all artifacts;no GPU,filter relaxation or replacement audit. Evidence:work/v2010-asr-noise/audit-verdict.json.

This can change decision S3 full-epoch evaluation and possible second-epoch launch: bind the already-tested20-output reuse path to exact commands and the remaining8h budget. Reuse all existing CPU/runtime evidence;do not prepare or launch an evaluation before actual epoch CONTINUE,rerun tests,or start an epoch that the measured remaining budget cannot support.

DECIDED v20.10: S3 full clean epoch evaluation takes priority over another epoch. Reuse the existing tested20prediction contract and prepare130new gold/152audio only after actual complete CONTINUE. Retained-cost forecast exceeds remaining8h budget for a second complete epoch;reassess using actual segment/evaluation costs,without a numerical gate change. Evidence:work/v2010-s3-epoch/actual-handoff.json.

This can change decision a distinct small-base transfer pilot: inspect official Ministral3-3B tool-use,language,licence and actual architecture evidence,which is absent from retained v20 model decisions. Require a stronger concrete multi-turn mechanism and a cheap native-runtime path before any download or GPU. Do not reopen closed Phi/Granite/Smol/Hammer/FunReason screens or interrupt S3/I18/I20.

DECIDED v20.10: no Ministral3 pilot now;primary evidence does not justify a distinct native runtime ahead of S3/I18/I20. Rounded size is not exact eligibility. No weights/GPU;not a measured quality FAIL. Evidence:work/v2010-ministral-direction/decision.json.

DECIDED v20.10: close I20 after actual50/50 H50=19.666667/9timeouts fails64.866667/<=1. Preserve0errors,0.466544GPUh,retained control and diagnosed attempt01;no full held-out expansion or training. S3/I18 remain active;BEST unchanged. Evidence:outputs/handoff/v20/i20-tool-h50-02-verdict/report.json.

DECIDED v20.10: preserve I18 training STOP after loss+31.715942percent exceeds25 despite H20=70.666667/0timeouts. Retain the measured snapshot and all raw evidence;do not resume the1721-source tail or infer G1/G3 PASS. S3 continues independently. Evidence:outputs/handoff/v20/i18-seg01-verdict/report.json.

This can change decision a measured inference candidate: evaluate the retained I18 snapshot despite its mandatory loss STOP,using the exact20already-computed outcomes plus130new H150 gold and152A152 audio. I18 H20=70.666667/0timeouts versus retained I13 subset63.166667/1timeout is a small-panel signal,not a full-gate pass. Preserve training STOP and prohibit G3 eligibility;no source training,guard changes or repeated predictions.

| I22 retained I18 snapshot | An early stopped snapshot may improve full clean inference | H150>=60,A152>=34.393463,complete panels/0errors;public/S2 later;no training continuation/G3 | 2.5 | COLLECTED I22_FAIL H15058.514286<60/A15235.753968>=34.393463;0errors,7gold/6audio timeouts;1.554659h;I18 STOP/G3 ineligible |

DECIDED v20.10: I22 snapshot runtime ready after1796tests/41skips,Ruff and977sealed pins. Launch acc16/v20-i22-heldout-01<=2.5h after actual source/live quota/inventory checks;reuse20prior outcomes,130new gold/152audio,keep I18 STOP and G3 ineligible. Evidence:work/v2010-i22/runtime-readiness.json.

This can change decision a distinct output-head stability pilot: inspect whether our custom all-linear target set trains the tied vocabulary head that standard PEFT all-linear excludes. Compare primary-source evidence and existing adapter contracts before any ablation or training;preserve I22,S3,all guards and native inference limits. No repeated model inference or frozen-data audit.

| I23 frozen output head | Head preservation may stabilize body fitting | 800sources/CONTINUE/H20>=40/0errors/<=4timeouts;G1 unchanged | 4pilot,12total afterPASS | STOP576sources;loss+66.358987percent>25;H20=34/2timeouts/0errors;1.504403h;pilotFAIL/no continuation |

DECIDED v20.6: prepare controlled I23 training-time head freeze after primary evidence. Keep zero-initialized head factors in saved adapter shape for I10 compatibility;CPU parity before GPU. Evidence:work/v2010-output-head/decision.json.

DECIDED v20.10: S3 epoch1 completes1282sources and final guardCONTINUE:H20=54.0/0timeouts/0errors;4.889112h charged,11199seconds remain. Prepare full clean epoch verdict using20retained+130newgold+152audio;no repeated inference or second epoch before actual gate and feasible budget. Evidence:outputs/handoff/v20/s3-seg02-verdict/report.json.

S3 epoch1 evaluation LAUNCHED acc15;20retained+130newgold+152audio;3h segment/8h arm;private/group/access verified. Evidence:outputs/kaggle/v20-s3-epoch01-eval-01/launch/privacy.json.

This can change decision I22 public handoff: confirm the existing retained-snapshot scorer and public-reference validation recognize I22-I18 while preserving training STOP/G3 ineligibility. Reuse existing source/tests;no new inference or public inputs before its actual complete verdict.

DECIDED v20.10: use the already-implemented I22 retained-snapshot public path only after actual full PASS;no new code or inference. Preserve I18 STOP,G3 ineligibility and all public gates. Evidence:work/v2010-i22/public-handoff.json.

DECIDED v20.10: I23 runtime ready after1801tests/43optional skips,Ruff,4CPU Torch tests and153sealed pins;training8c34154 merged. Launch acc17/v20-i23-seg01<=4h after live idle/quota/input/claim checks;only head trainability changes from retained S1. Preserve all guards and fixed pilot/G1/public gates. Evidence:work/v2010-output-head/runtime-readiness.json.

This can change decision G3 budget feasibility: follow the retained conditional Turing FlashAttention lead now that the guarded total forecast is15.18-15.25h>12. Inspect exact native GQA,backward,mask and pinned-runtime compatibility plus primary benchmark limits before any implementation or GPU. Distinct from closed I11 norm/MLP fusion;do not repeat the rejected SDPA math-fallback diagnosis or presume whole-model speedup.

DECIDED v20.10: defer external Turing kernel after exact API/build/tree review;no licence path/detected licence,unverified Torch2.11 compatibility,and no whole-model gain. No implementation,GPU or changed G3 cap. Evidence:work/v2010-turing-feasibility/decision.json.

| I24 gold-only update dose | Lower-rate batch1 may learn before first guard | 800sources/CONTINUE/H20>=40/0errors/<=4timeouts;full G1 unchanged | 4pilot,12total afterPASS | LAUNCHED acc14;153pins;exact S3 inputs;4h pilot/12h total only afterPASS;private/group/access verified |

DECIDED v20.6: prepare I24 from retained S3 bytes withLR5e-5/batch1. The measured exposure gap motivates a distinct recipe,not a claim that batch alone caused collapse. Keep every guard/held-out/public threshold and actual budget accounting. Evidence:work/v2010-gold-dose/decision.json.

DECIDED v20.10: I24 runtime ready after1806tests/43optional skips,Ruff and153sealed pins;traininge166f2e merged. Launch acc14/v20-i24-seg01<=4h after live idle/quota/input/claim checks. Exact S3 source/order/inference retained;fixed guard and pilot/G1/public gates unchanged. Evidence:work/v2010-gold-dose/runtime-readiness.json.

DECIDED v20.10: reconcile the completed I24 launch from private receipts and live claim;incoming summary was stale. Preserve the first push,all tests/sealed files and S3/I22/I23;do not relaunch. Evidence:work/v2010-resume-0815/reconciliation.json.

This can change decision a distinct guarded training recipe: assess separate LoRA A/B learning rates using primary LoRA+ evidence and the existing FP32 optimizer/adapter contract. Equal A/B rates are used by the running arms;require exact rate interpretation and counter-evidence before an initiative or GPU. Preserve all active jobs,guard numbers and clean full gates.

| I25 unequal LoRA factor rates | Slower A may improve stable gold fitting | 800sources/CONTINUE/H20>=40/0errors/<=4timeouts;G1 unchanged | 4pilot,12total afterPASS | LAUNCHED acc12;154pins;B5e-5/A1.25e-5;4h pilot/12h total afterPASS;private/group/access verified |

DECIDED v20.6: prepare controlled I25 B/A ratio4 with exact I24 data,initialization and inference. Literature supports an experiment,not a causal diagnosis or promised gain. Evidence:work/v2010-lora-rates/decision.json.

DECIDED v20.10: I25 runtime ready after1810tests/44optional skips,5CPU Torch checks,Ruff and154sealed pins;training3d4c19e merged. Launch acc12/v20-i25-seg01<=4h after fresh live idle/quota/input/claim checks. Exact I24 data,order,initialization and inference retained;B5e-5/A1.25e-5 persist across resume. All guard/G1/public gates unchanged. Evidence:work/v2010-lora-rates/runtime-readiness.json.

This can change decision whether the running I22/S3 audio gates measure the trained conversation contract: inspect gold versus audio history rendering and transcription handoff in the exact retained source. The missing-WAV exporter defect is already fixed;do not repeat its audit,read public inputs,load models or infer an ASR effect from unmatched H150/A152 panels. Use existing fixtures and stop if no distinct mismatch is found.

I25 LAUNCHED privately onacc12 with exact I24 source/order/initialization and separate factor rates;4h pilot/12h total only afterPASS. Fresh idle inventory,quota,actual input read and claim lock verified. Evidence:outputs/kaggle/v20-i25-seg01/launch/privacy.json.

DECIDED v20.10: retain pending I22/S3 audio gates after exact sealed-source history contract check;152rows/382historical user turns preserve item and native-message identity under gold substitution,while independent ASR sentinels override every user transcript. No rendering fix or new inference. Evidence:work/v2010-audio-contract/decision.json.

This can change decision a distinct guarded data-order recipe: inspect existing S1/S2/S4 loss traces and sealed source order around their shared576-source stop. Determine whether the loss guard sees a source-distribution transition rather than assuming optimizer collapse. No guard relaxation,new model inference or re-audit of frozen data;close if prior evidence already resolves the mechanism.

DECIDED v20.10: no data-order pilot from retained576-source stops;source shuffling is exact and each arm independently fails H20 with6timeouts. Source-group reweighting is descriptive only and cannot revise the loss guard. Preserve all stopped runs and active S3/I22/I23/I24/I25. Evidence:work/v2010-loss-order/decision.json.

This can change decision whether ASR or agent behavior is the larger audio bottleneck: locate any already-computed same-checkpoint A152 gold predictions,then assess a bounded paired gold diagnostic using retained audio outcomes. No repeated inference,public inputs,controller changes or attribution from disjoint H150/A152 panels. Use this only to choose a concrete subsequent direction.

DECIDED v20.10: retain pending I22/S3 full gates;existing exact-checkpoint gold coverage has0/152A152matches. Do not attribute disjoint H150/A152 differences to ASR. A conditional<=1.75h paired gold diagnostic may follow the stronger complete outcome;reuse audio and separate recognition from ASR time-budget limits. Evidence:work/v2010-matched-audio/decision.json.

This can change decision a distinct ASR-swap pilot: inspect official Qwen3-ASR-1.7B Vietnamese evidence,exact parameter/licence/release eligibility and compatible inference path. This is not closed ASR3 continuation or contextual biasing;no weights or GPU before useful paired evidence.

DECIDED v20.10: close the ASR1.7B lookup immediately on retained eligibility evidence6,060,520,576>6B;no repeated parameter audit,download or GPU. Evidence:work/v2010-asr17-direction/decision.json.

This can change decision which subsystem receives the next pilot after I22/S3: prepare one reusable152-ID matched gold diagnostic that binds exact audio model/controller,keeps labels and final states local,and reuses completed audio. No launch before complete source results;report acoustic-plus-budget gap,not a pure ASR causal effect.

DECIDED v20.10: S3 full epoch measured H15052.758730/A15229.170322,0errors,4timeouts each;earlyCONTINUE but G1/publicFAIL. Only6320s remain under8h,below the measured full-epoch cost;no unchanged second epoch. Preserve all receipts and active I23/I24/I25. Evidence:outputs/handoff/v20/s3-epoch01-verdict/report.json.

This can change decision whether the stated50–60H150 public fallback applies to measured I22: check unchanged S2 disaster criteria before spending GPU. Preserve registered I22_FAIL,I18 STOP,G3 ineligibility and original60G1 gate;never rewrite the measured verdict.

DECIDED v20.5/v20.6: apply the user-stated50..60H150 public fallback to I22 through a separate authorization,without rewriting I22_FAIL,I18 STOP or G3 ineligibility. S2 uses frozen160public inputs against a035,not A152. Prepare two317shards<=4h each;require unchanged S2/634validation before user handoff. Evidence:work/v2010-i22-fallback/decision.json.

| I22 public fallback | User-stated50..60H150 fallback;measure unseen-app transfer | Same160S2 margins+6empty/+4timeouts/+2schema/0errors;634exact;promotion unchanged | 4per317shard | p0/p1 COLLECTED ERROR beforemodel:missing pinnedASR2;0predictions/0.091806389h total;diagnose staging before retry;I22_FAIL/I18STOP/G3ineligible |

| I22 paired gold | Exact152gold/audio gap chooses next subsystem | >=10points motivates eligibleASRpilot;otherwise agentfitting;no quality promotion | 1.75 | LAUNCHED acc11;1.75h;private/group/access verified;exactcheckpoint/controller |

DECIDED v20.10: runtime and sealed preparationPASS;launch the two fixed public shards and matched gold on separately idle accounts after fresh live inventory/quota/input/claim checks. S2 control16empty/12timeouts/5observed-schema maxima;0errors. Source receipts stay immutable;no BEST or G3 change. Evidence:work/v2010-i22-fallback/runtime-readiness.json.

DECIDED v20.10: close I23 under the unchanged loss guard and fixed pilot;retain the full snapshot despite its failed guard. I24/I25 continue. Private I22 public/gold source access repaired without any prior push. Evidence:outputs/handoff/v20/i23-seg01-verdict/report.json.

DECIDED v20.10: repair public-input mount handling after actual Kaggle archive expansion,without a GPU push. Preserve v1 and exact317inputs;bind expanded manifest plus every file hash,retain ordinary archive support,then version the runtime metadata. No inference/model/quality change. Evidence:outputs/kaggle/v20-i22-public-p0/launch/input-files.private.json.

DECIDED v20.10: expanded public mount repair passes1821tests/44skips,Ruff and1179/1486exact file pins;inference/source/input unchanged. Preserve existing datasetv1,version runtime only,then first acc15p0/acc16p1 pushes after live private/access/quota/claim checks. Evidence:work/v2010-public-mount/runtime-readiness.json.

This can change decision which eligible ASR candidate to test if the running matched gold/audio diagnostic shows>=10points: inspect primary Fun-ASR multilingual evidence,licence/release/size and Vietnamese coverage. No repeated prior ASR screens,model download or GPU before a concrete distinct candidate and paired evidence.

This can change decision I22 public recovery: compare ASR2 staging with the measured I22 artifact hashes;both shards failed before model load. Preserve failed attempts,source/model/controller/public inputs and S2/promotion rules;no blind retry.

## v21 active decisions
| Job | Decision | Evidence |
|---|---|---|
| I22 paired gold | DONE gold53.122389/audio35.753968;G17.368421;P3 two accounts | i22-paired-gold-01-verdict/report.json |
| I24 | CLOSED H20=42.5/2timeouts;no rescue | outputs/kaggle/v20-i24-seg01/collected/collection.json |
| I25 | CLOSED H20=35.0/3timeouts;no rescue | outputs/kaggle/v20-i25-seg01/collected/collection.json |

| v21-i22-a050-a152-01 | COMPLETE A15228.143275/6timeouts/0errors;NO PUBLIC below34.4;0.832226GPUh | outputs/handoff/v20/v21-i22-a050-a152-01-verdict/report.json |
| v21-i22-a070-a152-01 | COMPLETE A15234.251775/5timeouts/0errors;NO PUBLIC below34.4;0.888869GPUh | outputs/handoff/v20/v21-i22-a070-a152-01-verdict/report.json |
| v21-i15-a070-a152-01 | COMPLETE A15231.100146/8timeouts/0errors;NO PUBLIC below34.4;0.876260GPUh | outputs/handoff/v20/v21-i15-a070-a152-01-verdict/report.json |
| v21-i22-public-p0-r02 | COLLECTED COMPLETE;1.539374GPUh;634complete/S2FAIL24empty>16limit;NO PUBLIC | outputs/kaggle/v21-i22-public-p0-r02/collected/collection.json |
| v21-i22-public-p1-r02 | COLLECTED COMPLETE;1.385702GPUh;634complete/S2FAIL24empty>16limit;NO PUBLIC | outputs/kaggle/v21-i22-public-p1-r02/collected/collection.json |
| v21-c1-seg01-r02 | ERROR after240sources;checkpoint retained;H20 process reap diagnosis;0.569046GPUh | outputs/kaggle/v21-c1-seg01-r02/collected/collection.json |
| v21-c2-seg01-r02 | COMPLETE240;H20=60.666667/1timeout/0errors;CONTINUE;1.101025GPUh | outputs/handoff/v20/v21-c2-seg01-r02-verdict/report.json |
| v21-c3-seg01-r02 | COMPLETE240sources;H20=42.833333/1timeout/0errors;CONTINUE;0.663755GPUh | outputs/handoff/v20/v21-c3-seg01-r02-verdict/report.json |
| v21-R1-data | DONE2282rows;1141clean/1141noisy;2numeric-loss exclusions;402dev ancestors excluded | outputs/handoff/v20/v21-noisy-pairs-01/report.json |

| v21-r1-seg01 | COMPLETE 208 sources;H20 63.166667/2 timeouts/0 errors;CONTINUE;1.061260 GPUh | outputs/handoff/v20/v21-r1-seg01-verdict/report.json |

| v21-entity-repair | CLOSED offline0/286 calls change;below5call A152 trigger | work/v21/entity-scan.json |
| v21-c3-seg02 | COMPLETE 480 sources;H20 37.500000/0 timeouts/0 errors;CONTINUE;0.606628 GPUh | outputs/handoff/v20/v21-c3-seg02-verdict/report.json |
| v21-c1-probe-recovery-01 | ERROR invalid ERROR-parent mount;0.006298GPUh;0new probe outputs;stream same checkpoint for diagnosed retry | outputs/kaggle/v21-c1-probe-recovery-01/collected/collection.json |
| v21-c1-probe-recovery-02 | ERROR bootstrap rejected inference-only training_seconds0;0new probe samples;0.005201GPUh;third attempt needs tested exception | outputs/kaggle/v21-c1-probe-recovery-02/collected/collection.json |
| v21-c2-seg02 | ERROR HF XetHTTP500 before training;0new sources;0.142167GPUh;retry requires bounded wrapper handling and charged setup | outputs/kaggle/v21-c2-seg02/collected/collection.json |
| v21-solution2-cuda20-01 | ERROR missing staged public worker before inference;0samples;0.008327GPUh;diagnosed dependency fix for retry02 | outputs/kaggle/v21-solution2-cuda20-01/collected/collection.json |
| v21-c1-probe-recovery-03 | ERROR local-only scorer imported by runtime;0new probes;0.063921GPUh;3recoveries exhausted;checkpoint preserved | outputs/kaggle/v21-c1-probe-recovery-03/collected/collection.json |
| v21-c2-seg02-r02 | TRAINING RETAINED 480sources;probe recovered once by v21-c2-probe-recovery-01;CONTINUE | outputs/handoff/v20/v21-c2-seg02-r02-verdict/report.json |
| v21-r1-seg02 | TRAINING RETAINED 448sources;probe recovered once by v21-r1-probe-recovery-01;CONTINUE | outputs/handoff/v20/v21-r1-seg02-verdict/report.json |
| v21-c3-seg03 | TRAINING RETAINED 720sources;probe recovered once by v21-c3-probe-recovery-01;CONTINUE | outputs/handoff/v20/v21-c3-seg03-verdict/report.json |
| v21-r1-selected-a152-01 | COMPLETE A15238.001775/4timeouts/0errors;PUBLIC eligible,S2pending;0.773251GPUh | outputs/handoff/v20/v21-r1-selected-a152-01-verdict/report.json |
| v21-c2-selected-a152-01 | COMPLETE A15236.999269/6timeouts/0errors;PUBLIC eligible,S2pending;0.802105GPUh | outputs/handoff/v20/v21-c2-selected-a152-01-verdict/report.json |
| v21-g3-lite-data | READY conditional6941 rows/5396 G2+1545gold;all cached bytes;public gate13Nov;no launch | outputs/handoff/v20/v21-g3-lite-data-01/manifest.json |
| v21-solution2-cuda20-02 | COMPLETE20/20 exact prediction match;1timeout/0errors;0.162545GPUh;runtime qualified,not shipping BEST | outputs/handoff/v20/v21-solution2-cuda20-02-verdict/report.json |
| v21-r1-selected-a070-a152-01 | COMPLETE A15234.519632/5timeouts/0errors;PUBLIC eligible,S2pending;0.843869GPUh | outputs/handoff/v20/v21-r1-selected-a070-a152-01-verdict/report.json |
| v21-c2-selected-a070-a152-01 | COMPLETE A15234.495614/6timeouts/0errors;PUBLIC eligible,S2pending;0.803230GPUh | outputs/handoff/v20/v21-c2-selected-a070-a152-01-verdict/report.json |
| v21-c3-selected-a152-01 | COMPLETE A15222.171053/5timeouts/0errors;NO PUBLIC below34.4;0.787073GPUh | outputs/handoff/v20/v21-c3-selected-a152-01-verdict/report.json |
| v21-c3-selected-a070-a152-01 | COMPLETE A15230.285088/7timeouts/0errors;NO PUBLIC below34.4;0.874289GPUh | outputs/handoff/v20/v21-c3-selected-a070-a152-01-verdict/report.json |
| v21-r1-public-p0-01 | COLLECTED COMPLETE317;1.539960GPUh;full634 S2FAIL schema6>5;no handoff | outputs/kaggle/v21-r1-public-p0-01/collected/collection.json |
| v21-r1-public-p1-01 | COLLECTED COMPLETE317;1.386719GPUh;full634 S2FAIL schema6>5;no handoff | outputs/kaggle/v21-r1-public-p1-01/collected/collection.json |
| v21-c2-public-p0-01 | COLLECTED 317;1.507808 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-public-01/validation.json |
| v21-c2-public-p1-01 | COLLECTED 317;1.248609 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-public-01/validation.json |
| v21-c3-probe-recovery-01 | COMPLETE 720sources;H20=42.500000/0timeouts/0errors;CONTINUE;0.186771GPUh | outputs/handoff/v20/v21-c3-seg03-verdict/report.json |
| v21-r1-probe-recovery-01 | COMPLETE 448sources;H20=55.666667/0timeouts/0errors;CONTINUE;0.291838GPUh | outputs/handoff/v20/v21-r1-seg02-verdict/report.json |
| v21-r1-a070-public-p0-01 | COLLECTED 317;1.786444 GPUh;full634 S2 PASS;public ready | outputs/submissions/v21-r1-a070-public-01/validation.json |
| v21-r1-a070-public-p1-01 | COLLECTED 317;1.316258 GPUh;full634 S2 PASS;public ready | outputs/submissions/v21-r1-a070-public-01/validation.json |
| v21-c2-a070-public-p0-01 | COLLECTED 317;2.003697 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-a070-public-01/validation.json |
| v21-c2-a070-public-p1-01 | COLLECTED 317;1.372176 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-a070-public-01/validation.json |
| v21-c3-seg04 | COMPLETE 960 sources;H20 42.500000/0 timeouts/0 errors;CONTINUE;0.828530 GPUh | outputs/handoff/v20/v21-c3-seg04-verdict/report.json |
| v21-c2-probe-recovery-01 | COMPLETE 480sources;H20=60.666667/0timeouts/0errors;CONTINUE;0.167347GPUh | outputs/handoff/v20/v21-c2-seg02-r02-verdict/report.json |
| v21-r1-seg03 | COMPLETE 688 sources;H20 56.666667/2 timeouts/0 errors;CONTINUE;1.248826 GPUh | outputs/handoff/v20/v21-r1-seg03-verdict/report.json |
| v21-c3-seg05 | COMPLETE 1200 sources;H20 44.500000/1 timeouts/0 errors;CONTINUE;0.647380 GPUh | outputs/handoff/v20/v21-c3-seg05-verdict/report.json |
| v21-c2-seg03 | COMPLETE 720 sources;H20 69.666667/0 timeouts/0 errors;CONTINUE;1.081769 GPUh | outputs/handoff/v20/v21-c2-seg03-verdict/report.json |
| v21-c2-c480-a152-01 | COMPLETE A15240.288743/5timeouts/0errors;PUBLIC eligible,S2pending;0.786481GPUh | outputs/handoff/v20/v21-c2-c480-a152-01-verdict/report.json |
| v21-c2-c480-a070-a152-01 | COMPLETE A15238.783939/5timeouts/0errors;PUBLIC eligible,S2pending;0.786851GPUh | outputs/handoff/v20/v21-c2-c480-a070-a152-01-verdict/report.json |
| v21-c3-seg06 | COMPLETE 1440 sources;H20 44.500000/2 timeouts/0 errors;CONTINUE;0.749387 GPUh | outputs/handoff/v20/v21-c3-seg06-verdict/report.json |
| v21-c3-c1200-a152-01 | COMPLETE A15228.750000/3timeouts/0errors;NO PUBLIC below34.4;0.757837GPUh | outputs/handoff/v20/v21-c3-c1200-a152-01-verdict/report.json |
| v21-c3-c1200-a070-a152-01 | COMPLETE A15231.961390/9timeouts/0errors;NO PUBLIC below34.4;0.851521GPUh | outputs/handoff/v20/v21-c3-c1200-a070-a152-01-verdict/report.json |
| v21-r1-seg04 | COMPLETE 728 sources;H20 59.166667/0 timeouts/0 errors;CONTINUE;0.442247 GPUh | outputs/handoff/v20/v21-r1-seg04-verdict/report.json |
| v21-c2-c480-public-p0-01 | COLLECTED 317;1.435369 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-c480-public-01/validation.json |
| v21-c2-c480-public-p1-01 | COLLECTED 317;1.317195 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-c480-public-01/validation.json |
| v21-c2-c480-a070-public-p0-01 | COLLECTED 317;1.746694 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-c480-a070-public-01/validation.json |
| v21-c2-c480-a070-public-p1-01 | COLLECTED 317;1.347325 GPUh;full634 S2 FAIL;no handoff | outputs/submissions/v21-c2-c480-a070-public-01/validation.json |
| v21-c2-seg04 | COMPLETE 960 sources;H20 74.666667/0 timeouts/0 errors;CONTINUE;1.047943 GPUh | outputs/handoff/v20/v21-c2-seg04-verdict/report.json |
| v21-c2-c720-a152-01 | COMPLETE A15240.186404/10timeouts/0errors;PUBLIC eligible,S2pending;0.892798GPUh | outputs/handoff/v20/v21-c2-c720-a152-01-verdict/report.json |
| v21-c2-c720-a070-a152-01 | COMPLETE A15240.095029/6timeouts/0errors;PUBLIC eligible,S2pending;0.788254GPUh | outputs/handoff/v20/v21-c2-c720-a070-a152-01-verdict/report.json |
| v21-c3-seg07 | COMPLETE 1680 sources;H20 49.500000/0 timeouts/0 errors;CONTINUE;0.692620 GPUh | outputs/handoff/v20/v21-c3-seg07-verdict/report.json |
| v21-a035-best-cuda20-01 | COMPLETE20;18exact/2hardtimeouts/0errors;official formatPASS;0.248879GPUh;both differences are executed-call prefixes missing final call at30s;heavy Docker deferred peruser | outputs/handoff/v20/v21-a035-best-cuda20-01-verdict/report.json |
| v21-c3-seg08 | COMPLETE 1920 sources;H20 42.500000/2 timeouts/0 errors;CONTINUE;0.723191 GPUh | outputs/handoff/v20/v21-c3-seg08-verdict/report.json |
| v21-c3-c1680-a152-01 | COMPLETE A15229.561404/4timeouts/0errors;NO PUBLIC below34.4;0.748713GPUh | outputs/handoff/v20/v21-c3-c1680-a152-01-verdict/report.json |
| v21-c3-c1680-a070-a152-01 | COMPLETE A15231.290205/6timeouts/0errors;NO PUBLIC below34.4;0.832594GPUh | outputs/handoff/v20/v21-c3-c1680-a070-a152-01-verdict/report.json |
| v21-c2-c720-public-p0-01 | LAUNCHED 21:32;acc15;cap4.0h;exact checkpoint/source preserved | outputs/kaggle/v21-c2-c720-public-p0-01/launch/privacy.json |
| v21-c2-c720-public-p1-01 | LAUNCHED 21:35;acc17;cap4.0h;exact checkpoint/source preserved | outputs/kaggle/v21-c2-c720-public-p1-01/launch/privacy.json |
| v21-c2-c720-a070-public-p0-01 | LAUNCHED 21:39;acc16;cap4.0h;exact checkpoint/source preserved | outputs/kaggle/v21-c2-c720-a070-public-p0-01/launch/privacy.json |
| v21-c2-c720-a070-public-p1-01 | LAUNCHED 22:17;acc11;cap4.0h;exact checkpoint/source preserved | outputs/kaggle/v21-c2-c720-a070-public-p1-01/launch/privacy.json |
| v21-r1-a070-public-01 | PUBLIC33.38 confirmed;A15234.519632;gain+0.73;section4 family confirmation pending;BEST unchanged | outputs/submissions/v21-r1-a070-public-01/public-score.json |
| v21-c2-seg05 | COMPLETE 1178 sources;H20 74.666667/0 timeouts/0 errors;CONTINUE;0.992726 GPUh | outputs/handoff/v20/v21-c2-seg05-verdict/report.json |
| v21-c2-c960-a152-01 | COMPLETE A15244.992690/5timeouts/0errors;PUBLIC eligible,S2pending;0.744558GPUh | outputs/handoff/v20/v21-c2-c960-a152-01-verdict/report.json |
| v21-c2-c960-a070-a152-01 | LAUNCHED 22:41;acc12;cap1.5h;exact checkpoint/source preserved | outputs/kaggle/v21-c2-c960-a070-a152-01/launch/privacy.json |
| v21-c3-seg09 | LAUNCHED 22:04;acc10;cap0.8580555555555556h;exact checkpoint/source preserved | outputs/kaggle/v21-c3-seg09/launch/privacy.json |
| v21-c2-c960-public-p0-01 | LAUNCHED 22:41;acc14;cap4.0h;exact checkpoint/source preserved | outputs/kaggle/v21-c2-c960-public-p0-01/launch/privacy.json |
| v21-c2-c960-public-p1-01 | PREREGISTERED first public measurement of C2cursor960alpha1;A15244.992690/0errors;highest audio priority;acc17;cap4h;frozen S2 required | outputs/handoff/v20/v21-c2-c960-a152-01-verdict/report.json |
| v21-c2-c1178-a152-01 | PREPARED first A152 of completed C2 best1178sources;H20=74.666667/0timeouts;acc9;cap1.5h;second-best960 already measured | kaggle/jobs/v21-c2-c1178-a152-01/cpu-preflight.json |
| v21-c2-c1178-a070-a152-01 | PREPARED first A152 of completed C2 best1178sources;H20=74.666667/0timeouts;acc12;cap1.5h;second-best960 already measured | kaggle/jobs/v21-c2-c1178-a070-a152-01/cpu-preflight.json |
