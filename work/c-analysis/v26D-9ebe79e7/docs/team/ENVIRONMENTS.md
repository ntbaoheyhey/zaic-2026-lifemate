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

Kaggle uses the exact notebook, wheels, source, model and configuration hashes approved in its ticket. Broad `.[cuda]` dependency ranges are not a substitute. T007 validates an inference comparison; T012 validates only the CPU trainer core. T020's portable retained-baseline manifest is in `docs/team/baseline-runtime.json` and `BASELINE-RUNTIME.md`.

Full-model training awaits runtime verification. T039 ended before arithmetic with13 dynamic module origin refusals. Both active boundaries verify65 metadata bindings,803 ordinary modules,33 native wheel files and2 drivers. Its65-wheel closure retains37 direct pins. T040 CPU02 and its six-file collector passed independent preparation review. The run then stopped at startup path validation, before public runtime imports and arithmetic. Independent review verifies20 compact files,65 metadata bindings,14 ordinary module bindings and144 final rechecks. Actual startup source bytes and resolved path/loader attributes were omitted. A pinned-source local fixture reproduces a false refusal for a same-byte symlink. T041 exact package and collector are approved for one private T4x2 component run. The correction binds lexical/canonical path identity, complete raw observations and late alias/target rechecks. Independent terminal review verifies the startup correction on the actual symlink. T041 stops before arithmetic on39additional no-origin Torch objects. The existing13dynamic contracts,803ordinary modules,35native mappings and1942final rechecks pass. T042 CPU-only preparation covers38finite native-export chains andtheVF wrapper using exact source and class/parent identity. Its package and collector require independent review. Full-model execution and training require separate evidence-based decisions.

| Prior boundary | Verified result | Consequence |
|---|---|---|
| T025 / T029 | The tokenizer contract stopped T025 before model load. Raw artifacts declare 21 special IDs; local/pinned runtime reported 17/9. T029 accepts the artifact-defined union; all six generated token arrays happen to remain unchanged. | Use the canonical artifact contract; no tokenizer-based numerical comparison is claimed. |
| T030 | Historical NF4 base, FP16 compute and FP32 adapter recipe passes six finite updates through 9,000 tokens on T4x2, with no AMP skip or frozen mutation. Exact sequence-mean weight/optimizer continuation fails; token-mean continuation was unattempted. | Full readiness rejected. |
| T033 | Unchanged A/B/C diagnostic completes six finite updates. Initial state, nine serialization boundaries and immediate restore match, but gradients diverge before restore. | Repeated computation or untracked state remains unresolved; no unique kernel cause. T030/T033 full inventories conflict with passed metadata guards for three packages; imported-wheel origins were not captured. |
| T034 / T035 | T034 stops before SDPA at Torch root RECORD mismatch. T035 verifies a stable image change: actual f30968f8 / 107,872 bytes versus official 0387d8b8 / 107,845 bytes. The single source change prioritizes CUDA-major library lookup; nine non-root module bindings match. | Image provenance evidence, not a numerical result or complete native audit. |
| T036 | Guard confuses MarkupSafe raw dictionary absence with version conflict. Actual source matches official 3.0.4, whose deprecated version attribute is supplied dynamically (S62). | No arithmetic ran; correct the evidenced contract. |
| T037 | Thirteen-map prefix finds libcudnn.so.9 owned by both cu12 and cu13 with conflicting RECORD bytes. Actual 4c3ccb55 / 133,336 bytes matches cu12; cu13 expects 94f44e2e / 129,240 bytes. NVIDIA permits only one cuDNN9 CUDA-toolkit variant (S64). | Genuine native conflict before arithmetic; later mappings remain unknown. |
| T038 | Complete CPU observer accepted after 15 focused checks, two artificial collision cases and four package layouts. | Reused in T039; no redundant old-stack GPU inventory run. |

Detailed source, artifact and decision records remain in the shared `PIPELINE-SPEC.md`, tickets T025–T042 and append-only `DECISIONS.md`. No historical failed package is an installation recipe. T026's successful 50/50 synthetic-task run and T032's 47/50 history run use the unchanged Mac baseline; neither approves a training or inference change. Final candidate GPU setup still requires its own evidence.

For each new private ZAIC notebook/dataset, follow `kaggle/ZAIC-SHARING.md`: verified per-account SDK identity, immediate group5572999 Editor access for both types, and IAM/private metadata readback. Preserve existing access and credentials outside Git.
Before Phase4 completion, verify final GPU setup and private artifact access, document a Linux CPU route if needed by the team, refresh the T020 committed metadata export and README/COLLABORATION entry points. The accepted T020 export is a historical snapshot, not a live replica or permission to roll back the shared bus; current decisions come from the v13 specification and tickets. This document does not approve model execution or transfer of training targets.

T018 evidence: `outputs/v13-eng/t018-setup-01/report.json` and independent `outputs/v13-arch/t018-review-02/report.json`. All three `pip check` runs pass. The initial snapshot under shared `outputs/` broke a path-confinement test assumption; use the conventional checkout root in the commands above. Two observer-wrapper invocation errors were preserved and corrected. The final check binds 419 source/test files and 370 imported modules; source and dependency versions are unchanged. Editable installation regenerated three declared egg-info metadata files.

Later source revisions reused these environments: T022 passed 36 CPU torch checks and 962 main tests (7 skips); T024 passed 972 main tests (7 skips), 10 focused artificial checks and Ruff. Those are updated-source receipts, not a repeat of the T018 fresh-install experiment.

T030 source checks passed 988 main tests (7 skips), 42 CPU torch checks and Ruff. T014/T027 locally compared all 4,900 E5/MMR rows under Transformers 5.22.1 and pinned 5.13.0: complete token/render journals are identical. These source/tokenizer checks do not establish CUDA readiness or authorize target transfer.

The subsequent strict-observer revision retains 988 main tests (7 skips), adds six focused checks and passes 48 CPU torch checks plus Ruff. Independent review compares both reductions with the unchanged core across 307 artificial groups, then checks eight late failures. CPU acceptance does not replace the pending full-model CUDA probe.

The complete T014/T027 local entrypoint assembly 67605b41 passed 996 main tests (7 skips), 51 CPU torch checks and Ruff. ARCH independently verified 60 source/receipt/member pins, unchanged plans/data and artificial-loader integration through the real strict observer. No foundation weights were loaded. Its CLI shape is `python scripts/v13_train_paired.py --bundle BUNDLE --manifest-sha SHA --arm ARM --model PINNED_MODEL --output NEW_OUTPUT --approval EXTERNAL_APPROVAL`, executed from the approved immutable bundle. The included approval template refuses execution. The final local notebook outer 352cc835 / notebook 24c3fe66 is accepted after 39 independent pins, seven artificial tests and 24 gate refusals before mutation. It binds the unchanged inner assembly and requires a separately approved mounted foundation. CUDA continuation correctness and exact launch approval remain unresolved. TRAIN-only targets on private Kaggle are user-authorized by the shared 09:42:19 receipt; dev/validation/public labels remain prohibited.

T032 exact plan63ed9941 uses the unchanged T026 Mac model, runtime, MMR and scorer. Its checked adapter translates one frozen user/text antecedent into the raw user/audio_text field expected by make_input; the internal history and rendered message are verified unchanged. Independent review covers all 50 actual MLX tokenizer/MMR prompts (maximum 8,688 tokens, no same-source demo), 200 input-mutation refusals and six controller/watchdog checks. The fixed 50-case Mac run completed 47/50 successes, with 97 actual calls, zero errors/timeouts and P95 latency of 15.719 s. Independent 21-case semantic review supports the registered decision to deprioritize this narrow expansion.
