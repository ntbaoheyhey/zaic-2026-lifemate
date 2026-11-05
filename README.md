# Zalo AI Challenge 2026 — LifeMate

Vietnamese speech → language model → actual ToolEnv calls. Start with the [team guide](docs/COLLABORATION.md), [six workstreams](docs/team/WORKSTREAMS.md) and [environment setup](docs/team/ENVIRONMENTS.md). The integration branch is `codex/lifemate-autopilot`; create a separate branch and open a PR into it.

## Current baseline

As of 6 November 2026, BEST retains **main checkpoint 200 + MMR retrieval + ASR2 checkpoint 792**. Kaggle T4×2/FP16 audio dev-A152 scores **30.557644**, with 2 timeouts and P95 27.748 seconds. Historical retention versus E5 was +3.152673 points, 95% CI [−1.205253, 7.747598]. The user reported public 29.68; public scores never select changes.

**v13 is not locked.** Checkpoint 307 regressed and the fixed teacher pilot failed its gates. The shared renderer, evaluation harness, complete-gold artifact preparation and CPU training infrastructure are accepted, but they do not establish a quality gain. T014 matched-render training remains unapproved. Docker-03 passed structural CPU checks only; GPU container inference and A30 latency remain unverified.

Use the [baseline runtime guide](docs/team/BASELINE-RUNTIME.md) and its [machine-readable manifest](docs/team/baseline-runtime.json) for exact source, model, configuration and dependency identities. These describe retained evidence, not permission to run a new experiment. [PIPELINE-03](notebooks/pipeline-03/README.md) records the existing private 634-row generation.

## Code map

| Component | Entry points |
|---|---|
| ASR | `src/lifemate/asr.py`, `scripts/asr_cuda_eval.py` |
| Agent and shared rendering | `src/lifemate/native_agent.py`, `src/lifemate/prompt_render.py` |
| Runtime and watchdog | `scripts/submission_runtime.py`, `scripts/submission_entrypoint.py` |
| Evaluation | `scripts/v13_evaluate.py`, `src/lifemate/evaluate.py` |
| Training plan and continuation | `scripts/multi_epoch_plan.py`, `scripts/multi_epoch_cuda.py` |
| Tests and dependencies | `tests/`, `tests/torch_checks/`, `requirements/` |

## Development and evidence

Follow the exact [CPU environment recipes](docs/team/ENVIRONMENTS.md). Set `LIFEMATE_DATA_ROOT` to your authorized competition kit. A run without the kit skips data-dependent tests and is not the full gate. Before code commits, run the full unittest suite with the data root, applicable torch contracts, Ruff lint and formatting for changed files. The environment guide documents two retained source-pinned formatting exceptions.

ARCH owns research, design and decisions; ENG owns implementation, execution, BEST and release. Read [v13](research/lifemate/codex-v13.md), [ENG state](research/lifemate/ENG-NOW.md) and the [committed evidence snapshot](docs/team/evidence/v13-20261106-01/manifest.json). The live ticket bus is ignored by Git; snapshots record their exact freshness and do not replace current approval. The older v8/P/R documents are historical.

- Keep source membership fixed: 911 eligible original-train sources remain after both heldout exclusions. Use pinned manifests; do not recreate splits or use dev-B, validation or public for selection.
- Execute only approved tickets. Mac model screens need the single model lock; Kaggle confirmations need the account claim lock and one GPU job per account. Shared-account coordination across machines is mandatory.
- Keep notebooks and datasets private. The user grants access and shares with **Zalo AI Challenge 2026**, then handles portal submission.
- Keep data, audio, weights, predictions, tokens and operational state out of Git. TRAIN-target upload policy remains unresolved under T014; no upload exception is implied.
- Inference stays offline, with one ToolEnv per sample and every actual call submitted. LLM <5B, total models <6B, context ≤16,384 and end-to-end watchdog 30 seconds. A30 evidence cannot be inferred from T4.

See [CONTRIBUTING](CONTRIBUTING.md) and the [submission format](docs/submission-format.md). Do not merge `main`, force-push, spend money or submit through the portal from an agent session.
