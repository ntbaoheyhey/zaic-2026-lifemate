# Collaborating on LifeMate v13

Use `codex/lifemate-autopilot` as the integration branch. The [workstream plan](team/WORKSTREAMS.md) divides data, training, agent, ASR, evaluation and release ownership; owner fields are left blank for the team. The retained baseline is main200 + MMR + ASR2. The v13 candidate is **not locked**, and Phase4 remains open.

## Start a branch and environment

```bash
git clone --branch codex/lifemate-autopilot https://github.com/ntbaoheyhey/zaic-2026-lifemate.git
cd zaic-2026-lifemate
git switch -c codex/lifemate-name-task
```

Use the pinned [environment recipes](team/ENVIRONMENTS.md), including a separate CPU torch environment where needed. Set `LIFEMATE_DATA_ROOT` to your copy of the authorized kit. Keep its contents outside Git. No model weights are needed for synthetic unit fixtures. Full-data tests require the kit; report all skips.

Read the [README](../README.md), [v13 process](../research/lifemate/codex-v13.md), current ticket and source evidence before changing a component. ARCH reviews mechanisms and acceptance criteria; ENG executes approved work and owns release selection. A teammate should claim a scoped workstream task rather than starting a duplicate coordinator. The old P/R prompts describe earlier phases.

## Run checks and propose changes

```bash
export LIFEMATE_DATA_ROOT='../train+public_test'
PYTHONPATH=src:scripts .venv-full/bin/python -m unittest discover -s tests
.venv-lint/bin/ruff check .
# Format-check the Python files changed by this PR.
.venv-lint/bin/ruff format --check path/to/changed_file.py
```

Use the exact environment names and torch commands from the setup guide. Full-repository formatting currently has two retained MMR exceptions; do not rewrite source-pinned inference files as incidental cleanup. Before a code commit, run full-data unittest, applicable torch checks and Ruff. Summarize the behavior, validation and limits in the PR.

```bash
git fetch origin
git merge origin/codex/lifemate-autopilot
# Resolve conflicts and rerun the applicable checks.
git add path/to/reviewed_file
git commit -m 'Describe the change'
git push -u origin HEAD
```

Open a PR with base `codex/lifemate-autopilot`. Stage only reviewed source, tests and small metadata. Do not commit competition data, raw model outputs, weights, credentials, personal paths or mutable claims. Do not force-push or merge `main`.

## Execution and private access

The [baseline runtime guide](team/BASELINE-RUNTIME.md) identifies exact artifacts and remaining portability gaps. The current source tree is newer than the measured snapshot. Rebuilding from current source or installing the newest dependencies is a new runtime requiring its own approved verification.

Every experiment has a ticket with sources, one controlled change, a frozen cohort, cost estimate, acceptance criteria and a terminal review. Only `approved` tickets run. Mac screens require `outputs/handoff/mac-model.lockdir`; a single model job protects RAM. Kaggle confirmation uses T4×2/FP16 and a claim under the [account protocol](../research/lifemate/codex-v7.2-accounts.md). Local locks cannot coordinate different machines: agree on an exclusive account/job assignment before launch. Never cancel or overwrite another person's job.

Use your own credentials. Owners grant private input-package and model-output access; Git does not carry those artifacts. Keep Kaggle notebooks/datasets private and have the user share with **Zalo AI Challenge 2026**. The user handles portal submission. No TRAIN-target upload is approved while T014's policy clarification is pending.

Preserve fixed train/heldout/dev membership and immutable run directories. Do not use public, dev-B or validation for selection. Inference uses one ToolEnv, actual calls, no external model/service, context ≤16,384 and a 30-second watchdog including audio I/O. The exact retained models total 5,321,691,648 parameters; audit every changed artifact again. The [disk policy](../research/lifemate/disk-policy.md) protects models, data and running work.

## Evidence that survives a clean checkout

The [committed snapshot](team/evidence/v13-20261106-01/manifest.json) pins sources, decisions, the candidate specification and a metadata-only ticket index. It is historical as soon as the live bus changes. The [export procedure](team/BASELINE-RUNTIME.md#refreshing-the-evidence-snapshot) describes a new, reviewed snapshot without replacing old evidence. Private receipt bodies and model/data access still require the owner; a text snapshot is not a completed release.
