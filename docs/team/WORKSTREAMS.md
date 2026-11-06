# LifeMate v13 workstreams — DRAFT

Owners are intentionally blank. Current control: main checkpoint 200 + MMR + ASR2. No v13 candidate has passed promotion; A30 latency is unverified. Decisions and evidence currently live in `outputs/handoff/v13/PIPELINE-SPEC.md`, `DECISIONS.md` and `tickets/`. Phase4 is not complete.

Each ticket fixes one change, sources, control, dataset, metric and acceptance criteria before execution. Only approved model tickets run. Use immutable run directories, source hashes and atomic updates under `outputs/handoff/v13/.lockdir`. Share manifests and receipts across streams; never overwrite another stream's artifacts.

Follow [environment setup](ENVIRONMENTS.md). Commands run from the integrated repository root with `LIFEMATE_DATA_ROOT` set. The common CPU command is `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p '<pattern>'`. Substitute each pattern below. Torch checks use `PYTHONPATH=src:scripts "$TORCH_PYTHON" -m unittest discover -s tests/torch_checks -p '<pattern>'`. Before code commits, run the full main suite without `-p`, applicable torch checks and Ruff. These commands do not authorize inference or training.

## 1. Data and synthetic trajectories

Owner: __________

Scope: source membership, verified synthetic tasks, novelty, train mixtures and source-family weighting. Interfaces: `outputs/splits.json`, fixed agent/loss-heldout manifests, and `{id,item,steps:[{action,result}]}` trajectories from `scripts/build_trajectories.py`. Keep builder evidence separate from solver inputs. The eligible original-train pool has 911 sources.

Status: T005 rejected: 30/100 automatic passes; fixed 20 audit has eight clear errors and one ambiguous case. No scale-up or student use. Existing R3/R4 pools are not approved student mixtures. T024 accepted the fixed effect verifier and six literal templates: 50/50 valid tasks, 48 novel source-conditioned bindings, 20/20 independent semantic audits. T026 found 50/50 baseline successes, so simple-template expansion is deprioritized. Next three tickets: conditional broader error-grounded task design; conditional fixed baseline difficulty test; conditional source-balanced B2 mixture. T031 accepts 50/50 unchanged-action history projections and 20/20 independent semantic audits. All original histories are empty, so the construction tests one immediate antecedent only. T032 completed 47/50 successes (94%), with 97 actual calls, zero errors/timeouts and P95 latency of 15.719 s. All three failures stop after the correct chore read; the independent 21-case audit validates the tasks. The registered 90% gate deprioritizes this one-antecedent expansion; it is not a training mixture or evidence of history-binding causality. Conditional proposals need IDs and approval before execution.

Acceptance: valid schema and real replay, complete actual-call provenance, source isolation and semantic review. Keep every failure in the denominator. No hidden-state solver input or dropped targets. Tests: `test_completion_dataset.py`, `test_v13_teacher.py`, `test_v13_effect_pilot.py`, `test_v13_task_baseline.py`, `test_v13_history_projection.py`, `test_v13_history_baseline.py`. The accepted teacher CPU2 receipt is `outputs/v13-eng/t005-pilot-01/cpu2.json`. For a fresh approved prepared run, set `TEACHER_PREPARED_RUN` and use `scripts/v13_teacher.py cpu2 --root "$LIFEMATE_DATA_ROOT" --output "$TEACHER_PREPARED_RUN"` with the main CPU interpreter. Never rerun against an existing `cpu2.json`. Deliver pinned data, inclusion/exclusion manifests and verification reports to training.

## 2. Training and checkpoint exports

Owner: __________

Scope: targets, sampler, optimizer, duration, adapter placement and exports. Interfaces: prompt/completion JSONL, `src/lifemate/prompt_render.py`, `scripts/train_lora_cuda.py`, `scripts/multi_epoch_plan.py` and `scripts/multi_epoch_cuda.py`.

Status: retain checkpoint 200. T007 rejected checkpoint 307 (heldout delta −7.42, 95% CI [−11.87, −3.29]). T030 passed six finite T4x2 updates through 9,000 tokens but failed exact continuation of weights and optimizer; cause remains unresolved. T033 finds pre-restore repeatability failure: initial state, serialization and immediate restore match, but independent A/B gradients differ. No unique kernel cause is established. Its package inventory has the same three version conflicts as T030; actual imported-wheel identity remains unverified. T034 stops before arithmetic because the active torch root file fails its RECORD hash-or-size check; no component result exists. T035 localizes a stable initial-image change to CUDA dependency search priority; the entire root source difference is independently characterized. T036 is approved for CPU preparation of a narrowly pinned image/source contract plus mapped CUDA evidence, preserving the original RECORD mismatch. No numerical retry is approved yet. Next three tickets: T036 component diagnosis; T014 matched-render training; T027 isolated loss-reduction training.

T014/T027 local assembly 67605b41 and notebook bundle 352cc835 / 24c3fe66 are accepted on CPU; training and target transfer remain closed. Three frozen plans share the prospective E5 sequence_mean control, 307 groups and target order. All 4,900 E5/MMR rows match across both tokenizer environments. The strict observer preserves successful arithmetic and aborts on the first nonfinite value or AMP skip, with durable failure accounting. Checkpoints 0/307 do not provide arbitrary crash recovery. Exact evidence and hashes are in the tickets. T011 retains 2,450 original pairs; T015 prepares 3,069 pairs from 911 sources with 84,915 target tokens, without dropping rows. T028 CPU manifests 9107fa98 are accepted: 6,138 exact byte references and 384 reconstructed groups compare 619 new steps with 619 predefined gold repeats. Both arms have 3,069 slots; target-token totals are 84,915 and 83,274. The 619 new rows have accepted dual-tokenizer proof. Separate occurrence entrypoint 9cfe08d1 is accepted on CPU: original unique row/source IDs are validated before immutable token references expand into planner occurrences; independent artificial execution matches the direct reference in weights, optimizer, scaler and RNG. The inherited core and strict observer remain unchanged, with checkpoints 0/384. Actual 12,000-token numerical readiness, the target-transfer route and exact launch approval remain pending.

Acceptance: exact render/target boundaries, documented exposure, finite gradients, correct resume and immutable tensor hashes; LLM <5B and total inference <6B. Tests: `test_completion_*.py`, `test_prompt_render.py`, `test_v13_train_paired.py`, `test_v13_paired_notebook.py`, `test_v13_coverage_slots.py`, `test_v13_occurrence_training.py`; torch: `test_multi_epoch_cuda.py`, `test_v13_cuda_readiness.py`, `test_v13_continuation_diagnostic.py`, `test_strict_training_observer.py`, `test_v13_train_paired.py`, `test_v13_occurrence_training.py`. The opt-in API is `train_epochs(model, examples, plan, *, output, checkpoint_attempts, provenance, loss_reduction="sequence_mean", device, dtype, scaler, resume, stop_after)`; defaults follow code. Predetermine checkpoints: a journal ahead of its checkpoint fails closed. Old checkpoints without an explicit reduction identity are incompatible; do not silently migrate them. Deliver weights/adapter hashes and exact runtime flags to evaluation. Token loss alone cannot select a release.

## 3. Agent and controller

Owner: __________

Scope: context, retrieval, native protocol, parsing, observations, grounding and completion. Interfaces: `src/lifemate/native_agent.py` (`run_agent`), `src/lifemate/fewshot.py`, ToolEnv's `validate/call/get_tool_calls/get_state_hash`, and prediction/trace JSONL.

Status: T002 shared render accepted; MMR retained. T004 finite-set masking failed. T016 found no supported multi-field tuples in 130 aligned archival proposals, so no row-consistency model probe is approved. Next three tickets: proposed semantic binding design; conditional single-variable screen; conditional combination of kept components.

Acceptance: one ToolEnv per sample, every actual call submitted, complete XML/JSON parsing and context ≤16,384. No fabricated observations, hidden state or same-generation future-result grounding. Tests: `test_native_*.py`, `test_prompt_render.py`. Deliver full traces and input/model/code hashes. Archived audit scripts are not runtime dependencies.

## 4. ASR and audio

Owner: __________

Scope: audio I/O, speech checkpoint, transcription and downstream action accuracy. Interfaces: `src/lifemate/asr.py`, `scripts/submission_runtime.py`, transcript records and audio/source hashes.

Status: ASR2 retained; auxiliary context did not win. The agent-heldout panel is gold-only: 136 sources overlap ASR training and 13 overlap ASR loss selection. Next three tickets: proposed audio I/O parity audit; sourced ASR intervention if justified; A30 audio timing within release.

Acceptance: deterministic input handling, complete I/O timing, no train/selection leakage and paired action-score evaluation. WER alone cannot promote a model. Tests: `test_asr_eval_cpu.py`, `test_submission_runtime.py`; torch: `test_asr_request.py`. Deliver aligned transcript provenance and latency fields. No gold transcripts at submission or ASR tuning on public/dev-B/validation.

## 5. Evaluation and experiment review

Owner: __________

Scope: panels, official proxy, paired bootstrap, error groups and decisions. Interfaces: `scripts/v13_evaluate.py`, frozen manifests, prediction/trace/run triples and ticket look counts. Keep train-100 diagnostics, heldout-150 gold and dev-A-152 audio separate.

Status: T003 reproduces archived scores. Next three tickets: T036 component review; T014/T027 paired training review after approval; proposed full development/Kaggle audio confirmation. Record each development look before reading outcomes.

Acceptance: complete unique cohorts, failed sources scored zero, 10,000 source-paired bootstrap draws with seed 13001, and error/empty/timeout/P95 reports. A kept big bet needs ≥5 points with a positive lower 95% CI and its registered follow-up; teacher yield or train fit cannot promote BEST. Test: `test_v13_evaluate.py`. Record exact CLI arguments from `scripts/v13_evaluate.py --help` in the ticket. Deliver a decided ticket and artifact hashes to release.

## 6. Release, packaging and latency

Owner: __________

Scope: BEST, offline notebook/Docker, public-634 generation and device latency. Interfaces: `research/lifemate/BEST.json`, `outputs/release/`, `scripts/make_submission.py`, `scripts/validate_submission.py` and `scripts/submission_entrypoint.py`. This stream owns release selection after evaluation approval.

Status: baseline retained; no v13 promotion or A30 measurement. Next three tickets: proposed kept-component package; A30/parameter/offline audit; private 634-row generation.

Acceptance: source/weight pins, allowed licences and cutoff, LLM <5B/total <6B, actual-call accounting, ≤30 seconds per sample including I/O, 634 valid rows and reproducible offline installation. Tests: `test_submission_*.py`, `test_validate_submission.py`, plus the package's CPU2/preflight4. T4 latency is not A30 evidence. Keep Kaggle private; the user shares with **Zalo AI Challenge 2026** and handles portal submission. Keep account/Mac locks and the 60 GiB disk floor.

Before Phase4 completion, assign designed/approved IDs to proposed backlog items, update statuses from **v13-LOCKED**, obtain ENG review, and refresh the T020 committed text snapshots of the specification, source ledger, decisions and ticket index. Its accepted baseline snapshot is historical; the live bus is Git-ignored. Verify setup and private artifact access so work can proceed without Codex or another person's mutable notebook.
