# v13 decisions — append only

- 2026-11-05T23:58:06+07:00 | Phase-0 | Preserve current main200+MMR BEST (Kaggle 30.557644). Imported v12 sources; no new model run. External acc5 claim remains reserved. No evidence yet for a v13 improvement.

- 2026-11-06T00:00:58+07:00 — Phase-0 integration: ENG technical gates PASS; source f8a097d merged;907 unittest(7 skips), Ruff; BEST4/4 and package68/68 hashes intact. Evidence outputs/v13-eng/phase0-01/. No BEST change or model run.

- 2026-11-06T00:01:19+07:00 | T-001/T-002/T-003 | ARCH approved one training-fit diagnostic and two behavior-preserving CPU infrastructure tickets. D-FIT uses E5 to match the historical training condition; threshold80 is diagnostic, not proof of a bug. No SFT/full run or BEST change authorized by these tickets.

- 2026-11-06T00:02:37+07:00 | policy5b | Acknowledged user removal of run/account/retry/phase caps. T-001..003 cost numbers now estimates, disk floor60GiB. Competition30s and scientific keep criteria are unchanged. ENG reports Phase0 tests907/7skips, BEST results4/4 and package68/68 hashes, actual parameters5,321,691,648; ARCH will inspect receipts before citing as independently verified.

- 2026-11-06T00:09:04+07:00 | B1 design | Preserve both fixed heldout panels. Of1081 train-partition sources,150agent-heldout and54loss-heldout overlap34, leaving911 eligible (main803, +108). The literal all1081 reading is rejected as leakage. S28 does not support universal SFT>>ICL; S29 shows a task-specific66.18-point gain under different conditions. D-FIT remains diagnostic.

- 2026-11-06T00:16:07+07:00 | Phase1 | Four dossiers complete. Highest expected value: T-001 training-fit diagnostic (running), T-004 ID/enum admissibility audit (approved CPU, waitsT001), T-005 teacher pilot (designed, exact4bit artifact and readiness review still needed). B4 deferred for missing matched Vietnamese evidence. No recipe/fulltrain/teacher run is silently approved.

- 2026-11-06T00:18:34+07:00 T-002 measured by ENG: 55/55 prefixes,17 train sources,12/12 mutation/boundary checks;913 tests PASS(7skip), Ruff check and changed-file format PASS. Await ARCH decision. Full format check flags two pre-existing MMR files; kept unchanged to preserve source pins.

- 2026-11-06T00:23:34+07:00 | T-002 | KEEP infra |55prefixes/17sources byte+token parity;12mutation/boundary checks;913tests,7skips; Ruff PASS. No inference-quality claim.
- 2026-11-06T00:23:34+07:00 | T-004 | Correct provenance prospectively |5935pairs=2234main+3648R4+53R3. Use original-gold replay filtered to911eligible IDs; no outcome inspected. Existing mixed exposure audit remains background only.

- 2026-11-06T00:24:49+07:00 T-003 measured by ENG: archived E5/MMR27.4049707602/30.5576441103 exact; original-seed paired report exact; heldout150 control/step4 both24.6141414141,delta0,CI[0,0].918tests7skips andRuff PASS. One historical dev-A scoring look recorded,0new inference; await ARCH decision.

- 2026-11-06T00:30:09+07:00 | T-003 | KEEP infra | Archived audio152 E5=27.4049707602/MMR=30.5576441103 reproduced; heldout150=24.6141414 both arms;918tests7skips,RuffPASS.
- 2026-11-06T00:30:09+07:00 | T-005 | APPROVE teacher pilot | Pinned4bit8,307,898,514bytes; Apache2.0,29Apr2025;8official base weight blobs unchanged across provenance gap. Require local shardSHA and preregistered execution contract; no claim of reproduced conversion.

- 2026-11-06T00:31:35+07:00 T-001 measured ENG:100training sources,score50.238095,diagnostic95%CI[40.891369,59.584821],43full success,0timeouts/0errors,p95=19.304s,falseempty3. Below fixed80fit threshold; weak training rollout, not proof of causal bug. Lostpoints:wrongargument16.25,wrongtool15,extra8.1786,incomplete6.3333,falseempty3,missingread1. Mac lock released; await ARCH decision.

- 2026-11-06T00:33:11+07:00 | T-001 | FAIL diagnostic fit |50.2381/100,CI[40.8914,59.5848],43successes,0timeouts; no recipe-bug conclusion. T-006CPUexposure diagnosis next.
- 2026-11-06T00:33:11+07:00 | T-004 | REJECT finite-set policy |982/984supported gold retained across911sources;2excluded gold IDs;3aligned wrongfields remain admissible,0excluded. Candidate sets missed cross-app contact_id and generic creation item.id. No runtime mask.803tests7skips,RuffPASS.
- 2026-11-06T00:33:11+07:00 | T-006 | APPROVE CPU only | Inspect actual200/307optimizer exposure and loss artifacts before choosing B1 follow-up; no new model.

- 2026-11-06T00:37:45+07:00 | T-006 | CONFIRM partial exposure |200cursor1600/2450,751/803sources,239completegold/490partial/74nogold. D-FIT27complete66.6667,64partial44.6429,9nogold40.7407;2nooptimizedsource. Descriptive only. Corrected audit02source counter;01preserved.
- 2026-11-06T00:37:45+07:00 | T-007 | DESIGN existing checkpoint test |200vs307 paired runtime, train100+heldout150; no newtraining, pending exact307availability/provenance and route.

- 2026-11-06T00:49:28+07:00 T-005 ENG readiness: frozen100slots/50sources, CPU2pass,927tests7skips,Ruffpass,two exact shard hashes. Launch under existing ARCH approval; no outcome or BEST decision. Plan outputs/v13-eng/t005-pilot-01/plan.json.

- 2026-11-06T00:55:35+07:00 | T-007 | Route reviewed, not model-approved yet. Independent hashes PASS for both adapters/configs/progress;200cursor1600,307cursor2450; each16,232,448adapter elements,248matching tensor shapes. Paired same-base CUDA FP16 route accepted; exact package and CPU2/preflight4 receipts pending. Evidence: outputs/v13-arch/t007-review-01/review.json.

- 2026-11-06T01:00:14+07:00 | T-008 | Semantic-fit attribution gate FAIL:6/10 clear semantic errors,4/10plausible equivalent correct plans,0identified wrong labels. Examples: phone contactID vs same phone_number scores0; unfiltered read followed by correct pump-off scores0.5. Official scores remain unchanged; no alternate evaluator or adjusted fit threshold. T007 proceeds unchanged; synthetic quality must distinguish semantic success from canonical-call fidelity. Evidence: outputs/v13-arch/t008-semantic-01/report.json.

- 2026-11-06T01:01:13+07:00 T-007 ENG readiness measured: recovered adapters match archives; frozen250inputs;CPU2PASS;preflight4PASS;932tests7skips,RuffPASS. Final ARCH approval pending; no model result. Receipt outputs/v13-eng/t007-readiness-01/freeze.json.

- 2026-11-06T01:05:27+07:00 | T-005 | Frozen strict-parser review found2synthetic duplicate-key completions accepted with last-value overwrite. Pilot occurrence unknown; no results read or recipe change. Require raw-output duplicate-key validation at terminal, preserve all slots and automatic-pass cohort, no repairs/replacements. Evidence outputs/v13-arch/t005-review-03/parser-review.json.

- 2026-11-06T01:09:30+07:00 | T-007 | APPROVED manifest32452620:independent536file hashes and exact upload members,250disjoint inputs/initialenvprivacy,CPU2/preflight4,932tests7skips/Ruff. Same-base checkpoint-only CUDAFP16 pair;heldout150primary/train100diagnostic. No run/score result yet. Evidence outputs/v13-arch/t007-review-02/report.json.

- 2026-11-06T01:18:51+07:00 | T-007 | ENG executed ARCH approval: private datasetv1 ready, acc8 claim, notebookv1 submitted once; manifest32452620 unchanged; CPU2/preflight4/932package tests and935terminal scorer tests pass. No measured outcomes yet. Receipts: outputs/kaggle/v13-eng-t007-pair-01/push-01-result.json and dataset-verify-01.json.

2026-11-06T01:21:18+07:00 | T005/T007 | Audit readiness only | T005 extractor8synthetic tests+Ruff; preserve fixed20 and100denominator, inspect strict JSON and generation visibility only after terminal. T007 scorer static review matches pre-registration; no score or gain claim. Evidence: outputs/v13-arch/t005-audit-prep-02/checks.json; outputs/v13-arch/t007-scorer-review-01/report.json.

2026-11-06T01:23:21+07:00 | T009 | Approve CPU feasibility | Exact911eligible gold, E5vsretainedMMR as sole varied policy; all assistant targets and context+256reserve, no silent drop, no model/training/dev look. Prior Q12-005/P11-064/R11-0190 do not answer exhaustive matchedMMR coverage.

2026-11-06T01:32:56+07:00 | T009 | KEEP CPU feasibility | 911sources/2891pairs botharms,82996targettokens identical; maxprompt11577E5/11444MMR, maxtarget127, allfit16384with256reserve. Historical8072 complete733E5/714MMR; all2272historicalmain gold rows byte/token identical. No schema compression needed; no SFT/RAM/gain claim. Evidence: outputs/v13-arch/t009-fit-01/report.json and independent-review.json.

2026-11-06T01:35:34+07:00 | T010 | Approve CPU INF4 | Existing trainers are singleepoch by construction; citedS01/S03/S29multi-epoch recipes require explicit reproducible plan and exposure/resume accounting. No claim of historicalbug, no model/training execution. Exact1epoch parity and2/3epoch synthetic coverage tests required.

- 2026-11-06T01:47:32+07:00 — T-010 ENG measured: historical2450pairs/803sources reproduce307/614/921groups,tail2; exact1epoch CUDA/MLX LR, strict plan-bound restore. 942tests7skips/Ruff PASS; independent ARCH60configs/1417boundaries/502skips PASS. No model run/trainer integration; final acceptance belongs to ARCH.

2026-11-06T01:48:45+07:00 | T010 | KEEP CPUinfra |60independent configs/1417resumeboundaries/502skips; historical2450/803 and307/614/921groups exact;942tests7skips/Ruff. Actual optimizer/RNG restore and future skip-policy remain separate.

2026-11-06T01:48:45+07:00 | T011 | APPROVE CPUpaired artifacts |Exact original2450rows/803sources, E5byte/token control and retainedMMR sole variable; preserve2272gold+178ASR and partial trajectories. T009already answers goldfit; originalASRparity and materialized pair identity are the new readiness question. No model/training/upload.

- 2026-11-06T01:57:43+07:00 — T-011 ENG measured: exact historical E5 file SHA restored; both arms2450pairs/803sources/65981targettokens,178ASRprefixes verified, all2450MMR prompts changed, context margins positive. 948tests7skips/Ruff pass. Await ARCH independent acceptance; local artifacts only, no training authorized.

2026-11-06T02:00:16+07:00 | T011 | KEEP CPUpaired artifacts |E5entirefile matchesoriginalSHA1c6ec862;MMR33d2936d;2450pairs/803sources,65981targets, all178ASRboundaries independently checked;47inputpins;948tests7skips/Ruff. MaxMMRprompt8715fitsreserve; partial membership preserved. No model/memory/quality claim.

2026-11-06T02:08:04+07:00 | T009 coverage clarification |Existing artifacts show164missing suffix steps in70of803represented sources, plus455steps in108absent sources. Main trainer dropped no additional rows from prepared2450, but prepared gold coverage was incomplete. Full911gold plus unchanged178ASR would be3069pairs/84915targets; this is not an approved dataset/training run. Preserve ASR explicitly in any coverage-only comparison.

## 2026-11-06T02:33:03+07:00 — T-012 — APPROVED CPU integration only
T010 passed 60 configurations and 1,417 cursor boundaries, but has no tensor-state integration. Existing one-epoch CUDA trainer already saves optimizer/scaler/RNG; R11 exact-resume experience is reusable but its CUDA pilot changes optimizer/capacity and lacks resume. Approved an opt-in multi-epoch core tested on tiny CPU tensors against an independent historical arithmetic loop and every resume boundary. No pretrained model, GPU execution, or training recipe selected. Sources S01/S03/S29 motivate the multi-epoch capability; T007 result remains pending.

## 2026-11-06T02:35:44+07:00 — T-013 — KEEP documentation consistency
45 source records; zero unresolved live dossier/spec references. S45 corrects imported S12 year2045 to2024using cached primary header17Jun2024and exact pass8<25percent quote. Original source/decisions preserved. Clarified greedy decoding as retained engineering control, updated T001/T002/T004/T012 statuses. This does not lock the pipeline or change outcomes. Evidence: outputs/v13-arch/t013-doc-qa-01/report.json.

- 2026-11-06T02:44:53+07:00 T-012 ENG measured:9CPU tests/42boundary continuations, independent oneepoch arithmetic,948full-data tests7skips/Ruff PASS. No score claim; await ARCH independent decision. Evidence outputs/v13-eng/t012-core-01/report.json.

- 2026-11-06T02:49:46+07:00 T-012 ENG corrected measurement: ARCH rejected prior optimizer-order identity. Explicit ordered names now reject same-shaped reordered registration before state mutation; streaming digest supportsPython3.10.948full-data/30CPUtorch/Ruff PASS; ARCHdecision pending. Evidence outputs/v13-eng/t012-core-02/report.json.

## 2026-11-06T02:51:54+07:00 — T-012 — KEEP corrected CPU trainer core
Initial review found silent wrong-moment assignment after equal-shaped parameter registration reordering (maxabs0.03609/0.05147). ENG bound ordered optimizer names and reused Python3.10-compatible hashing. Independent6configurations/38resume boundaries now match weights, optimizer/scaler/RNG, journals and cursors exactly, including natural nonfinite-gradient skips; reversed order rejects before mutation. Final948tests7skips plus30CPUtorch tests/Ruff PASS. Evidence: outputs/v13-arch/t012-review-02/report.json and outputs/v13-eng/t012-core-02/report.json. No actual CUDA/pretrained/model-quality evidence. Sparse checkpoint journal-ahead remains fail-closed; no arbitrary crash recovery claim.

- 2026-11-06T03:04:44+07:00 T-015 APPROVED CPU preparation only: exactT0112450prefix+619T009gold rows,3069pairs/911sources/84915targets. No model, label transfer or training; independent review required.

- 2026-11-06T03:06:49+07:00 T-016 APPROVED archival CPU tuple-feasibility diagnosis on T001train100, using S46dataflow motivation. Exact first-proposal alignment; no model or devlook. An optimistic structural opportunity is not a deployable policy or semantic gain.

- 2026-11-06T03:08:30+07:00 T-016 DO NOT ADVANCE:130aligned proposals/70sources,27raw-argument-different proposals/34fields,0gold-supported multi-field tuples and0potential tuple rejects.3differing goldvalues are observed;2also have observed wrong alternatives. Gate10sources fails. No model/policy or semantic-score claim; same-record constraint does not select the correct row.

- 2026-11-06T03:11:46+07:00 T-015 KEEP local CPU artifacts:53pins,3069pairs/911sources,2891completegold/178unchangedASR,2450byte-identical prefix,619new retokenizedrows,84915targets each.955tests7skips/Ruff pass. No model/training/label-transfer authority.

## 2026-11-06T03:27:33+07:00 — T-017 — KEEP corrected draft documentation
ENG final review accepts exact WORKSTREAMS and ENVIRONMENTS hashes in `outputs/v13-eng/t017-review-02/report.json`. Repository Ruff lint plus changed-file formatting is documented honestly: two inherited pinned MMR files remain outside the format baseline. Teacher CPU2 uses a fresh approved prepared run and never overwrites an existing receipt. Six blank-owner workstreams and explicit CPU/torch/lint/GPU boundaries retained. Fresh setup and final Phase4 exports remain unverified; no execution authorized.

## 2026-11-06T03:30:05+07:00 — T-018 — APPROVE fresh CPU setup verification
T017 checks metadata only. Python official venv guidance S47 says recreate environments at their destination. ENG may install documented pins into new isolated main/torch/lint directories and reproduce the accepted CPU contracts, recording all resolver failures without changing pins. No existing environment, pretrained model, CUDA job or data transfer is authorized. T005/T007 terminal handling takes priority.

- 2026-11-06T03:39:46+07:00 — T-007 measured by ENG; ARCH decision pending. Complete paired T4x2/FP16 heldout150:20033.728042 vs30726.305820,delta-7.422222,95%CI[-11.866667,-3.288889],gateFAIL. Train10057.55vs49.55,delta-8,CI[-15.5,-1]. Falseemptyheldout1->27/train3->20. Evidence outputs/v13-eng/t007-score-01/report.json; no BEST change.

## 2026-11-06T03:43:49+07:00 — T-007 — REJECT historical checkpoint307. Heldout150 drops33.728042 to26.305820, delta-7.422222,95percentCI[-11.866667,-3.288889]; train100 drops57.55 to49.55. Keep checkpoint200/BEST unchanged; no dev/audio confirmation. This result applies to the historical E5 recipe.
Evidence: `outputs/v13-arch/t007-terminal-review-01/report.json`.

## 2026-11-06T03:43:49+07:00 — T-018 — KEEP same-Mac fresh CPU setup:40/47/1package pins,3pipchecks,955main tests7skips,30torch tests and Ruff pass. Initial layout/wrapper failures preserved; no source/dependency patch. Fresh-machine OS/Linux/CUDA/model readiness remains unverified.
Evidence: `outputs/v13-arch/t018-review-02/report.json`.

## 2026-11-06T03:45:05+07:00 — T-019 — APPROVE train-only archival stopping diagnosis
Use only complete T007train100 traces and existing exposure evidence to distinguish valid no-tool completion from parser/timeout failures. No new inference, heldout semantic inspection, training or runtime heuristic. This is post-hoc TRAIN diagnosis.

## 2026-11-06T03:46:27+07:00 — T-019 — ACCEPT archival diagnosis, no runtime change
All20false-empty307cases in fixed train100 show step0 empty model output,1generated token,finish_reason=stop and final_text=true, before actual calls.17are new versus200;6were full successes under200. No affected timeout. This establishes the recorded output mode, not the exact stop-token ID or optimizer/data causality. Prioritize supervision/stopping diagnosis; no parser patch or anti-EOS heuristic authorized. Evidence `outputs/v13-arch/t019-empty-diagnosis-01/report.json`.

- 2026-11-06T03:50:34+07:00 — T-005 ENG measured, decision pending ARCH:100fixedslots,30automatic accepted,22sources,19novel unique signatures,0multi-record candidates; gates40/30/20/10 not met. Evidence outputs/v13-eng/t005-metrics-01/report.json. Semantic20/duplicate-key audit pending; no scale or training.

## 2026-11-06T03:55:53+07:00 — T-005 REJECT teacher pilot recipe
Fixed100 attempts yield30automatic across22sources,19novel unique signatures, below40/30/20. Original deterministic20 manual audit:11pass,8clearsemanticfail,1ambiguous. Both solvers agree on fabricated phone/IDs, wrong conditional branches, wrong Friday subscription and unsupported timing. Fiveautomatic tasks contain top-level done=false despite ok=true. Strict raw JSON flags21builders (including2duplicate-key builders alreadyfailed),0accepted affected. Frozen multi-recordproxy0 is underinclusive: it misses correct1171:0 and wrong1171:1; do not interpret as absence of actual binding. Exact corpus/reference/source pins and metrics independently reproduced in outputs/v13-arch/t005-terminal-audit-01/. No scale-up, student mixture, repaired primary yield or BEST change.
