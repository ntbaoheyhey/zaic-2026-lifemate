# LifeMate v13 workstreams — DRAFT

Owners are intentionally blank. Current control: main checkpoint 200 + MMR + ASR2. No v13 candidate has passed promotion; A30 latency is unverified. Decisions and evidence currently live in `outputs/handoff/v13/PIPELINE-SPEC.md`, `DECISIONS.md` and `tickets/`. Phase4 is not complete.

Each ticket fixes one change, sources, control, dataset, metric and acceptance criteria before execution. Only approved model tickets run. Use immutable run directories, source hashes and atomic updates under `outputs/handoff/v13/.lockdir`. Share manifests and receipts across streams; never overwrite another stream's artifacts.

Follow [environment setup](ENVIRONMENTS.md). Commands run from the integrated repository root with `LIFEMATE_DATA_ROOT` set. The common CPU command is `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p '<pattern>'`. Substitute each pattern below. Torch checks use `PYTHONPATH=src:scripts "$TORCH_PYTHON" -m unittest discover -s tests/torch_checks -p '<pattern>'`. Before code commits, run the full main suite without `-p`, applicable torch checks and Ruff. These commands do not authorize inference or training.

## 1. Data and synthetic trajectories

Owner: __________

Scope: source membership, verified synthetic tasks, novelty, train mixtures and source-family weighting. Interfaces: `outputs/splits.json`, fixed agent/loss-heldout manifests, and `{id,item,steps:[{action,result}]}` trajectories from `scripts/build_trajectories.py`. Keep builder evidence separate from solver inputs. The eligible original-train pool has 911 sources.

Status: T005 teacher pilot rejected: 30/100 automatic passes and eight clear errors in the fixed 20-case audit; no scale-up or student use. R3/R4 mixtures remain unapproved. T024 accepts 50 verified literal tasks, but T026 baseline succeeds on all 50, so expansion is deprioritized. T031 accepts 50 single-antecedent history projections; T032 succeeds on 47/50 (94%), exceeding the registered 90% difficulty gate. The three failures stop after the correct read. This narrow family is also deprioritized. Next three tickets: conditional error-grounded task design; fixed baseline difficulty test; source-balanced B2 mixture. Assign IDs and obtain approval before execution.

Acceptance: valid schema and real replay, complete actual-call provenance, source isolation and semantic review. Keep every failure in the denominator. No hidden-state solver input or dropped targets. Tests: `test_completion_dataset.py`, `test_v13_teacher.py`, `test_v13_effect_pilot.py`, `test_v13_task_baseline.py`, `test_v13_history_projection.py`, `test_v13_history_baseline.py`. The accepted teacher CPU2 receipt is `outputs/v13-eng/t005-pilot-01/cpu2.json`. For a fresh approved prepared run, set `TEACHER_PREPARED_RUN` and use `scripts/v13_teacher.py cpu2 --root "$LIFEMATE_DATA_ROOT" --output "$TEACHER_PREPARED_RUN"` with the main CPU interpreter. Never rerun against an existing `cpu2.json`. Deliver pinned data, inclusion/exclusion manifests and verification reports to training.

## 2. Training and checkpoint exports

Owner: __________

Scope: targets, sampler, optimizer, duration, adapter placement and exports. Interfaces: prompt/completion JSONL, `src/lifemate/prompt_render.py`, `scripts/train_lora_cuda.py`, `scripts/multi_epoch_plan.py` and `scripts/multi_epoch_cuda.py`.

Status: retain checkpoint 200; T007 checkpoint 307 loses 7.42 heldout points. T030 finite updates pass through 9,000 tokens, but exact continuation fails. T033 localizes divergence before restore; it does not identify a kernel. T035 characterizes an initial-image Torch source change. T036 stops before arithmetic on a MarkupSafe version-contract error. Official source confirms its dynamic version API. T037 stops before arithmetic: cuDNN CUDA12/13 RECORDs claim the same native file with different bytes. NVIDIA disallows their coexistence. T038 complete observer is accepted on CPU. T039 isolated CUDA13 component stops before arithmetic on13 dynamic-module identity checks; accepted metadata/native files and final rechecks do not establish full readiness. T040 stops at startup path validation before imports and arithmetic. T041 exact package and collector are approved for one private component run after correcting the reproduced same-byte-symlink false refusal and preserving complete path/loader/source evidence. Full-model execution and training await separate verification. T041 validates the actual startup symlink, then stops on39additional no-origin objects. T042 adds finite source/parent contracts for those objects through CPU-only preparation. Its revision02 uses an explicit parent-registry table and observed direct membership, including the source-confirmed compiled_autograd alias. Exact CPU01 manifest85ff99b5 passes58pins,59focused tests,1166full-data tests with7expected skips,CPU2 and four actual layouts. T042 executes all six component routes with default gradient variation and exact strict repeats, then fails final provenance on25Triton submodules. T043 binds their finite source-defined parent tree. Its exact CPU01 and ten-file collector are approved for one private T4x2 component run after64pins,69focused tests,CPU2,four layouts and66collector branches. T043 now passes independent terminal review of all 14 checks. Six component routes show default gradient variation and exact strict repeats. T044 exact CPU03 and its 18-file collector passed independent review and launched on acc8 at 15:53 VN. The original sixteen-member numerical bundle runs on the accepted 65-package runtime. Review passed 74 CPU tests, 12 integration tests and all 493 selectors covering 58 checkpoint paths. Actual A0 comparison excludes only the deterministic mode flag. T044 terminal review stops at generated cuda_utils provenance before numerical routes. T045 prepares source-bound generated-extension evidence, and T046 corrects the documented derived Inductor policy comparison. The next three tickets are T045, T046 and their separately reviewed combination. Full-model continuation then gates T014/T027 training and T028 longer-context readiness.

T014/T027 accepted CPU assembly 67605b41 and notebook 352cc835 / 24c3fe66 share the prospective E5 sequence_mean control, 307 groups and target order. All 4,900 E5/MMR rows have dual-tokenizer parity. The strict observer stops on nonfinite values or AMP skips; checkpoints 0/307 do not support arbitrary crash recovery. T028 accepted CPU occurrence entrypoint 9cfe08d1 compares 619 new steps with 619 fixed gold repeats: both arms have 3,069 slots and 384 groups; token counts differ. See the tickets for exact hashes and evidence. TRAIN-only targets on private Kaggle are now user-authorized (shared receipt 09:42:19); full numerical readiness and exact launch approval remain open; T028 additionally requires 12,000-token readiness.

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

Status: T003 reproduces archived scores. The next three tickets cover T044 paired full-model review, T014/T027 paired training review after approval, and full development/Kaggle audio confirmation. Record each development look before reading outcomes.

Acceptance: complete unique cohorts, failed sources scored zero, 10,000 source-paired bootstrap draws with seed 13001, and error/empty/timeout/P95 reports. A kept big bet needs ≥5 points with a positive lower 95% CI and its registered follow-up; teacher yield or train fit cannot promote BEST. Test: `test_v13_evaluate.py`. Record exact CLI arguments from `scripts/v13_evaluate.py --help` in the ticket. Deliver a decided ticket and artifact hashes to release.

## 6. Release, packaging and latency

Owner: __________

Scope: BEST, offline notebook/Docker, public-634 generation and device latency. Interfaces: `research/lifemate/BEST.json`, `outputs/release/`, `scripts/make_submission.py`, `scripts/validate_submission.py` and `scripts/submission_entrypoint.py`. This stream owns release selection after evaluation approval.

Status: baseline retained; no v13 promotion or A30 measurement. Next three tickets: proposed kept-component package; A30/parameter/offline audit; private 634-row generation.

Acceptance: source/weight pins, allowed licences and cutoff, LLM <5B/total <6B, actual-call accounting, ≤30 seconds per sample including I/O, 634 valid rows and reproducible offline installation. Tests: `test_submission_*.py`, `test_validate_submission.py`, plus the package's CPU2/preflight4. T4 latency is not A30 evidence. Keep Kaggle private and automatically grant **Zalo AI Challenge 2026** group5572999 Editor access to each notebook and dataset through the API/SDK, verifying IAM and private metadata readback. Follow `kaggle/ZAIC-SHARING.md`; the user handles portal submission. Keep account/Mac locks and the 60 GiB disk floor.

Before Phase4 completion, assign designed/approved IDs to proposed backlog items, update statuses from **v13-LOCKED**, obtain ENG review, and refresh the T020 committed text snapshots of the specification, source ledger, decisions and ticket index. Its accepted baseline snapshot is historical; the live bus is Git-ignored. Verify setup and private artifact access so work can proceed without Codex or another person's mutable notebook.
