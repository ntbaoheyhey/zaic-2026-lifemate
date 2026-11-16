# LifeMate CUDA latency — private, manual Kaggle run

**Prepared only: no upload, download or GPU run performed.** Current frozen best
is **C1/native, Qwen3.5-4B, no adapter, all optional flags off**. C1 failed G1
relative latency; the normal CLI still defaults to baseline. This bundle selects
C1 explicitly. CUDA/audio performance and G5 remain unverified.

Use **`outputs/cuda-latency-c1-06`** (see
`research/lifemate/cuda-latency-preparation-02.json` for hashes and audit).
It contains 152 dev-A gold inputs, the first 10 MLX predictions for parity, source,
and ToolEnv-only initial states. No dev-B/validation, supervision labels, final states, audio,
weights or credentials. Initial states never enter agent input. All uploads,
notebooks and outputs must stay **private to the contest team**; do not publish
or commit the bundle. Past observable tool arguments/results are retained, including
application fields named `label`; these are not supervision labels. No cloud
execution is authorized in the worker task.

1. On your own Kaggle account, create a **private dataset** from the bundle and
   a **private GPU notebook** from `notebooks/kaggle-latency.ipynb`. Select one
   visible GPU and record its type (T4/P100/etc.). Use only free resources you
   choose to use. Set the dataset path in the notebook, then copy its unchanged
   contents into `/kaggle/working/lifemate`. This task has not done these steps.
2. With Internet enabled **only for setup**, run the installation/download cell.
   It fetches only the allowlisted HF base model/revision pinned in `bundle.json`.
   Keep `/kaggle/working/requirements-measured.txt`. Do not replace model revisions.
3. **Disable notebook Internet**, then run the offline measurement cell below.
   Run once on all 152 IDs; parity uses the first 10 from that same run, never a
   second best-of-N pass. BF16 is selected when supported, otherwise FP16.
4. Download private artifacts: `.cuda-summary.json`, `.cuda-plan.json`, `.run.json`,
   predictions, traces, the entire `.watchdog/` directory, and the package list.
   Return the aggregate summary for review. Inspect GPU/dtype, P50/P95, timeouts,
   errors, peak allocation, parity differences, watchdog overruns and uncertain
   calls. No quality tuning or held-out evaluation is part of this notebook.

Equivalent notebook commands (run from the copied bundle):

```sh
cd /kaggle/working/lifemate
python -m pip install -e '.[cuda]'
python -m pip freeze > /kaggle/working/requirements-measured.txt
python scripts/cuda_latency.py download --bundle . --model /kaggle/working/hf-model
# Disable notebook Internet before the next command.
CUDA_VISIBLE_DEVICES=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
python scripts/cuda_latency.py run --bundle . --model /kaggle/working/hf-model \
  --output /kaggle/working/cuda-dev-a-01.jsonl --resume
```

The submission runtime (`scripts/submission_runtime.py`) uses a spawned process
and **SIGKILL at a 30 s per-sample deadline**, independent of Python/CUDA stopping
criteria. Model startup/reload is measured separately; ToolEnv construction,
generation, tools, state hashing and CUDA synchronization are inside the deadline.
Actual elapsed time includes dispatch, result transfer and termination overhead;
it is never clipped to 30 s. A killed process is reloaded only for the **next ID**.
All calls appended by the supplied ToolEnv, including rejected or interrupted
calls, survive in durable progress before dispatch. If killed inside a tool, its
invocation stays in the prediction and private trace, with unknown completion
and state (`null`); never claim exact parity or a valid final state for it. The
observer requires the pinned runtime’s Session.calls contract and fails closed
if that contract changes; it never opens a second ToolEnv.

Resume only the final cell with unchanged bundle/checkpoint/GPU provenance and
all original artifacts present. Durable outcomes are reused, including timeouts.
An unresolved attempt after a notebook/parent crash **blocks without replay**;
retain the files for inspection, never delete them to retry that ID.

G5 still needs measured CUDA P95 <=25 s, timeouts <=2%, final audio/ASR latency,
MLX/CUDA parity review, final combined tensor counts, and quality gates. Gold
latency excludes ASR. CPU watchdog tests prove process enforcement only; they
prove no model quality, CUDA speed or A30 performance.

Rebuild locally only if the best changes, with a **fresh output directory**:

```sh
.venv-full/bin/python scripts/prepare_cuda_latency.py \
  --root '/Users/bao/Downloads/train+public_test' \
  --reference outputs/e1-native-dev-a-gold-01.jsonl \
  --output-dir outputs/cuda-latency-c1-NEXT
```

The builder rejects a reference that differs from `state.best`, pins all source,
configuration and model provenance, and preserves every older bundle.
