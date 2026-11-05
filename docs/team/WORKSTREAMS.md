# LifeMate v13 workstreams — DRAFT interfaces

This is an interface draft for Phase4, not the final locked plan. Owner fields are intentionally blank for the user. The authoritative choices and decisions are in outputs/handoff/v13/PIPELINE-SPEC.md and DECISIONS.md. The current inference control is main checkpoint200 + MMR + ASR2. No v13 candidate has passed promotion; A30 latency is unverified.

All work starts from a ticket in outputs/handoff/v13/tickets/. A ticket fixes one change, evidence, data, control, metric and acceptance criteria before execution. Teams can prepare proposed work independently; only approved model tickets run. Publish small immutable manifests and receipts, never overwrite another stream's outputs. Use a new output directory per run, source hashes at every boundary, and atomic bus updates under outputs/handoff/v13/.lockdir.

Run commands from the integrated repository root with its pinned `.venv-full` and `LIFEMATE_DATA_ROOT` set to the local dataset root. For `tests/torch_checks`, set `TORCH_PYTHON` to a separately pinned CPU torch environment. The verified environment uses torch 2.9.0, peft 0.18.1, transformers 5.22.1, numpy 2.4.6, scipy 1.17.1, safetensors 0.8.0 and accelerate 1.15.0; this is not CUDA training validation. Each command below is a CPU contract check, not authorization for inference or training. Full-suite code-commit gate: `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests`, with the data variable set, followed by Ruff. Frozen run receipts are immutable; use a fresh directory for a new preparation.

## 1. Data and synthetic trajectories
Owner: __________

Scope: source membership, real ToolEnv replay, synthetic requests, independent verification, novelty, train mixtures and source-family weighting. Interfaces: outputs/splits.json; fixed agent150 and loss54 manifests; trajectory records {id,item,steps:[{action,result}]} from scripts/build_trajectories.py; teacher artifacts and recipe from T005. There are911eligible original-train sources after excluding the union of both heldouts. Keep raw builder evidence separate from solver input.

Status: T005 teacher pilot is running with 100 fixed attempts across 50 environments; R3/R4 pools exist but are not approved as a new student mixture. Next 3 tickets: T005 pilot; proposed verified scale-up after pilot; proposed source-balanced B2 mixture after scale-up. These later tickets need IDs/design approval before execution.

Acceptance: every accepted trajectory has complete actual-call/result provenance, valid schema and replay, source isolation, and the required semantic review. No hidden-state solver inputs, missing failure slots or silently dropped long examples. Run `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p 'test_completion_dataset.py'` and the same command with `-p 'test_v13_teacher.py'`. On a fresh prepared pilot, the real-environment contract is `PYTHONPATH=src:scripts .venv-full/bin/python scripts/v13_teacher.py cpu2 --root "$LIFEMATE_DATA_ROOT" --output <fresh-prepared-pilot-directory>`. Hand training the pinned dataset, inclusion/exclusion manifest, verification report and complete assistant targets.

## 2. Training and checkpoint exports
Owner: __________

Scope: optimizer, sampler, target masks, duration, adapter placement, export/merge and tensor provenance. Interfaces: rendered prompt/completion JSONL; src/lifemate/prompt_render.py; scripts/train_lora_cuda.py, scripts/multi_epoch_plan.py and the opt-in scripts/multi_epoch_cuda.py train_epochs API; training run/progress/checkpoint manifests; exported model metadata and hashes. Preserve inference template, demos, stop tokens and full target boundaries. The opt-in API is `train_epochs(model, examples, plan, *, output, checkpoint_attempts, provenance, device, dtype, scaler, resume, stop_after)`; defaults and optionality follow the code. Predetermine checkpoint attempts; a journal ahead of its latest checkpoint fails closed, so arbitrary crash recovery is not supported.

Status: T001 train-rollout score is 50.2381; selected 200 optimized 1600/2450 pairs, 751/803 sources, 239 complete gold trajectories (T006). T007 exact paired CUDA package was approved and is running privately on acc8. T009 confirms all911eligible gold sources/2891pairs fit the current context with E5/MMR; training memory is unmeasured. T008 found 6 semantic errors and 4 plausible equivalent plans among 10 complete-exposure failures; official scores remain unchanged. T010 CPU multi-epoch planning and T011 paired E5/MMR artifacts are accepted; T012 corrected CPU optimizer/scaler/RNG continuation and exposure journal core is accepted; actual CUDA readiness remains open. T015 complete-gold artifacts accepted:3069pairs/911sources,2891completegold plus178unchangedASR,84915targets; no training authority. Next 3 tickets: T007 checkpoint test; T014 matched-render training (designed, route/readiness pending); proposed coverage intervention after review. Token loss and canonical-call score do not directly establish semantic competence.

Acceptance: byte/token parity, no target truncation, documented exposure, finite gradients and correct optimizer resume; model <5B and total inference <6B. Run `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p 'test_completion_*.py'` and the same command with `-p 'test_prompt_render.py'`. The opt-in CUDA core has a separate synthetic CPU check: `PYTHONPATH=src:scripts "$TORCH_PYTHON" -m unittest discover -s tests/torch_checks -p 'test_multi_epoch_cuda.py'` in the pinned torch environment. Before code commits run the full suite and Ruff. Hand evaluation immutable weights/adapter hashes plus exact runtime flags, never just a checkpoint name.

## 3. Agent and controller
Owner: __________

Scope: context/history, retrieval, native protocol, action parsing, observation flow, grounding, ask/finish and real call accounting. Interfaces: src/lifemate/native_agent.py run_agent; src/lifemate/fewshot.py; ToolEnv validate/call/get_tool_calls/get_state_hash; prediction and trace JSONL. Any inference-visible change gets its own ticket; a combination follows decisions on its parts.

Status: T002shared render accepted; existing MMR retained. T004narrow ID/enum policy rejected:2gold false exclusions and0aligned wrong values removed. Next3tickets: proposed observation-row binding design; proposed single-variable screen if its evidence gate passes; proposed kept-component combination. T016 archival row-consistency audit found no supported multi-field tuples in130aligned proposals; no model probe approved. No implementation of the rejected finite-set mask.

Acceptance: one ToolEnv/sample, every actual call submitted, no fabricated observations, no hidden state, no same-batch future-result grounding, complete XML/JSON parsing and <=16384 context. Run `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p 'test_native_*.py'` and the same command with `-p 'test_prompt_render.py'`. T004's archived audit code is a research artifact, not a runtime dependency. Hand evaluation full traces, input/model/code hashes and the one-variable delta.

## 4. ASR and audio
Owner: __________

Scope: audio loading/resampling, pinned speech checkpoint, streaming/cache behavior and transcription accuracy tied to agent actions. Interfaces: src/lifemate/asr.py and scripts/submission_runtime.py; request/history transcript records; exact audio/source hashes. Use the agent's frozen downstream configuration for any speech comparison.

Status: ASR2 retained; auxiliary context did not win. Agent-heldout150 is gold-only:136sources overlap ASR training and13ASR loss selection. Next3tickets: proposed audio I/O parity audit; proposed sourced ASR intervention only if new evidence warrants it; proposed independent A30audio timing as part of release. No ASR tuning on public, dev-B or validation.

Acceptance: no gold transcript at submission, deterministic input handling, complete timing including I/O, no train/selection leakage and a paired action-score gate. Run `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p 'test_asr_eval_cpu.py'`, the same command with `-p 'test_submission_runtime.py'`, and `PYTHONPATH=src:scripts "$TORCH_PYTHON" -m unittest discover -s tests/torch_checks -p 'test_asr_request.py'` in the pinned torch environment. Hand evaluation aligned transcript/audio provenance and latency fields; WER alone cannot promote a checkpoint.

## 5. Evaluation and experiment review
Owner: __________

Scope: fixed panels, scoring, paired bootstrap by source, error groups, causal scope and decision registration. Interfaces: scripts/v13_evaluate.py; frozen panel manifest; paired prediction/trace/run triples; per-ticket evaluation registry. Keep train100diagnostic, heldout150gold and dev-A152audio results separate.

Status: T003reproduces archived scores exactly; T001andT004decided. Next3tickets: T007paired checkpoint evaluation; proposed T005semantic/yield review; proposed full dev/Kaggleaudio combination confirmation. Every new dev-A look is recorded before reading the result.

Acceptance: no missing/duplicate sources, failures remain zero, deterministic source-paired 10000-bootstrap seed 13001, primary official proxy and secondary error/empty/timeout/P95 reports. A kept big bet needs >=5 points and CI lower >0 plus its registered follow-up; no promotion from training fit or teacher yield. Run `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p 'test_v13_evaluate.py'`; inspect `PYTHONPATH=src:scripts .venv-full/bin/python scripts/v13_evaluate.py --help` and copy exact comparison commands into the ticket. Hand release an explicit decided ticket and hashes, not a recommendation without evidence.

## 6. Release, packaging and latency
Owner: __________

Scope: BEST promotion, offline notebook/Docker, public634generation, manifests and measured device latency. Interfaces: research/lifemate/BEST.json; outputs/release/; scripts/make_submission.py, validate_submission.py and submission_entrypoint.py. Only this stream writes release selections after the evaluation decision.

Status: baseline BEST retained; no v13promotion; no A30measurement. Next3tickets: proposed kept-component package; proposed A30latency/parameter/offline audit; proposed private634submission generation. Portal submission and sharing remain user actions; all Kaggle notebooks/datasets stay private and the user shares them with Zalo AI Challenge2026.

Acceptance: intact weights/code/data pins, LLM <5B/total <6B, allowed pre-cutoff licences, one ToolEnv and actual calls, 30s/sample including I/O, valid 634 rows and reproducible offline install. Label A30 unverified until tested; T4 times are not A30 proof. Run `PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests -p 'test_submission_*.py'` and the same command with `-p 'test_validate_submission.py'`, plus the pinned CPU2/preflight4 checks. One GPU job/account with claim lock; one Mac model job; stop new Mac work below 60GiB and preserve protected artifacts.

Before Phase4finalization, replace proposed backlog labels with approved/designed ticket IDs, update final statuses from PIPELINE-SPEC v13-LOCKED, and have ENG review exact commands/interfaces. Publish committed text snapshots of the locked pipeline, source ledger, decisions and ticket index with repository-relative artifact references; the live outputs/handoff/v13 bus is local and Git-ignored. No workstream requires another person's mutable notebook or Codex memory.
