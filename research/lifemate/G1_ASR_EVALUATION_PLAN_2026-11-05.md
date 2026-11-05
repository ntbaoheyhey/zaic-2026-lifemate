# G1: Main200/E5 — ASR2 versus Gipformer v3

This is an inference experiment, not training, a BEST promotion or a public
submission. It is preregistered before observing the new agent predictions.
P has independently retained MMR (`490bd06`) and started public inference. G1
retains its originally declared E5 control; the ASR-by-retrieval interaction is
a later experiment. P/R jobs, claims and state are not modified.

## Frozen comparison

- Original control: `heyu96/notebook-zaic26-v9-p-main-pair-a152-03`, version1.
- Original input dataset: `heyu96/lifemate-v9-p-main-pair-a152-03`.
- Complete 152-source dev-A bundle SHA:
  `09ec9d052eff7d9358811500180aa4f9365ed70d46210e0efdcd6f34924e0d61`.
- Ordered ID selection SHA:
  `0ae3196e44b5b933ec24f8228ecdcd0f227947bda2d9ea615906a308c97a387c`.
- Original materialized package SHA:
  `0c3453ed10adad87e6cda453180802d2bffc88088728afe8158ee80b003adafc`.
- Main checkpoint200, 4,539,265,536 parameters, same E5 bank and 2048-token
  budget, controller, ToolEnv, exact-prefix cache, order and hard watchdog30.
- ASR2: 782,426,112 parameters; Gipformer v3 epoch2: 69,651,511 parameters.
  Their respective combined totals are 5,321,691,648 and 4,608,917,047.
- Historical parent runtime: Python3.13.16, Torch2.11.0+cu130, Transformers5.13.0,
  tokenizers0.22.2, accelerate1.12.0, numpy2.1.3, FLA/fla-core0.6.0, no causal
  conv extension; T4 FP16. Native ASR retains the separate G0-tested
  Python3.11.14/Torch2.8.0+cu128 environment. Parent dependency changes block G1
  (only the `uv` installer is exempt).

The packaged agent/pipeline/prompt/few-shot files are the measured historical
bytes, not the latest retrieval implementation. The only backport to the frozen
LLM and Qwen ASR backends adds explicit dtype arguments. In particular the
historical generation timeout branch is preserved. New infrastructure adds
native artifact verification, correct ASR provenance, process cleanup and
error accounting. Both arms receive the same infrastructure and shared files.

## Gates and execution

Local CPU2 uses supplied ToolEnv, the exact bank and explicitly synthetic model
interfaces, including a history-audio sample. It checks wiring only, not quality,
tokenizer parity, CUDA numerical behavior or target latency.

One notebook has `MODE = "preflight"` or `MODE = "full"`. Both modes run four
GPU preflight inputs per ASR; full proceeds to all152 in both arms only when
both preflights pass. Indices `[0, 3, 16, 125]` are selected deterministically
from input/audio metadata: first sample, first history-audio sample, maximum
audio-reference count and maximum summed audio duration, with earliest-index
fill if these coincide. Labels and prediction quality do not select them.

Each arm/stage starts a separate process; no two ASR models share a worker.
Current and history audio are transcribed live inside each sample timer. No
cross-sample transcript/feature cache or retry of a timed-out sample. Model
load/warmup/reload time is recorded separately. Timeouts remain in the results;
execution errors, wrong model counts, incomplete IDs or runtime drift prevent
declaring a stage passed. Partial outputs are preserved on failure.

## Analysis after terminal completion

Use all152 paired IDs, including timeout/error outcomes, with the existing
local scorer. It is a proxy, not a verified reproduction of the portal scorer.
The main endpoint is score with recorded timeouts. Report both each arm's
absolute score and the paired difference with 5,000 bootstrap replicates,
seed2026. Original source ID is the sampling unit. Report a separate sensitivity
analysis clustered by installed-app set plus ordered gold tool-name sequence;
this is a task-signature proxy, not a verified speaker/session/source-family
annotation. Do not claim the latter has been audited.

Report separately, without combining them into a single gain:

- State match, actual-call F1 ignoring state, invalid replay hash and unknown
  in-flight tool/state counts.
- False-empty outputs when gold requires calls; true-empty full-score cases;
  false-positive calls on gold-empty samples.
- History versus no history; ask-only/ask-plus-action; multiple gold calls;
  rare tools (at most5 target occurrences in original1081 train); digit/time
  strata defined from gold request/arguments for evaluation only. These are
  diagnostic strata, not proven latent intent classes.
- P50/P95/max sample time, timeouts, execution errors, load/reload duration.
  LLM-process and native-ASR-process allocation peaks are separate; neither
  their sum nor the G0 ASR peak proves total GPU memory or A30 compliance.

A higher aggregate mean alone does not pass the quality gate. A candidate is
eligible for an independent confirmation only if both source and task-signature
bootstrap lower bounds exceed0, state match and mean call F1 do not decrease,
false-empty/false-positive/timeout/error counts do not increase, and true-empty
full-score cases do not decrease. Any subgroup score decrease is flagged for
review and blocks an automatic pass; small groups remain uncertain even when
their mean improves. Report all checks, not only those that pass. CI crossing0
is inconclusive. No threshold is changed after looking at predictions.

Repeated dev-A comparisons limit generalization claims. Any promising result
requires P-managed independent confirmation and then an ASR-by-MMR interaction
comparison before deployment. No protected dev-B/validation evaluation or BEST
change is authorized by this experiment itself.
