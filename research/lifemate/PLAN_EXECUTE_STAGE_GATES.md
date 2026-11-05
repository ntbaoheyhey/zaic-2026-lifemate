# Mandatory stage review: independent plan-execute experiment

User instruction recorded on 06 November 2026: after every stage, evaluate
seriously whether it is sound and needs improvement, then decide whether to
advance. A completed process, green notebook or better aggregate metric alone
does not pass a stage. This requirement persists across sessions.

Every stage review must record its frozen inputs/code, evidence artifacts and
hashes, acceptance checks, failures and regressions, remaining limitations,
needed improvements, and one decision: **proceed**, **revise**, or **stop**.
Unknown evidence is pending, never a pass. Revisions get fresh artifacts and a
new review; preserve previous evidence. No approval question is needed for
routine fixes within the user's authorized independent experiment.

| Stage | Required review before advancing |
|---|---|
| S0: architecture/contract | Independent controller, comparison isolates its effect, no hidden-state/label access, strict dependencies, real-call retention, train1081 scripted coverage, focused and full tests, privacy/packaging audit. Scripted replay is not model accuracy. |
| S1: Kaggle preflight | Same frozen Main200 and ASR2 metadata, T4/FP16/runtime/parameter checks; CPU2 and four mount layouts; four fixed sources in each arm. Read every preflight plan/call trace, inspect failed/ambiguous bindings, context/truncation, timings and watchdog evidence. Determine whether the interface is usable enough for a full measurement. No quality-gain claim from four sources. |
| S2: gold-text full152 | Complete paired results including failures; local score, source bootstrap, state/call/empty/timeout metrics and preregistered error groups. Compare against native/MMR and no-demo native separately. Investigate mechanism and regressions; report training-interface confound. Only a supported candidate advances. |
| S3: live-audio full152 | Same ASR2 and all paired sources; establish end-to-end quality and latency, not a gold-vs-audio comparison. Recheck which groups gained/lost and the parameter/time limits. |
| S4: training or independent confirmation | Define a new hypothesis and matched experiment from prior evidence, preserve heldout exclusions and all eligible complete train trajectories. Training/confirmation needs its own protocol and review; no automatic BEST or public submission. |

The first notebook runs `MODE="preflight"`. The same notebook supports
`MODE="full"`, but full requires a separate review bound to the exact preflight
evidence, code/data manifest, runtime and model pins. Full still repeats its
technical preflights before the full panel; their runtime checks do not replace
the independent S1 review. Do not poll continuously: after launch, leave the job
running and inspect it when the user asks.

S0 reviewed: **proceed to S1 preflight only**, based on the implementation,
all-source CPU contract audit, complete test suite, packaging and prompt audit
recorded in [the architecture report](PLAN_EXECUTE_ALTERNATIVE_2026-11-06.md).
S1 v1 reviewed: **revise**. The notebook failed before model execution while
looking for deployed ASR metadata inside the original training output. The
original four-layout CPU gate checked input extraction, not model-export
assembly. Preserve the failure evidence, assemble the exact frozen deployed
metadata with hash-verified source weights, and test missing, duplicate and
corrupt exports before another preflight. No model-quality conclusion follows
from this bootstrap failure. S2–S4 remain unstarted; full152 remains blocked.
