# Frozen training reproduction

Run the stages below in order. Every stage includes the exact code and
configuration used by its recorded run; do not substitute the newer
inference package scripts. Commands are documentation and are never run
by inference. Use the recorded environment, seed and resource revisions.

Training reproduction may use the Internet. Verify downloaded file SHA256
values against reproduction.json before running. Base weights and training
data are referenced remotely and are not embedded in this image. Private
Kaggle resources require Zalo AI Challenge 2026 group access.

## v20-i13-lr-b-01

Reproduce the recorded v20-i13-lr-b-01 stage using its original private input, notebook and worker. Run on a fresh Kaggle T4x2 session; the training process uses one GPU.

Seed: 2026. Dependencies: none.

- https://www.kaggle.com/datasets/vanthinhh/v20-i13-lr-b-01-input/versions/1 (revision `1`). Mount this exact private input dataset under /kaggle/input. The original notebook verifies the packed plan and worker before execution; plan SHA256 is ff7ae74b04d63d6e9edf51a2aac670a0a84966a3ad856751b733f203bec8df14.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). The original worker downloads only the pinned upstream revision. Verify the recorded base-model file hashes.

```sh
cd stages/v20-i13-lr-b-01
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v21-c2-seg01-r02

Reproduce the recorded v21-c2-seg01-r02 stage using its original private input, notebook and worker. Run on a fresh Kaggle T4x2 session; the training process uses one GPU.

Seed: 2026. Dependencies: v20-i13-lr-b-01.

- https://www.kaggle.com/datasets/nguyenanhthupham/v21-c2-seg01-r02-input/versions/1 (revision `1`). Mount this exact private input dataset under /kaggle/input. The original notebook verifies the packed plan and worker before execution; plan SHA256 is 37cf8c582750bce5fce0819d1298ac87fd9d7bd34b0e90b4bd72c4af7c1a5853.
- https://www.kaggle.com/code/vanthinhh/zaic26-v20-i13-lr-b-01 (revision `kernel-version-1`). Attach this exact completed parent notebook output version. Verify the listed file hashes; do not substitute a later notebook version.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). The original worker downloads only the pinned upstream revision. Verify the recorded base-model file hashes.

```sh
cd stages/v21-c2-seg01-r02
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v21-c2-seg02-r02

Reproduce the recorded v21-c2-seg02-r02 stage using its original private input, notebook and worker. Run on a fresh Kaggle T4x2 session; the training process uses one GPU.

Seed: 2026. Dependencies: v21-c2-seg01-r02.

- https://www.kaggle.com/datasets/nguyenanhthupham/v21-c2-seg02-r02-input/versions/1 (revision `1`). Mount this exact private input dataset under /kaggle/input. The original notebook verifies the packed plan and worker before execution; plan SHA256 is 59abf9c1f372dcf9001439fd244b555b7c7246e4501a2ee67b4462bf9782c77b.
- https://www.kaggle.com/code/nguyenanhthupham/zaic26-v21-c2-seg01-r02 (revision `kernel-version-1`). Attach this exact completed parent notebook output version. Verify the listed file hashes; do not substitute a later notebook version.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). The original worker downloads only the pinned upstream revision. Verify the recorded base-model file hashes.

```sh
cd stages/v21-c2-seg02-r02
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v21-c2-seg03

Reproduce the recorded v21-c2-seg03 stage using its original private input, notebook and worker. Run on a fresh Kaggle T4x2 session; the training process uses one GPU.

Seed: 2026. Dependencies: v21-c2-seg02-r02.

- https://www.kaggle.com/datasets/nguyenanhthupham/v21-c2-seg03-input/versions/1 (revision `1`). Mount this exact private input dataset under /kaggle/input. The original notebook verifies the packed plan and worker before execution; plan SHA256 is 22133aeb69c73769c1b69e8ddaceb8d997cb2d4967b83b96d33f0a27793d4927.
- https://www.kaggle.com/datasets/nguyenanhthupham/zaic26-v21-c2-seg02-r02-checkpoint/versions/1 (revision `1`). Mount the retained flattened parent checkpoint. The original continuation worker restores its layout after verifying every optimizer, adapter and resume-receipt hash.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). The original worker downloads only the pinned upstream revision. Verify the recorded base-model file hashes.

```sh
cd stages/v21-c2-seg03
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v21-c2-seg04

Reproduce the recorded v21-c2-seg04 stage using its original private input, notebook and worker. Run on a fresh Kaggle T4x2 session; the training process uses one GPU.

Seed: 2026. Dependencies: v21-c2-seg03.

- https://www.kaggle.com/datasets/nguyenanhthupham/v21-c2-seg04-input/versions/1 (revision `1`). Mount this exact private input dataset under /kaggle/input. The original notebook verifies the packed plan and worker before execution; plan SHA256 is 26125a47280cd52c4278d8173e45cf230cfd5de72a09e52e92c07b170d747083.
- https://www.kaggle.com/code/nguyenanhthupham/zaic26-v21-c2-seg03 (revision `kernel-version-1`). Attach this exact completed parent notebook output version. Verify the listed file hashes; do not substitute a later notebook version.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). The original worker downloads only the pinned upstream revision. Verify the recorded base-model file hashes.

```sh
cd stages/v21-c2-seg04
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v21-c2-seg05

Reproduce the recorded v21-c2-seg05 stage using its original private input, notebook and worker. Run on a fresh Kaggle T4x2 session; the training process uses one GPU.

Seed: 2026. Dependencies: v21-c2-seg04.

- https://www.kaggle.com/datasets/nguyenanhthupham/v21-c2-seg05-input/versions/1 (revision `1`). Mount this exact private input dataset under /kaggle/input. The original notebook verifies the packed plan and worker before execution; plan SHA256 is bf269f4d405b251bb3c8a4b03220bbadaa62c4e21694a50b64e781cc53f05a20.
- https://www.kaggle.com/code/nguyenanhthupham/zaic26-v21-c2-seg04 (revision `kernel-version-1`). Attach this exact completed parent notebook output version. Verify the listed file hashes; do not substitute a later notebook version.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). The original worker downloads only the pinned upstream revision. Verify the recorded base-model file hashes.

```sh
cd stages/v21-c2-seg05
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v22a-f4-fri-seg01

Recorded F4 stage ending at selected c00003216; this checkpoint is a segment boundary, not an epoch end.

Seed: 2026. Dependencies: v21-c2-seg05.

Fresh original Kaggle T4x2 runtime. Training runs on GPU0; asynchronous train-panel evaluation uses GPU1. The exact notebook/worker computes wall budgets dynamically; the numeric child --seconds argument was not separately logged. Offline overrides apply after the bootstrap model download.

- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-friday-f4-control-21dd1c1ae00c/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-code-6a3c3e2cd77e/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-evaluation-a39277e67740/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-pools-7bbb356ab449/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). Use the pinned upstream FP16 base; the MLX model identifier in the historical plan is not the GPU training base.
- https://www.kaggle.com/code/nguyenanhthupham/zaic26-v21-c2-seg05 (revision `kernel-version-1`). Attach the recorded C2 output version and verify its exact adapter, training and provenance pins.
- https://www.kaggle.com/code/thanhthanh0217/notebook-zaic26-v7-b-asr2-epoch-01 (revision `kernel-version-1`). Attach the original evaluation-ASR output; locate these files by the recorded hash map. This monitoring ASR is separate from the final WPL all5036 epoch4 inference export.

```sh
cd stages/v22a-f4-fri-seg01
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v22a-f4-seg02-r02

Recorded F4 stage ending at selected c00006188; this checkpoint is a segment boundary, not an epoch end.

Seed: 2026. Dependencies: v22a-f4-fri-seg01.

Fresh original Kaggle T4x2 runtime. Training runs on GPU0; asynchronous train-panel evaluation uses GPU1. The exact notebook/worker computes wall budgets dynamically; the numeric child --seconds argument was not separately logged. Offline overrides apply after the bootstrap model download.

- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-v225-assets-f720fafac0f4/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-v225-assets-85c08d0985e5/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-v225-f4-s2-8ca946a5846a/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-pools-7bbb356ab449/versions/1 (revision `1`). Mount the exact original private dataset under /kaggle/input; verify these hashes before executing the included notebook. No data or weights are embedded here.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). Use the pinned upstream FP16 base; the MLX model identifier in the historical plan is not the GPU training base.
- https://www.kaggle.com/code/nguyenanhthupham/zaic26-v21-c2-seg05 (revision `kernel-version-1`). Attach the recorded C2 output version and verify its exact adapter, training and provenance pins.
- https://www.kaggle.com/code/vyonle/zaic26-v23b-wpl-export-01 (revision `kernel-version-1`). Attach the original evaluation-ASR output; locate these files by the recorded hash map. This monitoring ASR is separate from the final WPL all5036 epoch4 inference export.
- https://www.kaggle.com/datasets/vientaifjs/zaic26-v22a-f4-fri-seg01-c00003216-resume/versions/1 (revision `1`). Use the exact flattened c00003216 resume dataset. The original v22_resume helper reconstructs the layout and verifies the optimizer, RNG state, adapter, training and resume receipt hashes before continuing.

```sh
cd stages/v22a-f4-seg02-r02
python -c 'import json; n=json.load(open('"'"'notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v23b-wpl-all-pilot-01

Original all-clips pilot to the recorded interrupted checkpoint.

Seed: 2026. Dependencies: none.

Use the recorded Kaggle layout with pinned inputs mounted under /kaggle/input and a fresh /kaggle/working. Run from this stage directory.

- https://www.kaggle.com/datasets/khanhvyk/v22b-asr-whisper-small-01-input/versions/1 (revision `1`). Mount the exact private dataset; the worker verifies each training clip and both manifests.
- https://huggingface.co/vinai/PhoWhisper-large/tree/b9136a44b5f2ca664bd0b8f74baecf1715f6eeeb (revision `b9136a44b5f2ca664bd0b8f74baecf1715f6eeeb`). Use this immutable revision. Small-file hashes were fetched; the original weight hash is LFS metadata, not a local full-weight rehash.

```sh
cd stages/v23b-wpl-all-pilot-01
export PYTHONPATH=scripts:src
python -c 'import json; from pathlib import Path; from v23_asr_wpl_worker import run; run(json.load(open('"'"'training-plan.json'"'"')), Path.cwd())'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v23b-wpl-all-continue-01

Exact pilot resume, then the approved fresh optimizer phase through epoch four.

Seed: 2026. Dependencies: v23b-wpl-all-pilot-01.

Use the recorded Kaggle layout with pinned inputs mounted under /kaggle/input and a fresh /kaggle/working. Run from this stage directory.

- https://www.kaggle.com/datasets/khanhvyk/v22b-asr-whisper-small-01-input/versions/1 (revision `1`). Mount the exact private dataset; the worker verifies each training clip and both manifests.
- https://huggingface.co/vinai/PhoWhisper-large/tree/b9136a44b5f2ca664bd0b8f74baecf1715f6eeeb (revision `b9136a44b5f2ca664bd0b8f74baecf1715f6eeeb`). Use this immutable revision. Small-file hashes were fetched; the original weight hash is LFS metadata, not a local full-weight rehash.
- https://www.kaggle.com/code/doanemily/zaic26-v23b-wpl-all-pilot-01 (revision `1`). Mount the original pilot output, including checkpoint tensors. The resume file records their hashes.

```sh
cd stages/v23b-wpl-all-continue-01
export PYTHONPATH=scripts:src
python -c 'import json; from pathlib import Path; from v23_asr_wpl_worker import run; run(json.load(open('"'"'training-plan.json'"'"')), Path.cwd())'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v23b-wpl-all-export-02

Export the completed full ASR fine-tune as FP16 inference files; no model training.

Seed: 2026. Dependencies: v23b-wpl-all-continue-01.

Mount or link the exact continuation wpl-continuation directory at asr-final within this stage. inference-export must be a fresh destination.

- https://www.kaggle.com/code/doanemily/zaic26-v23b-wpl-all-continue-01 (revision `1`). Download the recorded continuation output and verify the checkpoint and receipt hashes before export.

```sh
cd stages/v23b-wpl-all-export-02
export PYTHONPATH=scripts:src
python scripts/v22_asr_export.py --final asr-final --selection export-recipe.json --output inference-export
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v26b-f4-merge-01

Executed alpha1 untied FP16 merge of the selected adapter; no training.

Seed: 2026. Dependencies: v22a-f4-seg02-r02, v23b-wpl-all-export-02.

Use a fresh original Kaggle T4 runtime with the three private version-1 inputs and the pinned base model. Run the included original-notebook.ipynb bootstrap from this stage. It reconstructs and verifies the original source root, including Dockerfile, before running the worker. Dockerfile.txt retains identical source bytes for the source-format validator; no manual renaming is needed when using the bootstrap. Original source pins are in receipts/f4-merge-verification.json.

The bootstrap installs the release's pinned packages, then sets the recorded worker environment. It computes worker_seconds from the 3600-second wall cap and bootstrap elapsed time. That numeric dynamic value was not separately logged; the recorded algorithm and actual worker argv are retained without inventing a budget. This is the executed model merge only; final controller integration and runtime qualification remain separate.

- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). Use the pinned base and the preceding selected adapter, in the recorded notebook layout.
- https://www.kaggle.com/datasets/doanemily/v23b-f5-c1646-wpm-all-public-01-input/versions/1 (revision `1`). Mount version 1 under /kaggle/input. The original bootstrap reads only the code files and pins from this historical input archive; no evaluation data is copied into this dossier or used for training.
- https://www.kaggle.com/datasets/doanemily/zaic26-wpl-all-inference-v23b/versions/1 (revision `1`). Mount the unchanged WPL all5036 epoch4 inference export. The worker locates and verifies the complete six-file hash map; file paths are relative to its model directory.
- https://www.kaggle.com/code/vientaifjs/zaic26-v22a-f4-seg02-r02 (revision `1`). Mount the original completed F4 continuation output, including fit/checkpoints/c00006188. The selected training record, adapter and provenance hashes must match the plan.

```sh
cd stages/v26b-f4-merge-01
python -c 'import json; n=json.load(open('"'"'original-notebook.ipynb'"'"')); exec('"'"''"'"'.join(n['"'"'cells'"'"'][0]['"'"'source'"'"']))'
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.
