# V20 gate board

| Variant | Hypothesis | Fixed gate | GPU-hour cap | State |
|---|---|---|---:|---|
| G0-A | Whole-trajectory all-layer rank64 can fit Qwen3.5-4B | Train exact >=95%; train rollout >=85; H50 descriptive | 1.5 | COLLECTED A03;TF191/501=38.12375% fails95;train rollout99/100;H50 1/50;INCOMPLETE;102 updates/10 skips;aggregate1.452223h;reruns exhausted;G1 closed |
| G0-B | Qwen3-4B-2507 fits and executes faster | Same G0 gate; choose H50 then speed within 2 points | 1.5 | B02 INCOMPLETE;ordinary retry exhausted. B03 PREPARED ONLY:fixed generic device repair;cap1.35h,cumulative1.433253h;CPU bootstrap406 pins PASS. WAIT explicit user retry exception;no claim/push |
| G0-R | Original completed R2 gains from all-layer synthetic training | A152 alpha1/0.35; H50; public only after existing guard | 1.5 | INCOMPLETE after single retry; restored pinned adapter but package rejects fewshot_token_budget0; zero measurements; aggregate0.12621h; no extra R2 launch |
| G1 | Full fit generalises beyond training | H150 >=60; A152 >=34.393463; zero execution errors; stated fallback | 12 | BLOCKED: A TF38.12375%;observed99 rollout10.10101,max full100 bound11;two-epoch projection21.28-25.37h>11;B unmeasured;manifest3267 preserved |
| G2 | Exact verified generation covers unseen apps | 5000–10000 verified tasks; per-batch audit >=18/20 | 0 | G2-a5145 unique tasks/56apps;accepted assembly5197 rows=5145program+37wording+15teacher;8identical variants omitted;scale pending;not G3 frozen |
| G2-teacher-pilot | Pinned AWQ MoE loads on T4x2 and yields verified rewrites/trajectories | Exact locks + manual>=18/20; state hash + no extra writes; pilot before scale | 0.5 within batch1 cap4 | COLLECTED budget timeout;38/50 attempts,23 verified trajectories; rewrite audit15/20 FAIL;all62 quarantined; aggregate0.47957h; retry exhausted |
| G2-wording-01 | Revised by R-1: user-voice contract and semantic review; microbatch8; r27-qwen2507-card/r27-vllm-batch-code; potential>=5-point ceiling unmeasured | Exact locks + hash-selected manual>=18/20; fresh50 sources; no scale before pass | 1 within G2-c batch1 cap4 | PASS18/20;collected50/50;37 eligible,2 known bad excluded;actual0.24276h,parent0.72233h;old62 remain quarantined |
| G2-wording-scale-01 | Passed wording01 pilot18/20; extend same recipe to1000 fresh sources with exact locks and critic | Per-batch fixed manual>=18/20; exclude known bad rows; no G1 bypass | 2.25 within batch1 cap4 | FAIL16/20;1000/1000completed;542critic-approved allQUARANTINED;eligible0;actual1.39225h;parent2.11458h;no same-setup retry |
| G2-wording-intent-01 | Revised by R-1: scale16/20 failures;complete-request variants plus verb/condition/daypart exact locks;r1-apigen-mt-v3/r28-toolacemt-v1;ceiling>=5 unmeasured | Existing exact locks + manual>=18/20;fresh50;no scale before pass | 0.75 within batch1 cap4 | FAIL50/50attempts,0lexical:objects instead of strings;manual gate unmet;actual0.306363h;schema02FAIL:50/50,10lexical,7critic;manual5/7<18/20;all7quarantined;0eligible;actual0.217199h,pilotaggregate0.523562h<=0.75;retry exhausted |
| G2-trajectories-01 | Scale verified G2-c component:200fresh multi-call parents;prior23accepted/15distinct | Existing state hash,replay,no-unrequested-writes;only accepted rows | 2 within batch2 cap4 | COMPLETE VERIFIED200/200;119accepted/81rejected by unchanged state/replay/write checks;106pinsPASS;actual1.648221h<=2;accepted assembly pending |
| G2-dependency50 | Revised by R-1: observation-linked cross-app arguments; r28-magnet-v1/r28-toolacemt-v1; potential>=5 unmeasured | Existing execution/replay/family checks; manual>=18/20 | 0 | PASS50/50 execute/replay;manual20/20;five conditional writes/five no-writes;code1620tests/Ruff PASS;retain50 |
| Track-A | Better Vietnamese ASR improves slot retention | CER <=9.9%; name/text and numbers no worse than ASR2 | 0 | 534clip FAIL: Zipformer12.2351%, PhoWhisper-small20.6803%, medium16.9718%, turbo20.1379%; retain ASR2 |
| G3 | Full-data winning recipe improves public | G1 held-out pass; public promotion and S2; zero errors | 12 | LOCAL candidate6781 rows/gold1545;2034masked;both renders PASS;A17.54M/B16.77Mtokens;G1 pass and final G2 required;no freeze/launch |

G0-BUG static evidence: outputs/handoff/v20/g0-bug-static-01 (three decoded sources per base).
1. loss_mask: All decoded assistant targets and im_end supervised; prompt and observations masked.
2. truncation: No truncation; full rows 2601 to 7689 tokens; global cap 16384.
3. template: Identical shared renderer and system prompt. Qwen3.5 empty think scaffold is input; historical template omits it consistently. Qwen3-2507 has none.
4. eos: Tool closing tag followed by im_end; trailing template newline is excluded. Native XML/JSON parser agrees.
5. precision: FP16 plus unmerged adapter chosen. NF4/merged/MLX comparison pending a completed checkpoint; no equivalence claim.
6. optimizer: A03 completed102 updates/10 normal scaling skips;all249 LoRA B matrices nonzero;effective LR and finite successful-step gradients recorded.
7. tools: Training allowed_specs and native controller both sort the same names and retain name/description/parameters/returns.
