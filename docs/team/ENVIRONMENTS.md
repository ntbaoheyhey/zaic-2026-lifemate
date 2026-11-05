# LifeMate v13 development environments — DRAFT

Run from the integrated `codex/lifemate-autopilot` checkout. The observed Mac environments use Python 3.11.17 on Apple Silicon. The recipes below describe their pinned dependencies; a fresh-machine installation has **not** been verified. Do not recreate an environment that a running job uses.

## Main CPU contracts

The accepted T015 receipt reports 955 tests, with 7 torch checks skipped. `requirements/mac-audio-tested.txt` matches the observed MLX, Transformers, NumPy and SciPy versions. It contains Apple-specific packages; it is not a Linux or CUDA requirements file.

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

The accepted T012 environment passed 30 CPU torch checks. It adds these observed versions to the same Mac dependencies: torch 2.9.0, peft 0.18.1, accelerate 1.15.0, mpmath 1.3.0, networkx 3.6.1, psutil 7.2.2 and sympy 1.14.0. The shared base includes transformers 5.22.1, numpy 2.4.6, scipy 1.17.1 and safetensors 0.8.0.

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

Kaggle uses the exact notebook, wheels, source, model and configuration hashes approved in its own ticket. The broad `.[cuda]` dependency ranges are not a substitute. T007 is an inference comparison; the T012 CPU core does not validate a CUDA training recipe. The release stream must deliver a portable package manifest and setup instructions for the final GPU runtime.

Before Phase4 completion, verify fresh setup, document a Linux CPU route if needed by the team, export the ignored research manifests as committed text, and update the old README/COLLABORATION entry points. Their v8 configuration and routing statements are historical; current decisions come from the v13 specification and tickets. This document does not approve model execution or transfer of training targets.
