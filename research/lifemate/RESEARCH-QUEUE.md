# v19.2 research queue

USER RESUMED at 2026-11-10T18:57:03+07:00. The v19 heartbeat is ACTIVE hourly under the latest user AGENTS.md; 14 legacy schedules remain PAUSED. Current status is in V19-NOW; prior pause handoff is historical.

U2 | U | >=10 | CPU | DONE | Pilot50 and expansion1900 each audit20/20;expansion5170native decisions,max2955tokens,719unique requests;no more unseen-app generation within1994/2000used.
U3 | U | >=10 | CPU then <=0.5 GPU-h | CLOSED | CLOSED as selector:1/360outcomes,firstsample hardtimeout;no calibration rank,no retry;R2 uses A152+public.
U1 | U | >=10 | CPU then bounded teacher only if needed | BLOCKED | Reaudit39/44,18/20;known fixture exclusions leave35on10apps;no scale/teacher retry;use U2 as main source.
B1 | B | >=10 | CPU | DONE | DONE20/20replays,19/20manual;19whole sources retained after one role mismatch;prepare source-balanced R2 corpus with gold/U2/paraphrases.
B3 | B | >=10 | CPU | OPEN | CPU census:R2synthetic35/65asks,18immediate/17aftercalls;no loss-weight knob;inspect known-versus-missing pairs within existingTRAIN.
B5 | B | >=10 | CPU | OPEN | R2has15/65synthetic>=3call goals,13cross-app,0history;retain final calls;next TRAIN-history replay viaB6.
E2 | U | enables>=10 | CPU/source reading | DONE | Exact04Nov rule snapshot and user-authorized catalog/code scope recorded;public examples remain excluded.
E1 | U | >=10 | source reading | DONE | No universal45->90size target;keep>=3000unique request aim/39TRAIN families/currentcap;historycoverage next.
B2 | B | >=10 | CPU implementation then <=0.5GPUh | CLOSED | B26firsthardtimeout/all40completionfails;0acceptedrollouts,no retry or scale-up.
B4 | B | >=10 | depends on B2 | BLOCKED | No preference pilot before verified paired rollouts exist.
A1 | A | 5-10 | source reading/CPU | CLOSED | CurrentAPIreturns1;oldR6agent-1.25/C8A152-2.4452;no new alternatives or slot evidence,noGPU/retry.

U4 | U | >=10 | <=1GPUh+CPU | REJECTED | Timeout;1586unique,manual14/20<18,pairedR2family12/39;no retry.
R2 | U+B | >=10 | <=4GPUh | REJECTED | Epoch complete/60updates but64attempts;4gradient overflows violate no-skips;no evaluation/auto retry;CPU repair evidence next.
B6 | B | >=10 | CPU | DONE | 172history-ID candidates;20/20original andrenamed replays,22IDs/33calls;noR2change;reserve for separately registered later recipe.
B7 | B | >=3 | CPU | DONE | TRAIN73no-call/115terminal asks;40/40replay+review;no-call includes5reasons;R2unchanged.

B8 | B | >=3 | CPU | REJECTED | Withdrawal20pairs replay40/40but naturalness16/20<18;explicit speaker-pronoun suffix defect;no training/R2change;revision needs separate preregistration.

B9 | B | >=10 | CPU | DONE | 115/115ask replays;35effectful-prefix parents;20/20manual independent-goal review;R2has1gold+2synthetic;later recipe needs prospective strata.

U5 | U | >=10 | CPU | DONE | 872attempts,804parents/1527lexical variants;1586unique including484originals;exactslots alone insufficient.

B10 | B | >=10 | CPU | DONE | All9no-history eligible parents,18/18replays,9/9manual;4tools/8unique pairs,reserve only,noR2change.
U6 | U | >=3 | CPU | DONE | Hash20audit14/20;order/polarity/scope/intent defects;frozen24/39candidates valid,12families;batchrejected.

B11 | B | >=10 | CPU | DONE | Nineexact-ISO history sources replay9/9,manual9/9;7implicit-clock requests muststillCALL;no naiveASKaugmentation orR2change.

B12 | B | >=10 | CPU | DONE | 186/186temporalreplays;28exactmatches;manual20finds10direct/derived,10echo/arithmetic/unrelated;no automaticcausal strata orR2change.

B13 | B | >=10 | CPU | DONE | All28semanticstrata:13direct,2derivedshared,3echo,7arithmetic,2unrelated,1other-slot;R2one directrestore;future reserve only.
B14 | B | >=10 | CPU/source reading | DONE | ToolSandbox/ToolTalk support dependency annotation;ReAct<=+0.9on4large models,no scaffoldGPU;nextB15actual65U2dependencies.
B15 | B | >=10 | CPU | DONE | Manual39families/65parents;13compositionsallindependent,0cross-appdataflow;futureTRAINstrata needed;R2unchanged.
U7 | U | >=10 | CPU | DONE | 44unique/65selectedrequests;484/1452eligiblepool;max7duplicates;no newtasks or teacherretry.
B16 | B | >=3 | CPU | DONE | 35terminalasks/18immediate;20missing-choice+15ambiguitycomponents,0history;future known-history controls needed.

B17 | B | >=10 | CPU | DONE | 931replays;159equalitycandidates;SHA20manual17direct/16whole-supported,1goldrefreshomission;noR2change.
B18 | B | >=3 | CPU | DONE | Planned source multiplier mass byask/nonask and duplicateutterance recorded;not gradients/no reweighting.
U8 | U | >=10 | CPU | DONE | Largest repeated request7/65syntheticparents;massconcentration quantified;future recipe may balance wording subject to state/behaviorcoverage,activeR2unchanged.

B19 | B | >=10 | CPU | DONE | All13frozenR2 candidates reviewed;12genuine dependencies,1explicit echo;no activeR2change.
B20 | B | >=3 | CPU | DONE | All15reviewed;4currentreads,1knownomission;11draft/future/echo;no targetrepair orR2change.
B21 | B | >=10 | primary sources | DONE | ToolRL2A10080GB/contentreward isnotT4executionloop;keepB2fresh-env20x2afterR2,noGPU.
U9 | U | >=10 | CPU | DONE | Fixed65parents/160decisions/all39family multiplicities permit optimal55unique vs44;59parents change;analysis only,no activeR2change.
R2-EVAL | U+B | >=10 | <=2GPUh | BLOCKED | Final R2 fails no-skips gate; worker remains prepared but cannot launch.

B22 | B | >=10 | CPU | DONE | Fresh environment/watchdog boundary passes5CPU contracts,880train/1580integrated tests;noGPU.
B23 | B | >=10 | CPU | DONE | Local acceptance defined:actual calls+replay/state+proxy1+whole-goal audit;official matcher unavailable;labels local.
U10 | U | >=3 | CPU | DONE | All65semantic/replay pass;55vs44requests,token-2.495percent;39families/160decisions;future-only,noR2change.
B24 | B | >=10 | CPU | DONE | APIGen/ReSTEM and known gold omission show execution/reward insufficiency;preaudit sources and everyretained candidate,no targetrepair.

B25 | B | >=10 | CPU | DONE | Frozen20TRAIN sources semantic20/20,priorreplay20/20;no replacement,targetrepair oractiveR2change.
B26 | B | >=10 | <=0.5GPUh | REJECTED | Firsthardtimeout,1/40outcomes,39unattempted,0candidates;0.104389GPUh;no reload/retry ortraining.
B27 | B | >=3 | CPU | DONE | 62native decisions,max8294total/101targettokens;allparser parity;no truncation oractiveR2change.

B28 | B | >=10 | CPU | DONE | Sixlocal acceptance contracts/1590integrated tests;reference state separate from proxy1;mandatory semantic review;no upload/export.
B29 | B | >=10 | CPU | DONE | Exacthistoricalpins:15/20sources present,22/62native decisions consumed;4whole/7partial sources;49targets seen elsewhere;B26notgeneralization,no pilot change.
B30 | B | >=10 | CPU | BLOCKED | B26has0acceptedcandidates;no rollout conversion/export or preference recipe can advance.
U12 | U | >=3 | CPU/source reading | DONE | 39families/6reviews;15selected/268eligible ambiguityparents identicalexceptIDwithmarker;0attributecontrols;20explicitmissing;noR2change.

R2-SCALE8 | U+B | >=10 | <=4GPUh | ERROR | Startup nestedconfig hash mismatch;0trainingsteps;CPU manifestrepair passes82files;extraattempt awaits userapproval,no automaticretry.

B31 | B | >=10 bucket,unmeasured gain | CPU | DONE | 931replays;56same-nameparents;SHA20review14ASK/6resolvedCALL;4inR2;future-onlyoriginalsourcecoverage.

B32 | B | >=10 bucket,unmeasured gain | CPU | CLOSED | 931sources/930unique requests,one duplicate group,0ASK-CALL pairs;no fuzzy broadening,newlabels orR2change.
B33 | B | >=10 bucket,unmeasured gain | CPU | DONE | 25/56decisions consumed;3whole/10partial/7absent;4/14terminalASKseen,5/6lastCALLseen;not a model-causality result.
U13 | U | >=3 bucket,unmeasured gain | CPU/source reading | DONE | Hammerpaper/code support consistent mapping,not entity-IDcausality;future12paired controls need exacttask accounting;no generation orR2change.
B34 | B | >=10 bucket,unmeasured gain | CPU | DONE | 21.023Mtokens;historical linear estimate22.03-25.55h exceeds20h before extra setup/eval;afterR2pass freeze a bounded whole-source recipe,not automaticfullpass.

U14 | U | >=3 bucket,unmeasured gain | CPU | DONE | 12/12pairs,24replays,12manualreviews,24IDs;referencepreserving only;2000/2000unseen-appcap exhausted,no model orR2change.

B35 | B | >=10 bucket,unmeasured gain | CPU | DONE | All36supported:27ASK/8resolvedwrites/1conditionalread-only;combined56reserve includes41ASK/14writes/1read-only;no newtasks,R2change ormodelclaim.

B36 | B | enables>=10 bucket | CPU | DONE | No3scope fits slower125percent+2hprojection;600gold+505U2 18.36-20.97h;no adoptedrecipe,next needs validR2timing/promotion.

U15 | U | >=10coverage bucket,unmeasured gain | CPU | REJECTED | Request-only505drops4actioncontracts while keepingASK;4manualgroups supported;no trainingequivalence orR2change.

U16 | U | >=10coverage bucket,unmeasured gain | CPU | DONE | 509sources preserve488contracts/39families/11apps,509exact archived receipts;489of783argument signatures only,no value/state equivalence.

R2-MANIFEST | U+B | enables approved pilot | <=4 GPU-h | BLOCKED ON USER | Existing request for one corrected-manifest attempt remains pending; do not ask twice or launch automatically.
U17 | U | >=10 coverage bucket, gain unmeasured | CPU | DONE | 294lost signatures:268groundedIDs,26habit today-date;11categories reviewed,no value/state equivalence;all omitted-state census next.
B37 | B | >=10 complete-goal bucket, gain unmeasured | CPU | DONE | Known original omission in both931gold scopes,absent600gold/frozenR2;augmentation-only failures separated;no repair orfull semantic certificate.
B38 | B | enables bounded R3 | CPU | DONE | Exact canonical-scope checkpoint decision exposure;125percent unreachable with current one-epochR2;futureR3needs explicit validator/routing/stopping contracts afterpromotion.
B39 | B | enables aligned complete-source training | CPU | DONE | All931sources/2850decisions byte-exact,2850parser checks,max9602tokens;semantic correctness remains separate.
B40 | B | enables unchanged training objective | CPU | DONE | Rawmass equal;tails4/4/5boost rowcoefficients2/2/1.6;480pilot fullbatches unaffected. No trainer orobjective edits.

U18 | U | >=10 coverage bucket, gain unmeasured | CPU | DONE | 943lost normalizedvisible signatures;allcurrentdate,88habit history,26targetdates;1452exactreceipts;not trainingequivalent.
B41 | B | enables bounded R3 | CPU | DONE | Four scopes: source-complete order still leaves unseen sources at50percent and unequal1to2exposure at125percent; define objective horizon, no curriculum adopted.
U19 | U | >=10 coverage bucket, gain unmeasured | primary sources | DONE | Deita paper/code and ToolSandbox support state-predicate coverage before token-budget selection;39family CPU audit next, no model.
B42 | B | >=10 complete-goal bucket, gain unmeasured | CPU | REVIEW NOT PASSED | 11/12 supported, 1 uncertain started-versus-completed vacuum premise; 12 exact archived replays, no target repair or exclusion; inspect existing completion evidence before any future scope.
B43 | B | enables valid future expansion | CPU | DONE | Twelve independent R3 contracts derived from current routing/epoch/terminal/resume branches; implementation blocked on promoted R2 and frozen scope.
B44 | B | >=10 complete-goal bucket, gain unmeasured | CPU | DONE | 20of24reviewed:18supported,1existinguncertainty,1knownomission;20exactreceipts;explicitdonecontrols do not resolve robot completion;noR2change.
U20 | U | >=10 grounding bucket, gain unmeasured | CPU | DONE | 39family representatives classified;1452exactreceipts;41sources/82habitcalls use today;no compact-selection equivalence.
B45 | B | enables bounded R3 | CPU | BLOCKED | Compute exact token exposure only after valid R2 timing/promotion and semantic scope; no new budget or optimistic-rate adoption.
U21 | U | >=3 grounding bucket, gain unmeasured | CPU | DONE | All767typed ID arguments grounded in correctly typed prior results across550sources;no model ornormalization-equivalence claim.
B46 | B | >=10 complete-goal bucket, gain unmeasured | CPU | DONE | 102whole/118partial/709unreviewed/2flagged originalgold;R2=7whole/16partial/64unreviewed,0flags;49augmentation-only receipts excluded.

B47 | B | >=10 complete-goal bucket, gain unmeasured | CPU | DONE | 12of12supported,12fresh/archived exactcallhash,0errors;R2now19whole/16partial/52unreviewed,0knownflags;no subsetchange.
U22 | U | >=10 multi-goal bucket, gain unmeasured | CPU | DONE | 234exactreceipts/225pairs;78terminalASK/156without;0structuralfailures,12of12manualwhole-goalreviews pass;no newtasks.
U23 | U | >=3 state-grounding bucket, gain unmeasured | CPU | DONE | 677actionguards/0unknown;all9predicatefamilies one-sided;123internalchecks stayhidden;no newtasks orR2change.
B48 | B | >=10 label-quality bucket, gain unmeasured | primary sources | DONE | CLAMBER andToolSandbox paper/code;explicit visible premises/required effects/unknown categories;B49fixed12review completed.

U24 | U | >=3 state-grounding bucket, gain unmeasured | CPU | DONE | Frozen23guards preserve9observed outcomes;bothpool/subsetone-sided,noequivalence/R2change.
B49 | B | >=10 label-quality bucket, gain unmeasured | CPU | DONE | 12/12wholegoals supported,12fresh/prior exactcallhash,0errors;R2gold31whole/16partial/40unreviewed;noR2change.
U25 | U | >=3 clarification bucket, gain unmeasured | CPU | CHECK NOT PASSED | 89of268listresults include unrelated thirdentity,4inR2;no demonstrated wrongASK;retain check,U26groups followup.
B50 | B | >=10 completion bucket, gain unmeasured | CPU | DONE | 315lexical/25R2candidates;12whole-goal reviews supported,8conditional/4other,34calls/0errors;noR2change.
U26 | U | >=3 clarification bucket, gain unmeasured | CPU | DONE | 268/268requested duplicate groups/0violations;89unrelated distractors explainU25flags;originalreportpreserved,noR2change.
B51 | B | >=10 completion bucket, gain unmeasured | CPU | DONE | 25whole reviews;19conditional/18families,63calls/0errors;R2gold48whole/13partial/26unreviewed;noR2change.
B52 | B | >=3 conditional data coverage, gain unmeasured | CPU | DONE | 27mappings;2reserve-only domains andrain-false,0matched taskpairs;noR2change.
U27 | U | >=3 clarification bucket, gain unmeasured | primary sources | DONE | When2Call+ToolSandbox paper/code distinguish choice,identity andworldstate;U28fixed39review;no blanketreadrule orGPU.

B53 | B | >=10 complete-goal bucket, gain unmeasured | CPU | DONE | 12wholegoal reviews/21calls/0errors;R2gold60whole/13partial/14unreviewed;noR2change.
U28 | U | >=3 clarification bucket, gain unmeasured | CPU | DONE | 39classifications/15ASKfields;7choices+2privatefacts and6ambiguouslookups;18typedreferences;noR2change.
B54 | B | >=3 conditional completion bucket, gain unmeasured | primary sources | DONE | ToolACE+ToolSandbox distinguish actiontypes/forbiddenevents;B56frozen480CPUcheck,noEOSweight evidence.

U29 | U+B | >=3 implicit clarification bucket, gain unmeasured | CPU | DONE | All45ASKparents classified:gold10implicit,synthetic20explicit/15implicit;no synthetic implicit scalar omissions,no rewrites orR2change.

B55 | B | >=10 complete-goal bucket, gain unmeasured | CPU | DONE | Census27remaining originals passes57calls/0errors;all87frozen originals reviewed,no newflags orR2change.

B56 | B | >=3 terminal-completion bucket, gain unmeasured | CPU | DONE | 480 exact boundaries, 309 CALL/46 ASK/125 STOP, 171 complete terminals, zero label leaks/drops; no model or loss change.
B57 | B | >=3 premature-stop bucket, gain unmeasured | CPU | DONE | Four no-call originals retain supervised EOS: three withdrawals and one visible prior fulfillment; four exact receipts, zero explicit freshness-check examples. The repeated library wording retains a freshness caveat; no label repair or R2 change.
B58 | B | >=3 conditional-completion bucket, gain unmeasured | CPU | DONE | All 19 reviewed conditional originals retain supervised final STOP with exact receipts: 26 required effect calls and 28 other current calls. One false guard stops after reading; one positive action is followed by a false remaining guard. No alternate trajectories, model claim or R2 change.
U30 | U+B | >=3 clarification-coverage bucket, gain unmeasured | CPU | DONE | All 46 ASK rows from 45 parents reconcile fixed parent/group weights. Synthetic ASK contributes 82.5209 percent of ASK scalar mass; explicit synthetic omissions contribute 60.0829 percent. The extra B1 ASK preserves implicit entity ambiguity; no gradient claim or reweighting.
U31 | U | >=3 cue-confounding bucket, gain unmeasured | CPU | DONE | 1452 exact receipts;395 tasks with narrow missingness cues all end in ASK,44 after other calls. Broad chua has40 no-ASK examples, all one parking read-only template; no learned-shortcut claim or R2 change.
B59 | B | >=3 task-completion bucket, gain unmeasured | primary sources | DONE | ToolSandbox required retrieval milestones and native library duplicate guard separate current reads from repeated effects; RFC idempotence is not conversational freshness. No blanket skip rule; B60 existing-source census proposed.

B60 | B | >=3 stopping/omission bucket, gain unmeasured | CPU | DONE WITH UNCERTAINTY | All73 TRAIN no-call originals classified with exact archived receipts:27unsupported,24withdrawal,12social,6false-condition,3prior-fulfillment,1uncertain negative-brightness contract. The uncertainty is absent from frozenR2;72supported,0confirmed newdefects,no targetrepair.
U32 | U | >=3 clarification/negative-goal bucket, gain unmeasured | CPU | DONE | 40 exact archived receipts preserve 40 parking reads and zero parking writes; all14 unique requests supported. Fourteen compositions retain29 other authorized calls. One primitive family only; no narrow-cue matched controls or R2 change.
U33 | U+B | >=3 incomplete-task bucket, gain unmeasured | CPU | DONE | 44 exact archived receipts preserve88 independent prefix calls before terminal ASK;12/12 frozen whole-request reviews supported. Prefixes span11 apps; none retrieves the missing private choice. No blanket immediate-ASK rule or R2 change.
B61 | B | >=3 omitted-read bucket, gain unmeasured | CPU | DONE WITH UNCERTAINTY | Three exact no-call receipts separate historical price recall and an already-scheduled conditional lesson from one library freshness uncertainty in frozenR2. Prior reservation success does not conclusively discharge renewed search wording. Two unconditionally supported,one uncertain,zero confirmed defects; no repair or R2 change.
B62 | B | >=3 stopping bucket, gain unmeasured | primary sources | DONE | Primary paper, generator code and native ASK schema separate absent capability from missing required input. Whole installed-tool routes must be checked; historical recall can legitimately need no current tool. B63will inspect27existing unsupported originals; no newtasks,prompt orR2change.
U34 | U+B | enables next valid training decision | CPU synthesis | DONE | FrozenR2decision table consolidates480exact boundaries, one existing freshness uncertainty, missing unsupported/implicit-scalar controls and82.52percent synthetic ASK scalar mass. It authorizes no recipe orGPUchange: corrected-manifest decision remains pending,0activeGPU,BESTunchanged.
B63 | B | >=3 capability-mismatch bucket, gain unmeasured | CPU | DONE | All27 previously unsupported TRAIN originals have supported empty native-call contracts:20absent capabilities,6insufficient nearby operations,1conditional with both effect branches absent;27exact receipts,0mere missing-input cases. All27are outside frozenR2; no label,task orR2change.
B64 | B | >=3 omitted-current-read bucket, gain unmeasured | CPU | DONE | Among931eligible originals,13have earlier successful library evidence and exact receipts. Two current searches concern different titles; zero same-title fresh-read controls. Four new reservations use prior search IDs; one existing freshness uncertainty remains. No target repair orR2change.
B65 | B | >=10 clarification/completion bucket, gain unmeasured | CPU | DONE | Four implicit-scalar ASK tools have26existing positive original counterparts;10frozen hash-selected field reviews pass with10fresh/prior call-hash matches and0errors. Values come from5explicit requests,2histories,2current lookups and1conditional choice. Natural comparisons only,no matched controls,newtasks orR2change.
B66 | B | >=3 unsupported-capability bucket, gain unmeasured | CPU | OPEN | Map B63 requested native capabilities to existing eligible positive original trajectories; quantify whether a future reserve can contrast tool availability without generating tasks or changing frozen R2.
U35 | U+B | >=10 data-coverage bucket, gain unmeasured | primary sources | OPEN | Research minimum coverage constraints for a prospective complete-source mixture using existing examples; compare source balancing with decision/intent coverage, no adopted subset or new GPU.
B67 | B | >=3 incomplete-goal bucket, gain unmeasured | CPU | OPEN | Compare B9 original effect-before-ASK contracts with U33 independent synthetic prefixes; isolate history-grounded versus independently supplied goals using existing receipts, no new tasks or blanket ask-order rule.
U36 | U+B | >=10 capability-generalization bucket, gain unmeasured | primary sources | OPEN | Review function-masking and tool-availability contrast evidence for a future recipe; specify native validation and new-task authorization needed before any generation, no current R2change.
