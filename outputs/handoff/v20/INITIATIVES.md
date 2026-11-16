# V20.6 initiatives — 11 November 2026

Ranked by speculative ceiling; no estimate is a measured gain. CPU eligibility screens never authorize long training. Every quality pilot retains clean held-outs and actual-call accounting.

## I01 — Current-turn objective, full history as context
Idea: retain every history token as input but supervise only assistant turns after the last user query; train all current calls and terminal output.
Evidence: A03 current exact46.0815% versus all-span38.1238%;182/501 targets are historical; `render_trajectory` deliberately supervises historical assistant responses; r1-apigen-mt-v3 supports response-focused splits, not this exact ablation.
Ceiling: +10–20 points is a bold hypothesis from reducing irrelevant imitation; possible downside is lost dialogue competence and unchanged prefill cost.
Cheapest test: CPU100-source loss-composition and prefix-parity experiment; retain all sources/context and measure removed historical token share before a matched-wall B-base pilot.
Pass rule: CPU history is >=20% of supervised tokens with every current target and causal prefix byte-identical; quality pilot needs current exact and train rollout both >=B03+10 points, H50 no worse by>2, no new execution errors. CPU alone is not a quality pass.
GPU-h: CPU0; conditional paired-recipe pilot<=1.35h, independent initiative budget, no B03 rerun; USER PRE-APPROVED v20.6.

## I02 — Tool-specialist small base before more generic-base fitting
Idea: test an eligible pre-trained Hammer-family tool specialist with native parsing before investing in another generic-base training recipe.
Evidence: r1-hammer-v1 Table2 reports76.05 BFCL overall for4B and function masking transfer; our A03 fit46.08 current exact is weak. Benchmark scores are not Vietnamese state-match scores; base licence, release, architecture and actual parameters remain to verify.
Ceiling: +5–15 points is speculative; weaker Vietnamese or unfamiliar tool format can erase the advantage.
Cheapest test: primary model-card/config/template eligibility screen, then one H50 gold pilot on the fixed clean panel if an eligible model has a compatible non-thinking output contract.
Pass rule: permissive documented licence/release, LLM<5B and combined<6B, lossless native call parsing; quality H50>=B03+5 points with zero execution errors under the same30s watchdog. No long training or BEST promotion from the screen.
GPU-h: CPU metadata0; conditional H50 pilot<=1h; USER PRE-APPROVED v20.6.

## I03 — Lossless JSON compaction of native templates
Idea: remove optional JSON separator whitespace in tool schemas and tool-call arguments while preserving native markers, all schema strings and causal supervision.
Evidence: native templates call `tojson` for each tool; G1 B is9.93M tokens and A two epochs project21.28–25.37h. Whitespace savings may be too small to matter and are not assumed to improve quality.
Ceiling: direct gain unknown, likely0–3; possible indirect benefit only if extra fitting fits the existing wall budget.
Cheapest test: CPU100-source tokenizer comparison with JSON roundtrip, target-action equivalence and no truncation; do not rebuild G1 or alter running jobs.
Pass rule: >=10% total token reduction with identical tool schemas and parsed assistant actions, every current target retained; otherwise close with0GPU. A pass only permits a short training-quality pilot.
GPU-h: CPU0; conditional quality pilot<=1.35h with rollout noninferiority and measured speedup (revised before first launch to match B03 wall exposure; BOARD evidence); USER PRE-APPROVED v20.6.

## I04 — Two-replica fitting with complete coverage
Idea: replace sequential two-device layer placement with one full FP16 base plus rank64 LoRA per T4, synchronizing gradients for a global batch of two; keep all original sources and assistant targets.
Evidence: B03 reaches72.0559% exact after211updates/2.16epochs, not convergence; measured396.78tokens/s projects G1 two epochs13.91h. Sequential placement leaves one device idle during each layer; r21-ddp-transformers/r21-ddp-pytorch215 and r21-ddp-peft-fsdp document the mechanism and limitations.
Ceiling: +10–25 points is speculative from enabling actual fitting; memory, communication and changed batch size can erase the benefit.
Cheapest test: CPU mathematical parity for averaged two-row gradients and coverage, then an integrated bounded fit pilot whose first longest-row step aborts safely if memory fails; no standalone speed-only run.
Pass rule: unchanged G0 all501-target exact>=95% and train100 rollout>=85 with complete panels; full H50 descriptive, measured full-coverage G1 projection<=11h; no long training from CPU checks alone.
GPU-h: CPU0; conditional pilot<=2.5h total including setup/evaluation, maximum3 diagnosed attempts within that same cap; USER PRE-APPROVED v20.6.

## I05 — Transfer an already-trained multi-turn tool specialist
Idea: measure FunReason-MT with our existing native controller and bounded generation before attempting further generic-base fitting; reuse the pinned eligibility evidence rather than repeat the earlier literature screen.
Evidence: r29-funreason-mt-v2 Table2 reports4B multi-turn15.75 base/46.90 SFT/57.75 RL; r29-funreason-card is Apache2 and released October2025; cached tensor inventory4,411,424,256. New local evidence:A/B/I01/I03 all fail G0;I04 remains running. Paper/card numbers differ and do not predict LifeMate quality.
Ceiling: +5–20 points is speculative; English training, long reasoning and weak OOD transfer may yield no gain under our30s budget.
Cheapest test: CPU native-template/parser compatibility using missing tokenizer/config files only, then H50 gold with existing30s watchdog,16384context,256output tokens and no extra thinking prefix; no test/public inputs or model weights on the Mac.
Pass rule: complete H50>=60 and zero execution errors within existing runtime limits; this only selects a candidate for bounded G0 fitting. G1 still requires the unchanged95%/85 G0 pass and measured<=11h projection; no promotion from H50.
GPU-h: CPU0; conditional native H50 pilot<=0.75h including setup,maximum3 diagnosed attempts within that same cap; USER PRE-APPROVED v20.6.

## I06 — Same request, different observed facts
Idea: paired invented worlds with identical requests require different next calls or no write after a tool returns.
Evidence: dependency50 passes50/50 but requests differ; v206-i06-disentqa Table4 and v206-i06-trajectory2task Table3 support grounded supervision, not this paired effect.
Ceiling: +5–10 points is speculative; narrow templates may not generalize. Ranked below I04/I05 by current expected value.
Cheapest test: CPU25pairs/50tasks across five train-app families; identical pre-read visible input, one changed fixture fact, actual execution/replay and swapped-followup negative control.
Pass rule: all25 pairs change observation and required follow-up, swapped follow-up changes full reference state, with canonical-hash collisions reported separately (BOARD diagnosis); existing clean execution/replay/family exclusion and manual>=18/20. Data eligibility only; G1/G3 establish quality.
GPU-h:0; CPU<=45minutes; no expansion/training before accepted data; USER PRE-APPROVED v20.6.

## I07 — Ask after an ambiguous read instead of guessing an entity
Idea: identical requests in paired invented worlds require a write for one unique match and clarification for zero or two matches.
Evidence: kit contacts.search/list methods return matching entities;sys.ask_missing_info records a call without state mutation. I06 only tests resolved-copy/threshold branches;r28-toolacemt-v1 and r28-magnet-v1 motivate dependency coverage,not an ambiguity-specific gain.
Ceiling: +5–10 points is speculative from avoiding wrong-entity writes on private tasks;rank below fitting and specialist transfer.
Cheapest test: CPU25pairs/50tasks in five train-app families,reference execution/replay,frozen-family exclusion,and swapped-followup controls;no existing tasks regenerated.
Pass rule: existing G2 execution/replay/no-family-collision and hash-selected manual>=18/20;every pair has identical pre-read input and different observations/next actions. Data eligibility does not establish model gain.
GPU-h:0;only accepted rows may enter the candidate mix;G0/G1/G3 unchanged;USER PRE-APPROVED v20.6.

## I08 — Merge LoRA while preserving the input embedding function
Idea: detach tied output-head storage before merging the trained head delta; remove per-layer adapter overhead without changing the learned input embeddings.
Evidence: B config ties151936x2560 embedding/head;v20_g0_cuda.module_names includes lm_head;B03 has19/100rollout timeouts;LoRA §3 and PEFT merge code support algebraic merging,not finite-precision or runtime equivalence.
Ceiling: +5–15 points is speculative from recovering timeout losses;no new behavioral learning is assumed;rank below full-fit F1/G1.
Cheapest test: tiny CPU tied-head fixture checks unchanged embeddings and logits before/after safe untie+merge,with naive tied merge as a negative control;then20fixed train-only B03 prompts on unmerged/merged stacks.
Pass rule: CPU fp32 max logit difference<=1e-5,identical greedy outputs,unchanged input embeddings;GPU20-prompt actions identical and median runtime lower,zero new errors. If output differs,do not switch the running gate stack;full held-out/public gates remain.
GPU-h: CPU0;conditional inference-only pilot<=0.75h;no intermediate weights on Mac,no train/public/test data reuse beyond the original clean train panel;USER PRE-APPROVED v20.6.

## I09 — Reuse the verified prompt prefix within each sample
Idea: restore sample-local CUDA prefix caching in the B fitted-inference path; retain native JSON, every observation, actual calls and the30s watchdog.
Evidence: existing F2 train100 traces show0/247 generations reuse cache,84multi-turn samples,12timeouts;652.74s of repeated prefill is32.35% of total elapsed. FittedGoldSample leaves prefix_cache=None while BEST wiseft_audio enables CudaPrefixCache.
Ceiling: +5–12 points is speculative from recovered multi-call completions;rank after fitting and alongside I08;new suffix prefill and numerical/memory costs can erase savings.
Cheapest test: tiny random CPU Qwen3+LoRA cache versus uncached logits/generation,reset and mismatched-prefix checks;then one cached arm on the original20 I08 train sources using the same B03 adapter and retained uncached evidence.
Pass rule: CPU fp32 max logit error<=1e-5 and identical greedy tokens;full train20,zero execution errors,score no lower than uncached,median latency at least10% lower,no extra timeouts. No held-out/public changes before this pilot passes.
GPU-h: CPU0;single cached arm<=0.5h including setup;one GPU/process,no intermediate weights on Mac;USER PRE-APPROVED v20.6.

## I10 — Combine measured merge and sample-local cache
Idea: combine I08 untied LoRA merge with I09 sample-local prefix reuse to recover multi-call completions before full held-out evaluation.
Evidence: I08 removes2/20timeouts and cuts median21.05%;I09 independently removes the same2timeouts and cuts13.29%,both preserve or improve train20 score. Different overhead mechanisms may compose;overlapping recoveries may yield no additional gain.
Ceiling: +5–15 points versus unmerged inference is speculative;increment over I08 is unknown and may be zero. Rank after full-fit F1/G1,alongside I08/I09.
Cheapest test: CPU merged+cache logit/greedy/embedding parity,then only the combined arm on identical20B03train inputs against retained I08 merged evidence.
Pass rule: complete20,score>=merged66.785714,zero execution errors,no additional timeouts,median>=10%faster than merged9.815577s. Full G1/public thresholds unchanged;no control rerun.
GPU-h: CPU0;single combined arm<=0.5h,one GPU/process;no model weights on Mac;USER PRE-APPROVED v20.6.

## I11 — Fused normalization and MLP training kernels
Idea: reduce forward/backward overhead while retaining all assistant targets, native JSON, FP32 LoRA parameters and the learned head.
Evidence: v208-i11-liger-paper Figure5 shows Qwen2 throughput+25.5% on4A100 BF16;v208-i11-liger-code supports separate norm/MLP kernels;F2 reaches only4epochs and89.82%TF inside3.14h. No T4 gain established.
Ceiling: indirect+5–15points is uncertain from additional fitting inside existing budgets;rank below F1/G1;SwiGLU alone may yield no speed gain.
Cheapest test: CPU contract/rollback checks,then six paired forward/backward measurements on length-stratified clean G0 rows using B03;one GPU,no optimizer update,no new checkpoint.
Pass rule: complete all6pairs,finite loss/gradients,absolute loss difference<=0.001,aggregate gradient relativeL2<=0.01,and median forward/backward time>=10%lower with peak allocated memory no higher. Pass permits a short fit-quality pilot only;G1/G3/public gates remain.
GPU-h: CPU0;paired CUDA diagnostic<=0.75h including setup;USER PRE-APPROVED v20.6.


## I12 — Verified sampled trajectories on clean, unseen-to-F1 training sources
Idea: use the now-fitted F1 B model with I10 to sample K=4 independent train-only rollouts, keeping only exact state/call-correct trajectories for G2-d.
Evidence: F1-I10 passed TF95.00998/train88.66667 at0.706396h for501TF+150rollouts;r23-toolrl-v1/r23-tooln1-v1 research supports verifiable selection but gives no cheap T4 online-RL guarantee. Full1243x4 needs<=2.172s/rollout and remains infeasible without batching.
Ceiling: +5–10points is speculative from training on successful model-induced histories;rank below G1 and its actual epoch-one evaluation. Repeating gold paths or selection bias may yield no gain.
Cheapest test: CPU prepare100 hash-selected clean gold sources outside F1/A152/H150/T100 ancestry,visible inputs only,then400 sampled rollouts on the retained F1 checkpoint with I10;no public/private test inputs.
Pass rule: keep only locally verified full state/call score1 with zero execution errors and no unrequested writes;require>=30 distinct accepted sources and the existing hash-selected manual audit>=18/20 before data inclusion. This is data eligibility,not a G1/G3/public pass.
GPU-h: CPU0;conditional inference-only pilot<=3h,one GPU/process,K=4 with independent environments per training rollout,30s each;no checkpoint download to Mac;USER PRE-APPROVED v20.6.

## I13 — Stabilize the full-data fit before training longer
Idea: test LR5e-5 on exactly the first1600 sources of G1-B02,holding native JSON,all-turn supervision,rank64,masking,initialization,order and the9801-update schedule fixed.
Evidence: G1 source1401–1500/1501–1600 mean losses5.1801/4.0981 after earlier100-row means0.18–0.54;gold and U2 degrade together. FP32 adapters/AdamW,unscale-before-clip and finite-scale skips are recorded correctly;LR is a hypothesis,not an established cause.
Ceiling: +10–25points is speculative from recovering learned behavior before the full G1 gate;rank above new data generation because I12 yielded0novel trajectories.
Cheapest test: CPU exact-prefix/hash/held-out exclusion contract,then one single-T4 matched-prefix fit plus retained fixed H50 evaluation using I10;compare with saved baseline logs without rerunning the control.
Pass rule: complete all1600sources;last200 mean loss<=50% of paired baseline4.6391;full H50>=50 with zero execution errors under30s. Pass only authorizes the normal bounded full-fit attempt;G1>=60/A152>=34.393463 and promotion unchanged.
GPU-h: CPU0;conditional pilot<=4h including setup/training/H50;no intermediate weights on Mac;USER PRE-APPROVED v20.6.

## I14 — Recover preference signal from I12 policy samples
Idea: reuse the already-collected success/failure trajectories as on-policy preference or group-relative supervision instead of duplicating accepted gold paths.
Evidence: I12 has400rollouts/127accepted/36successful parents but0novel accepted paths;v208-i14-simpo-v2 and v208-i14-envtuning-v2 support preference/progress learning,not a LifeMate gain.
Ceiling: +10points speculative through learning failure distinctions;rank below the running G1/I13 quality decisions because sample diversity may be inadequate.
Cheapest test: CPU inspect immutable I12 acceptance receipts and traces;count clean parents with both full-correct and complete incorrect outcomes,excluding timeout/execution/incomplete/replay failures;no new rollout.
Pass rule: >=30distinct eligible paired parents under the existing I12 clean-source boundary before implementing a GPU preference pilot;otherwise close reuse-only scaling. A later pilot must still pass H50>=50,zero errors and unchanged G1/public gates.
GPU-h:0for feasibility;no new GPU budget until diversity and runtime are demonstrated;USER PRE-APPROVED v20.6.

## I15 — Evaluate the retained lower-rate checkpoint without retraining
Idea: keep I13's unfinished training verdict, but test its already-saved checkpoint as an inference-only fallback while S1–S4 run.
Evidence: I13 trained1546/1600sources and scored61.866667 on the exact same clean H50 where F1 scores45.56;complete adapter hashes and source receipts are retained. Completed checkpoint evaluation is required by section2.5;this is not evidence that I13 passed its training pilot.
Ceiling: +5–15public points is speculative from the stronger clean text score;audio and unseen schemas may erase it. Rank below current S arms and F1 audio.
Cheapest test: CPU verify identical H50 visible inputs/checkpoint/controller/I10 and clean ancestry,then reuse all50saved predictions and evaluate only the remaining100H150 gold inputs plus152A152 audio.
Pass rule: full combined H150>=60,A152>=34.393463,zero execution errors,exact provenance and no duplicate inference;public still requires unchanged promotion/replication/S2 rules. I13 stays INCOMPLETE;I15 never authorizes continuation training or G3.
GPU-h: CPU0;conditional inference-only pilot<=3h on a free account,one GPU/process;USER PRE-APPROVED v20.6.

## I16 — Gold versus verified failed whole trajectories
Idea: preference training can use gold positives paired with retained I12 failed trajectories, including the64parents with no sampled success that closed I14 excluded.
Evidence: I12 has273rejected samples and exact local replay evidence; I14 had10same-policy paired parents. v2010-i16-math-mdpo-v2 masks observations; v2010-i16-diatool-v1 warns small models can lose call accuracy; v2010-i16-toolprm-v1 warns divergent steps are not automatically incorrect.
Ceiling: speculative+10points from reducing complete-trajectory failures; rank after active S arms/I15; no measured gain and no replacement of G1 gates.
Cheapest test: CPU<=45minutes, reuse saved replay outcomes and existing gold messages; serialize complete canonical trajectories with identical prompts/tools and all assistant turns; do not infer step-level negatives, rerun rollouts or re-audit frozen gold.
Pass rule: at least30clean distinct parents with exact source/observation/terminal provenance, all sequences<=16384, and hash-selected manual>=18/20 before any GPU development. Runtime artifacts or unverifiable histories are excluded.
GPU-h:0for this feasibility step; register a separate<=2h comparison only if data and gradient/runtime prerequisites pass. No long training or G3 claim. USER PRE-APPROVED v20.6.

## I17 — Preferences with a concrete action-error witness
Idea: retain a gold/failed pair only when the retained replay has a different final state and the calls show a missing/extra write or a changed typed argument, entity ID, enum or timestamp.
Evidence: I16 manual16/20 exposed four equivalent-output negatives; I12 already pins exact replay. Existing v208-i14-simpo-v2/code supports preference optimization, but neither establishes a small-model tool-use gain.
Ceiling: speculative +10 points from learning actual omitted, invented or misparameterized writes; below active S arms and I15. No score gain is measured.
Cheapest test: CPU <=45 minutes, reuse the142 canonical I16 pairs without rerendering or new replay; compare write multisets and schema-typed arguments. Exclude all same-final-state cases and free-text-only differences before a new fixed hash audit.
Pass rule: >=30 clean distinct parents, exact inherited source/observation/tokenizer pins and manual>=18/20. Preserve I16 FAIL and its quarantined pool; no per-step negative labels or threshold changes.
GPU-h:0 for this separate data screen; a later objective/runtime/quality pilot needs its own registration. USER PRE-APPROVED v20.6.

## I17-P/S — Matched learning-from-errors pilot
Idea: add a length-normalized whole-current-trajectory preference to all-turn positive SFT; compare against identical positive-only SFT, starting from retained F1 epoch6.
Evidence: I17 data88pairs/45clean parents passes20/20;I01 cautions against removing history supervision;v208-i14-simpo-v2/code supplies the objective,while Table14 warns SFT regularization can hurt. No quality gain inferred.
Ceiling: speculative+10 from reducing witnessed write errors;lower priority than active S arms and I15.
Cheapest test: CPU exact sequential-gradient parity and assistant/observation/EOS mask checks;then two private single-GPU arms,one epoch over the same88pairs,LR2e-5,batch4,clip1,warmup5percent,cosine,identical all-turn chosen loss. Preference adds0.1*softplus(1-2*(mean_logp_chosen_current-mean_logp_rejected_current));historical tokens remain in SFT/context,never in the preference denominator.
Pass rule: both complete the exact88pair/22attempt schedule and all45train+50H50rollouts;P H50>=50 and>=S+3points,train45>=S+5points,zero execution errors and no more H50timeouts than S. No long run or G1/G3/public bypass.
GPU-h:<=2per arm,4total;setup/train/save/eval included. Same order,seed,initial adapter and positive token exposure;unequal compute reported. Proceed only after CPU/runtime feasibility;failed or incomplete arms remain evidence. USER PRE-APPROVED v20.6.

## I18 — Complete missing coverage from the retained lower-rate checkpoint
Idea: start from the already learned I13 adapter and train only the remaining clean G1 sources with a fresh optimizer, avoiding another weak from-base first guard.
Evidence: I13 retained1546sources/H50=61.866667;S1/S4 stop576sources/H20=25.25/28.333333 with36updates;F1 needed595updates. Existing v208-opt-smallbatch-v2/code and v208-opt-lora-batch-v2 caution against attributing failure to batch size alone.
Ceiling: speculative+10points from retaining learned tool behavior while completing3267-source coverage;no measured gain. Lower priority than any passing S2/S3 continuation.
Cheapest test: CPU<=45minutes, prove exact parent-prefix/remaining-source coverage and retained adapter identity using existing manifests/logs;reuse prior H50 evidence. No new renderer, replay, labels or GPU at this stage.
Conditional GPU test: only after S2/S3 first verdicts,if neither is continuation-eligible;start I13 weights with fresh FP32 AdamW/scaler,LR2.5e-5,accumulation4,clip1,warmup5percent/cosine,standard JSON/all-turn/I10/30percent masking. Train up to800previously unexposed sources and preserve the exact loss/H20 guard. Parent1546 plus remaining1721 must cover original3267 exactly once before the full G1 verdict.
Pass rule: CPU exact clean ancestry and immutable checkpoint/coverage contract;GPU existing guard score>=30/timeouts<=4/loss-rise<=25percent,complete800without runtime errors. Full development still requires fixed epoch/G1 H150/A152 thresholds;I13 INCOMPLETE is never reclassified as PASS.
GPU-h:CPU0 now;conditional pilot<=4h,all new segments and evaluation<=12h only after the pilot passes. Do not launch while S2/S3 verdicts are pending. USER PRE-APPROVED v20.6.

## I19 — Transfer the retained training demonstrations to Qwen3-2507
Idea: add the existing train-only MMR demonstrations to retained I13 inference, with no retriever redesign or new training.
Evidence: v2010-demo-api-v2 and v2010-demo-biotool-v1 give mixed evidence; current native FewShotBackend and MMRQuotaBank already exist; I13 H50=61.866667 supplies the exact no-demo control.
Ceiling: speculative +5 points from argument and history conventions; unseen-app transfer and runtime may erase it. Below S3 continuation and conditional I18.
Cheapest test: CPU<=45minutes verifies the existing bank excludes all A152/H150 ancestry, exact request/tool rendering and unchanged MMR/2048-token/16384-context limits. No new bank audit, frozen-label census or baseline inference.
Conditional GPU test: one1h inference-only run on the same50H50 inputs with the exact retained I13 adapter/I10 stack and existing MMR bank; reuse all50control predictions. Do not proceed if bank needs a selector/data rewrite.
Pass rule: complete50/50, gold H50>=64.866667 (control+3), zero execution errors, no more timeouts than the retained control; requires subsequent fixed full H150/A152 gates before public, no G3 training authorization.
GPU-h:CPU0 now;conditional pilot<=1 including load/inference/save. USER PRE-APPROVED v20.6.

## I20 — Transfer an existing native Qwen3-2507 tool adapter
Idea: evaluate broad prior tool learning without spending another training epoch,using the unchanged native controller and retained I13 H50 reference.
Evidence: v2010-external-xlam-card and v2010-apigen-dataset;March2026 MIT adapter on Qwen3-2507,rank16/alpha32,claimed3epochs on60000external API examples. CPU50/50 prompts/token IDs match the exact retained base tokenizer;no thinking scaffold. No published candidate benchmark,Vietnamese or long-history evidence.
Ceiling: speculative+10points through broad schema/argument transfer;other APIGen models' results are not this adapter's quality. Below active S3/I19.
Cheapest test: CPU licence/date/tokenizer/merge contract,then one inference-only H50 run with pinned base+66MB adapter,no demos or in-domain training;reuse retained I13 control metrics without new baseline inference.
Pass rule: complete50/50,H50>=64.866667(retained I13+3),zero execution errors,at most1timeout,within1GPUh. Subsequent full clean H150>=60/A152>=34.393463 and original public/S2 rules remain required;no G3 authority.
GPU-h:<=1 including setup/merge/evaluation. Native256output tokens,16384context,30s watchdog;projection-only safe merge preserves unadapted embeddings/head and existing prefix cache. USER PRE-APPROVED v20.6.

### I18 scheduling revision — 12 November2026
DECIDED v20.5/v20.6: after the measured S3 first guard,allow the independent I18 pilot on a separately idle account while S3 continues. This supersedes only the agent-created requirement that S3 must fail first. Existing4h pilot/12h total,800-source guard,recipe,data,full G1/public thresholds and I13 INCOMPLETE stay unchanged. No completed computation is repeated;reuse the sealed CPU plan and refresh only its launch validator. Evidence:work/v2010-i18/parallel-decision.json.

## I21 — Matched agent continuation on real ASR2 noise
Idea: teach the retained Qwen3-2507 agent to use realistic ASR2 inputs while preserving the gold actions; compare to the same extra training on clean inputs.
Evidence: v2010-asr-noise-sun2024/Table5 and v2010-asr-noise-wang2020/Tables1-2 are mixed;retainedT1 has731clips/294sources;I15 A15229.142126 is measured,but its different H150 IDs are not a paired ASR gap.
Ceiling: speculative+5audio points;no ASR model or inference change. Lower priority than S3/I18.
Cheapest test: CPU<=45minutes, reuse exact cached ASR2 and unmasked gold trajectories;exclude every A152/H150 ancestor;require>=64distinct materially noisy sources with preserved action/slot semantics,complete native all-turn serialization and hash-selected manual>=18/20. Keep all outcomes;do not relax filtering to fill the quota.
Conditional GPU: two matched arms from retainedI13,64sources/twoepochs,LR2e-5/accum4/clip1/warmup5percent/cosine,identical source order/targets;one uses noisy user/history text,the other gold. All-turn loss,standardJSON/I10;no new baseline inference.
Pass rule: complete both schedules and full A152+H50;noisy A152>=34.393463 and>=gold-control+3;H50>=59.866667 (retainedI13 minus2),zero execution errors and no extra timeouts versus control. Full cleanH150>=60 and original public/S2 rules remain before promotion;noG3 authority.
GPU-h:CPU0now;conditional<=2per arm/4total including setup/train/eval. USER PRE-APPROVED v20.6.

## I22 — Evaluate the retained I18 snapshot without continuing training
Idea: measure complete clean inference from the saved I18 snapshot while keeping its mandatory training STOP intact.
Evidence: I18 H20=70.666667 with0timeouts/0errors after240new sources,against the exact retained I13 subset63.166667/1timeout;last200loss rises31.715942percent and stops training. Earlier I15 fullH150=58.214286/A152=29.142126 remains the full control.
Ceiling: speculative+5audio points;the small gold probe does not establish an audio gain. Below active S3 completion.
Cheapest test: CPU snapshot/provenance/initial-state/renderer identity and exact20-output reuse;then one inference-only run with130new gold and152audio,unchanged ASR2/I10/nativeJSON/30seconds/16384context.
Pass rule: complete H150>=60 and A152>=34.393463 with0execution errors;public promotion/replication/S2 rules remain. No training continuation or G3 authority,even if inference passes;do not rerun the20retained predictions.
GPU-h:CPU0;conditional<=2.5 including setup/merge/inference. Preserve I18 STOP,all outputs,and actual-call accounting. USER PRE-APPROVED v20.6.

## I23 — Preserve the base vocabulary head during guarded fitting
Idea: freeze both lm_head LoRA factors from normal zero-update initialization;train the same body adapters to test a distinct stability mechanism.
Evidence: v2010-head-peft-lora;v2010-head-han2026/TableA17 and Table7;v2010-head-adaptive2026/Table1. S1 STOP at576/H20=25.25 remains;F1 PASS cautions against a universal head-failure claim.
Ceiling: speculative+10points if preservation enables a full fit;no local causal or quality evidence. Below S3/I22 completion.
Cheapest test: CPU identical initial logits/body seeds,head immutability and exact S1 source/recipe parity;then first800sources from base,LR1e-4/batch16/rank64/all-turn/nativeJSON/I10,unchanged800/200loss/H20guard.
Pass rule: complete800sources,actual guardCONTINUE,H20>=40,zero execution errors and<=4timeouts;only then bounded full-fit continuation. Fixed G1H150>=60/A152>=34.393463 and public/S2 remain.
GPU-h:<=4pilot including setup/train/save/probe;<=12total only after pilotPASS. Do not resume stopped S1/I18 or reset a learned head. USER PRE-APPROVED v20.6.

## I24 — Gold-only fitting with more optimizer updates
Idea: test a lower-rate batch1 recipe on exact S3 gold/B1/B6 inputs,starting from the pinned base with the original trainable head.
Evidence: S3 guard35.666667 at800sources/50attempts and54.0 at full1282;I13 retained H50=61.866667 with1546sources but remainsINCOMPLETE and I15fails. F1 needed595updates to fit100sources. Primary v208-opt-smallbatch-v2/v208-opt-lora-batch-v2 caution that batch/LR/data scale interact;no causal batch claim.
Ceiling: speculative+10 from more useful updates on natural gold tasks;the full clean/audio gain remains unmeasured. S3/I22/I23 continue independently.
Cheapest test: CPU exact S3 source/ancestry/order/inference parity and bounded recipe validation;then800sources atLR5e-5,batch1,clip1,warmup5percent/cosine,all-turn/nativeJSON/I10. No U2/masking or warm start;do not resume stopped arms.
Pass rule: complete800sources,unchanged loss/H20guardCONTINUE,H20>=40,zero execution errors,<=4timeouts. Only then bounded continuation;full epoch early gate and fixed G1H150>=60/A152>=34.393463/public/S2 remain.
GPU-h:<=4pilot,<=12total afterPASS;twoepochs maximum only if actual remaining budget allows. This is a new jointly changed optimization recipe,not an S3 budget extension. USER PRE-APPROVED v20.6.

## I25 — Separate adapter A/B learning rates on retained gold data
Idea: lower A rate by4x while preserving B rate,initialization and every other I24 setting;test feature learning without increasing B.
Evidence: v2010-loraplus-v2/Figures5-6 gives about1.3MMLU points on Llama7B;v2010-loraplus-code defines exact A/B rates;v2010-lora-rank-scaling/Table2 and AppendixB.2 limits rank/precision transfer.
Ceiling: speculative+3-5points,not a measured LifeMate gain;below running S3/I22/I23/I24. No larger ready direction is displaced.
Cheapest test: CPU exact optimizer coverage,rates,resume and tiny-model parity;then800sources from exact I24 corpus/order,LR_B5e-5/LR_A1.25e-5,batch1,rank64/alpha128,normal trainable head,all-turn/nativeJSON/I10.
Pass rule: all800sources complete,unchanged guardCONTINUE,H20>=40,zero execution errors,<=4timeouts. Only then bounded full-epoch continuation;early/G1/public/S2 gates unchanged. Compare retained I24 only at matched exposure;no control rerun.
GPU-h:<=4pilot including setup/train/save/probe;<=12total afterPASS. Keep fixed800/200loss/H20guard,30seconds and clean held-outs. USER PRE-APPROVED v20.6.
