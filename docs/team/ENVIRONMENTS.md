# LifeMate v13 development environments — DRAFT

Run from the integrated `codex/lifemate-autopilot` checkout. The observed Mac environments use Python 3.11.17 on Apple Silicon. T018 recreated the pinned dependencies in three fresh isolated environments on this same Mac. A fresh-machine OS installation, Linux setup and CUDA runtime have **not** been verified. Do not recreate an environment that a running job uses.

## Main CPU contracts

The accepted T018 fresh-environment receipt reports 955 tests, with 7 torch checks skipped. `requirements/mac-audio-tested.txt` matches the observed MLX, Transformers, NumPy and SciPy versions. It contains Apple-specific packages; it is not a Linux or CUDA requirements file.

For a fresh Apple Silicon checkout:

```sh
python3.11 -m venv .venv-full
.venv-full/bin/python -m pip install -r requirements/mac-audio-tested.txt
.venv-full/bin/python -m pip install -e .
export LIFEMATE_DATA_ROOT='../train+public_test'
PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests
```

Use the actual local dataset location. It must contain the official train catalog and runtime. Missing-data skips do not count as the full-data gate. Data, weights, predictions and credentials stay outside Git; do not recreate the frozen split.

## Separate CPU torch contracts

T018 reproduced all 30 accepted CPU torch checks in a fresh isolated environment. It adds these observed versions to the same Mac dependencies: torch 2.9.0, peft 0.18.1, accelerate 1.15.0, mpmath 1.3.0, networkx 3.6.1, psutil 7.2.2 and sympy 1.14.0. The shared base includes transformers 5.22.1, numpy 2.4.6, scipy 1.17.1 and safetensors 0.8.0.

For a separate fresh environment:

```sh
python3.11 -m venv .venv-cpu-torch
.venv-cpu-torch/bin/python -m pip install -r requirements/mac-audio-tested.txt
.venv-cpu-torch/bin/python -m pip install torch==2.9.0 peft==0.18.1 accelerate==1.15.0 mpmath==1.3.0 networkx==3.6.1 psutil==7.2.2 sympy==1.14.0
.venv-cpu-torch/bin/python -m pip install -e .
export TORCH_PYTHON='.venv-cpu-torch/bin/python'
PYTHONPATH=src:scripts "$TORCH_PYTHON" -m unittest discover -s tests/torch_checks
```

These synthetic CPU checks do not establish full-model CUDA memory, gradient stability or A30 latency. No model download is needed for them.

## Lint and GPU execution

Ruff 0.17.3 was observed in the separate lint environment; `.venv-full` does not contain Ruff. A fresh lint environment can use `python3.11 -m venv .venv-lint`, then `.venv-lint/bin/python -m pip install ruff==0.17.3`. Run repository-wide `.venv-lint/bin/ruff check .` and `.venv-lint/bin/ruff format --check <changed-python-files>` before code commits. Whole-repository formatting currently reports two inherited exceptions: `scripts/p11_mmr_quota.py` and `tests/test_p11_mmr_quota.py` (660 other files pass). Their source pins are retained; reformatting them needs a separate reviewed change. Do not describe the whole-repository formatting gate as passing.

Kaggle uses the exact notebook, wheels, source, model and configuration hashes approved in its own ticket. The broad `.[cuda]` dependency ranges are not a substitute. T007 is an inference comparison; the T012 CPU core does not validate a CUDA training recipe. T025 failed the tokenizer sequence contract before model load; the subsequent T030 probe tested the historical NF4 base, FP16 compute and FP32 adapter recipe. T029 reproduced a tokenizer contract difference: 17 special IDs reported locally versus 9 in the pinned GPU package, while the raw artifacts declare 21. T029 accepted canonical exclusion of all 21 artifact-declared special IDs. T030 uses that corrected pool with unchanged seed, model and runtime: all six actual token arrays happen to be identical to T025, while generator metadata and pool hashes change. Exact manifest e301bdd0 / notebook 652f0e3d completed nine stages on T4x2: six finite updates passed with no AMP skip or frozen-tensor change, but sequence_mean continuation failed exact weight/optimizer equality. Full readiness is rejected; token_mean continuation was not attempted. T033 completes the unchanged-recipe A/B/C diagnostic: all initial states, nine serialization boundaries and immediate restore match exactly, while gradients differ before restore. This localizes repeated-computation variation or untracked state, without identifying a kernel. Independent terminal review verifies 13 compact files and six finite updates. Both T030 and T033 report normalized NumPy, packaging and MarkupSafe inventory versions different from their passed metadata guards; actual imported-module/wheel origins were not recorded. T034 exact bundle 34dfc8df / notebook 92f10d2b terminates before any component arithmetic. All 73 selected metadata versions match, but the active torch root file fails its combined RECORD hash/size check. Five terminal files are independently verified; exact failed values and later module bindings are absent. This is an environment-evidence failure, not an SDPA outcome. Its audit correctly permits the NumPy extension internal version 3.1 (S58). T035 verifies that the discrepancy exists before installation and remains stable through import: actual root f30968f8 / 107,872 bytes versus original RECORD 0387d8b8 / 107,845 bytes. The original digest exactly matches official PyTorch v2.11.0. A single source change prioritizes the compiled CUDA-major library directory; it may affect library selection. Ten module origins and 11 mapped Torch libraries are recorded; the nine non-root modules have matching expected-version RECORD candidates. This does not authenticate all native CUDA dependencies or identify the patch author. T036 terminates before arithmetic: its version guard confuses MarkupSafe raw dictionary absence with a conflicting version. The active 13,354-byte source exactly matches official 3.0.4, which supplies the deprecated attribute dynamically from distribution metadata (S62). Nine compact files, ten module origins and eleven Torch libraries are verified; no native CUDA observer or numerical route ran. T037 accepts the MarkupSafe contract but stops before arithmetic at a real native RECORD collision: the mapped libcudnn.so.9 matches required cu12 9.27.0.42 (4c3ccb55 / 133,336 bytes) and conflicts with required cu13 9.19.0.56 (94f44e2e / 129,240 bytes). Ten terminal files and the partial thirteen-map observation are verified; later native mappings are unknown. NVIDIA permits only one CUDA toolkit variant of cuDNN 9 (S64). T038 CPU observer is accepted after 15 focused checks, two artificial collision cases and four package layouts; no old-stack remote run was needed. Unknown old mappings remain unknown. T039 metadata review accepts 65 hash-pinned wheel metadata records, all 37 original direct pins and the complete target dependency graph, with no CUDA12 distribution (2.61 GiB planned wheels). Its explicit child-loader policy and one exact upstream setuptools startup hook are accepted for CPU implementation (S65–S73). The unchanged component and actual native isolation still need exact-package review and measured origins. No external launch, full-model execution or training readiness is approved. T026 completed 50/50 synthetic tasks with the unchanged Mac model from its approved immutable source snapshot; simple-template expansion is deprioritized. These are diagnostics, not accepted training or inference changes. T020 already provides the portable retained-baseline manifest in `docs/team/baseline-runtime.json` and `BASELINE-RUNTIME.md`. Final candidate GPU setup still requires its own evidence.

Before Phase4 completion, verify final GPU setup and private artifact access, document a Linux CPU route if needed by the team, refresh the T020 committed metadata export and README/COLLABORATION entry points. The accepted T020 export is a historical snapshot, not a live replica or permission to roll back the shared bus; current decisions come from the v13 specification and tickets. This document does not approve model execution or transfer of training targets.

T018 evidence: `outputs/v13-eng/t018-setup-01/report.json` and independent `outputs/v13-arch/t018-review-02/report.json`. All three `pip check` runs pass. The initial snapshot under shared `outputs/` broke a path-confinement test assumption; use the conventional checkout root in the commands above. Two observer-wrapper invocation errors were preserved and corrected. The final check binds 419 source/test files and 370 imported modules; source and dependency versions are unchanged. Editable installation regenerated three declared egg-info metadata files.

Later source revisions reused these environments: T022 passed 36 CPU torch checks and 962 main tests (7 skips); T024 passed 972 main tests (7 skips), 10 focused artificial checks and Ruff. Those are updated-source receipts, not a repeat of the T018 fresh-install experiment.

T030 source checks passed 988 main tests (7 skips), 42 CPU torch checks and Ruff. T014/T027 locally compared all 4,900 E5/MMR rows under Transformers 5.22.1 and pinned 5.13.0: complete token/render journals are identical. These source/tokenizer checks do not establish CUDA readiness or authorize target transfer.

The subsequent strict-observer revision retains 988 main tests (7 skips), adds six focused checks and passes 48 CPU torch checks plus Ruff. Independent review compares both reductions with the unchanged core across 307 artificial groups, then checks eight late failures. CPU acceptance does not replace the pending full-model CUDA probe.

The complete T014/T027 local entrypoint assembly 67605b41 passed 996 main tests (7 skips), 51 CPU torch checks and Ruff. ARCH independently verified 60 source/receipt/member pins, unchanged plans/data and artificial-loader integration through the real strict observer. No foundation weights were loaded. Its CLI shape is `python scripts/v13_train_paired.py --bundle BUNDLE --manifest-sha SHA --arm ARM --model PINNED_MODEL --output NEW_OUTPUT --approval EXTERNAL_APPROVAL`, executed from the approved immutable bundle. The included approval template refuses execution. The final local notebook outer 352cc835 / notebook 24c3fe66 is accepted after 39 independent pins, seven artificial tests and 24 gate refusals before mutation. It binds the unchanged inner assembly and requires a separately approved mounted foundation. CUDA continuation correctness and the original-TRAIN-target route remain unresolved.

T032 exact plan63ed9941 uses the unchanged T026 Mac model, runtime, MMR and scorer. Its checked adapter translates one frozen user/text antecedent into the raw user/audio_text field expected by make_input; the internal history and rendered message are verified unchanged. Independent review covers all 50 actual MLX tokenizer/MMR prompts (maximum 8,688 tokens, no same-source demo), 200 input-mutation refusals and six controller/watchdog checks. The fixed 50-case Mac run completed 47/50 successes, with 97 actual calls, zero errors/timeouts and P95 latency of 15.719 s. Independent 21-case semantic review supports the registered decision to deprioritize this narrow expansion.
