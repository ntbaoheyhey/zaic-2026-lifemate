# Independent architecture experiment: plan, bind, execute

Status: S0 reviewed; proceed to S1 preflight only. **No model-quality result yet**.
Mandatory user instruction: follow [stage-by-stage review](PLAN_EXECUTE_STAGE_GATES.md).
The first Kaggle run is **preflight only**; a separate evidence-bound review is
required before full152. Completion alone never authorizes advancement.
This is a separate alternative to the team's current native/MMR policy. It is
not another ASR swap, a rename of the native controller, or the observation-ledger
patch. The user's 06 November clarification explicitly requests a competing
pipeline to test whether the team's present architecture deserves further work.

The earlier G1 result rejects a direct Gipformer swap in frozen Main200/E5. It
does not block a new controller with ASR2. The observation-ledger draft remains
separate and is not part of this branch or experiment.

## Architecture

```mermaid
flowchart LR
  A[Audio and history] --> B[Same ASR2]
  B --> C[Request, context, installed catalog]
  C --> D[One Qwen LLM: declarative JSON program]
  D --> E[Validate program and dependencies]
  E --> F[Bind values from actual observations]
  F --> G[Sequential executor: one ToolEnv]
  G --> F
  G --> H[Actual calls and state hash]
  G -->|Failed dependency or incomplete plan| D
```

| Component | Current native/MMR baseline | Alternative |
|---|---|---|
| Decision unit | Native tool call(s), followed by another model turn at a read barrier | Program of ordered steps with explicit data dependencies |
| Read-to-write argument | LLM generates the observed ID/value in a later turn | Executor resolves a typed path/reference from the actual read result |
| Retrieval | MMR example selection | No examples in initial candidate; matched no-demo native arm separates this factor |
| Completion | Model emits terminal text after its tool loop | Explicit program completion, accepted only after every planned step succeeds |
| Unexpected observation | Another native generation | Abandon the unexecuted suffix and request a new program; retain every actual call |

The compiler accepts JSON, not Python or arbitrary executable expressions.
References cannot point forward or create cycles. An exact record selector must
match exactly one record; missing or ambiguous matches stop the suffix, never
silently select the first record. Schema and existing literal-ID provenance
checks still apply. Literal arguments are not claimed to have formal semantic
grounding; an incorrect but admissible plan can still execute incorrectly.

Historical actions are already applied. The executor never clones or rolls back
the environment, fabricates tool results, removes actual calls, or automatically
retries a timed-out sample. Execution remains sequential because the environment
is mutable. A tool's `done=true` is not a completion oracle for the whole request.
The LLM's `complete` decision remains fallible and must be evaluated.

## Research basis and limits

- [LLMCompiler, ICML 2024](https://proceedings.mlr.press/v235/kim24y.html) separates
  planning, dependency dispatch and execution. This motivates the alternative
  decision unit and result references. We do not reproduce its parallel executor
  or transfer its reported benchmark gains to LifeMate.
- [Plan-and-Solve, ACL 2023](https://aclanthology.org/2023.acl-long.147/) studies
  explicit planning before solving. Its reasoning benchmarks motivate testing
  decomposition, not a claim that this tool controller will improve ZAIC.

Both official proceedings were retrieved on 06 November 2026 (VN); source text
receipts are kept with the private experiment records. This is an adaptation,
not a faithful reproduction of either paper.

## Frozen comparison before any model run

Use the same Main checkpoint 200, ASR2 checkpoint 792, catalog, input order,
original splits, precision and T4 runtime in all arms. There is only one LLM;
the compiler and executor add no model parameters. Existing exported total:
5,321,691,648 logical parameters (subject to package verification before launch).

1. **Native + MMR:** operational baseline, frozen at upstream `1eb199c`.
2. **Native without demonstrations:** isolates removing MMR from the candidate.
3. **Plan-execute without demonstrations:** independent candidate in this branch.

The candidate must beat the operational baseline, not merely the weaker ablation.
First evaluate gold text to isolate controller capability; only a promising
candidate advances to live ASR on the identical sources. Do not compare a gold
candidate score against an audio baseline score. Each model stage uses the full
fixed panel, including failures and timeouts; preflight is a technical gate only.

Use original dev-A 152, not a hand-picked subset of the G1 failures. The shared
bundle SHA is `09ec9d052eff7d9358811500180aa4f9365ed70d46210e0efdcd6f34924e0d61`;
ordered IDs SHA is `0ae3196e44b5b933ec24f8228ecdcd0f227947bda2d9ea615906a308c97a387c`.
Do not use protected dev-B, validation or public for design/selection. Repeated
dev-A use limits generalization; eventual promotion requires independent review.

Budgets: 30 seconds per source including live ASR when present, 10 actual calls,
context at most 16,384 tokens. Native arms keep 10 turns × 256 generated tokens;
the program arm gets at most 4 planning turns × 512 tokens (2,048 maximum).
This adapts turn/token allocation to the architecture; it is not an equal-token
compute benchmark. Report actual generations, tokens and latency per arm.

Kaggle notebook title: `[Notebook]ZAIC26_PlanExecute_P1`; code dataset title:
`[Dataset]ZAIC26_PlanExecute_P1`, private and shared with group 5572999. One
notebook uses `MODE="preflight"` or `MODE="full"`; full must run all three
preflight arms first. Publication/launch is pending exact packaging, runtime
pins, CPU2, source-access/quota and account-claim checks. No deployment claim
is implied by this document.

Primary endpoint: paired local proxy score, all 152 sources, 5,000 source
bootstrap replicates, seed 2026. A large-effect candidate needs at least +5
points over native/MMR and a positive lower 95% CI before independent follow-up.
Report state match, actual-call F1, false-empty, true-empty, false-positive,
timeouts/errors, P50/P95, and history/ask/multi-call/rare-tool/numeric-time groups.
No automatic pass when an aggregate gain hides a protected-group regression.
Also report strict-program validity, unresolved references and replans separately.

The current LLM was fine-tuned on native tool calls, not this program language.
An initial failure may therefore reflect interface training, rather than prove
that all plan-based architectures are inferior. A subsequent matched training
study, if warranted, must explicitly separate architecture and training effects.

## Data and implementation validation

`scripts/audit_plan_execute.py` runs a **scripted gold-program CPU audit** over
all 1,081 original training sources. It checks exact calls/state against a direct
gold replay, including unique observed-ID bindings; no model is loaded. Gold
constructs the programs, so a perfect audit is **not model accuracy**, an oracle
score improvement, or evidence of generalization.

Initial audit: 1,081/1,081 call logs match; 1,081/1,081 final hashes match; 663
arguments use result references across 437 sources. There are 930 completed
programs and 151 actual missing-info calls. No dev/validation/public replay,
training pair export, or labels uploaded. Audit inputs and controller hashes are
in the private receipt. These results establish representation/execution coverage
for the original training set, not that the LLM can generate the programs.

Training, if later needed, must use all eligible training sources and complete
trajectories, with explicit exclusions for the existing holdouts. The 1,081
development sources and 1,545 official sources are not interchangeable training
pools. No existing split or team training job changes in this branch.

Implemented entry points:

- `src/lifemate/plan_execute.py`: strict parser, dependency binder and controller.
- Existing inference CLI: `--controller plan-execute --max-steps 4 --max-tokens 512`.
- `scripts/submission_entrypoint.py`: accepts the new controller in an immutable
  package; native-only experiment flags remain rejected for this controller.
- `tests/test_plan_execute.py`: bindings, ambiguity, pre-dispatch validation,
  failure/timeout call retention, no-call, ask, state privacy and pipeline wiring.

The native/MMR implementation and BEST selection remain untouched. The new
controller is opt-in and has not yet been evaluated with model-generated plans.

## S0 review — 06 November 2026

Decision: **proceed to the Kaggle preflight only**. No inference-quality or
full-panel acceptance is implied. Independent review of all twelve preflight
traces is required before a separate full152 run.

| Evidence | Result |
|---|---|
| Full unittest suite with BTC data | 973 tests, 7 skips, no errors/failures; 54.024 seconds |
| Changed Python files | 10 files pass Ruff check and format |
| Exact packaged controller, scripted original-train replay | 1,081/1,081 calls and states match; 663 bound arguments across 437 sources |
| CPU2 with real ToolEnv and tokenizer, no model | Two sources in each of three arms; no timeout/error; hard watchdog verified |
| Notebook CPU setup | All four compressed/extracted and nested/flat mount layouts pass |
| First-turn context audit | 456/456 prompts fit, including generation reserves; no truncation or source removal |
| Native baseline core | Native agent, backend, prompt renderer, retrieval and watchdog bytes match `1eb199c` after LF normalization |
| Privacy/package | Only fixed dev-A gold inputs, initial environments, runtime/code and original train demonstrations; no target labels, final states or weights |

Maximum first-turn prompt tokens are 10,724 (native/MMR), 8,753 (native/no-demo)
and 6,471 (plan-execute), with generation reserves of 256/256/512. This is not
evidence of a latency or score improvement. Later observations can lengthen the
context and remain subject to runtime checks.

The initial full run failed on a missing SciPy dependency and one synthetic-worker
startup timeout. After installing SciPy, the unchanged affected tests passed on
an exact source snapshot on Linux. A subsequent snapshot lacked Git identity for
an existing resume test; supplying the original read-only Git identity resolved
that environment issue. The final complete suite passed. The seven skips are
upstream CUDA/PEFT training checks; no local model was loaded.

Review repairs: reject scientific-notation overflow in strict JSON; record
planner prompt sizes and successful parsing; deduplicate native generation
telemetry across multiple proposals from one generation. All repairs precede the
final packaged train audit and test suite. The source-to-test-to-package hashes
were checked before accepting S0.

Frozen research manifest:
`f427e9070ed560abee12472a511a8fe79f78baa57430a43bf070f49566d66a26`.
Packaged controller:
`16947571719d2814ccf33b8fa5c954b58bfe665e42feeddde16f88ea671affae`.
Private receipts retain every previous failed check and the final S0 review.

Remaining questions for S1: can the native-trained Main200 generate this program
language; do paths/selectors bind correctly; do generated programs repeat or
omit actions; do completion decisions, truncation and latency remain acceptable?
Different step IDs do not formally prevent semantically repeated actions. A
valid schema does not establish a correct plan. These are reasons for a limited
preflight and trace review, not reasons to claim success or abandon the entire
architecture before observing the model.

## S1 v1 review — bootstrap failure

Decision: **revise**. Exact Kaggle version 1 failed in cell 3 after dependency
installation and before starting the experiment subprocess. The session log
records `ValueError: Expected exactly one pinned model export` while locating
ASR, at about 124 seconds. There are no prediction or execution traces.

The selected training output provides merged ASR weights, but its training
`run.json` is not the deployed export's `run.json`; its config and tokenizer
also differ from the deployed metadata. The resolver incorrectly assumed a
complete deployed directory was present in that output. The four-layout setup
test did not exercise this resolver. Successful input extraction was therefore
insufficient launch evidence.

Repair: package the exact small deployed ASR metadata from the original frozen
comparison package, verify its existing hashes, and join it to the uniquely
located, hash-verified source weight file under Kaggle temporary storage. Keep
the original model/config/tokenizer hashes and parameter limits. The new helper
does not load or convert models. Preserve a bootstrap traceback separately from
the model-run log. Reject missing, ambiguous or corrupted inputs.

Regression coverage includes four extracted/archive and nested/flat metadata
layouts, intentionally different training metadata, missing/duplicate weight
sources, changed weights/tokenizers, missing/duplicate LLM exports and changed
original metadata. A successful repair check permits another preflight only.
All twelve actual model traces, runtime and latency evidence still need review;
neither architecture acceptance nor full152 approval is established.
