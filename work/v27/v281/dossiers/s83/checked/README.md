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

## v22a-f5-fri-seg01-r02

Continue C2 with the exact F5 crossfit pool snapshot; select checkpoint c00001646.

Seed: 2026. Dependencies: v21-c2-seg05.

- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-evaluation-a39277e67740/versions/1 (revision `1`). Use the recorded version and file hashes. C matched A's single-version remote metadata to the original local upload and execution membership. See receipts/f5-version-verification.json.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-code-6a3c3e2cd77e/versions/1 (revision `1`). Use the recorded version and file hashes. C matched A's single-version remote metadata to the original local upload and execution membership. See receipts/f5-version-verification.json.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-pools-7bbb356ab449/versions/1 (revision `1`). Use the recorded version and file hashes. C matched A's single-version remote metadata to the original local upload and execution membership. See receipts/f5-version-verification.json.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-crossfit-noisy-pools-45e847a81e94/versions/1 (revision `1`). Use the recorded version and file hashes. C matched A's single-version remote metadata to the original local upload and execution membership. See receipts/f5-version-verification.json.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-friday-f5-control-d828fd4e044b/versions/1 (revision `1`). Use the recorded version and file hashes. C matched A's single-version remote metadata to the original local upload and execution membership. See receipts/f5-version-verification.json.

```sh
cd stages/v22a-f5-fri-seg01-r02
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

## v22a-f5-seg02-r02

Exact executed training stage selected at c00004554

Seed: 2026. Dependencies: v22a-f5-fri-seg01-r02.

Use the original Kaggle input mounts and retained bounded notebook; model weights and training pools are external.

- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-crossfit-noisy-pools-45e847a81e94/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-v225-assets-85c08d0985e5/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-v225-assets-f720fafac0f4/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-v225-f5-s2-240d949761c2/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/datasets/nguynlthanhhuy/v22a-wave1-pools-7bbb356ab449/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/datasets/tnpham1710/zaic26-v22a-f5-fri-seg01-r02-c00001646-resume/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/code/nguyenanhthupham/zaic26-v21-c2-seg05 (revision `1`). Attach the original completed notebook version 1; locate and verify these checkpoint or ASR files before executing the retained notebook.
- https://www.kaggle.com/code/vyonle/zaic26-v23b-wpl-export-01 (revision `1`). Attach the original completed notebook version 1; locate and verify these checkpoint or ASR files before executing the retained notebook.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). Use this upstream FP16 base revision. The historical MLX identifier is not the GPU training base.

```sh
cd stages/v22a-f5-seg02-r02
python -m jupyter nbconvert --to notebook --execute notebook.ipynb
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v26a-g1d-pilot-03

Exact executed training stage selected at c00000360

Seed: 1. Dependencies: v22a-f5-seg02-r02.

Use the original Kaggle input mounts and retained bounded notebook; model weights and training pools are external.

- https://www.kaggle.com/datasets/doanemily/zaic26-wpl-all-inference-v23b/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/datasets/gianghuongtruong/zaic26-v26a-g1d-pilot-03-input/versions/1 (revision `1`). Mount this exact private version under /kaggle/input. Verify all selected file hashes; preserve the original notebook mount layout.
- https://www.kaggle.com/code/tnpham1710/zaic26-v22a-f5-seg02-r02 (revision `1`). Attach the original completed notebook version 1; locate and verify these checkpoint or ASR files before executing the retained notebook.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). Use this upstream FP16 base revision. The historical MLX identifier is not the GPU training base.

```sh
cd stages/v26a-g1d-pilot-03
python -m jupyter nbconvert --to notebook --execute notebook.ipynb
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v26a-g1d-final-01

Exact G1d continuation from c360 to2600; select the fixed W4b trajectory checkpoints 720,1080,1440,2600 for uniform merged-weight averaging.

Seed: 1. Dependencies: v26a-g1d-pilot-03.

Original Kaggle input mounts; training data and weights remain external.

- https://www.kaggle.com/datasets/doanemily/zaic26-wpl-all-inference-v23b/versions/1 (revision `1`). Mount the original private version1 resource; verify each selected hash before executing the retained notebook.
- https://www.kaggle.com/datasets/gianghuongtruong/zaic26-v26a-g1d-final-01-input/versions/1 (revision `1`). Mount the original private version1 resource; verify each selected hash before executing the retained notebook.
- https://www.kaggle.com/code/tnpham1710/zaic26-v22a-f5-seg02-r02 (revision `1`). Mount the original private version1 resource; verify each selected hash before executing the retained notebook.
- https://www.kaggle.com/code/gianghuongtruong/zaic26-v26a-g1d-pilot-03 (revision `1`). Mount the original private version1 resource; verify each selected hash before executing the retained notebook.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). Use this exact upstream FP16 base revision with the retained continuation and alpha1 inference export.

```sh
cd stages/v26a-g1d-final-01
python -m jupyter nbconvert --to notebook --execute notebook.ipynb
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.

## v27b-s83-merge-01

Recorded alpha1 uniform merged-weight soup of retained G1d checkpoints 720,1080,1440,2600; unchanged WPL all5036 epoch4.

Seed: 2026. Dependencies: v26a-g1d-final-01, v23b-wpl-all-export-02.

- https://www.kaggle.com/datasets/doanemily/v23b-f5-c1646-wpm-all-public-01-input/versions/1 (revision `1`). Mount the original private version1 input and verify every selected checkpoint hash before running the recorded uniform soup export.
- https://www.kaggle.com/datasets/doanemily/zaic26-wpl-all-inference-v23b/versions/1 (revision `1`). Mount the original private version1 input and verify every selected checkpoint hash before running the recorded uniform soup export.
- https://www.kaggle.com/code/gianghuongtruong/zaic26-v26a-g1d-final-01 (revision `1`). Mount the original private version1 input and verify every selected checkpoint hash before running the recorded uniform soup export.
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`). Use the exact upstream FP16 base revision with the recorded alpha1 uniform merged-weight export.

```sh
cd stages/v27b-s83-merge-01
python -m jupyter nbconvert --to notebook --execute notebook.ipynb
```

Run each block from the training_code directory. Expected output hashes
and the final inference-model hashes are in reproduction.json.
