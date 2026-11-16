"""Bounded no-sample startup of the exact retained F1-I10 plus ASR2 stack."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    assert plan["startup_only"] and plan["hard_wall_seconds"] == 900
    assert plan["authorization"] == "USER-APPROVED v20.10"
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"
    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    started = time.monotonic()
    deadline = started + 850
    work = Path('/kaggle/working')
    stage = Path('/kaggle/temp') / plan['job']
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan['files'].items():
        target = (stage / name).resolve()
        assert target.is_relative_to(stage)
        content = base64.b64decode(encoded)
        assert hashlib.sha256(content).hexdigest() == plan['pins'][name]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    sys.path[:0] = [str(stage/'scripts'), str(stage/'src')]
    from v208_g1_eval_worker import locate_training, stage_asr

    spec = json.loads((stage/'spec.json').read_text())
    training = locate_training('/kaggle/input', spec)
    asr = stage_asr('/kaggle/input', stage/'asr', spec['asr_sha256'])
    with (work/'install.log').open('x') as log:
        for command in (
            [sys.executable, '-m', 'pip', 'uninstall', '-y', 'torchao', 'causal-conv1d'],
            [sys.executable, '-m', 'pip', 'install', '--only-binary=:all:'] + [k+'=='+v for k,v in plan['packages'].items()],
        ):
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=max(1,deadline-time.monotonic()))
    from huggingface_hub import snapshot_download

    base = stage/'base'
    snapshot_download(plan['model']['base_model'], revision=plan['model']['base_revision'], local_dir=base, allow_patterns=['*.json','*.safetensors','*.jinja','*.txt'])
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
    from v20_g1_evaluate import G1AudioSample, runtime_config, verify_fit_checkpoint, verify_files
    import torch

    verify_fit_checkpoint(training,base,spec)
    verify_files(asr,spec['asr_sha256'],linked_root='/kaggle/input')
    torch.cuda.reset_peak_memory_stats()
    sample = G1AudioSample({
        'root':str(stage/'data'), 'split':'train', 'model':str(base),
        'config':runtime_config(spec['controller']), 'cuda_attention':'memory-efficient',
        'cuda_dtype':'float16', 'training':str(training), 'fit_spec':spec,
        'asr_model':str(asr), 'fewshot':None,
    })
    torch.cuda.synchronize()
    result = {
        'status':'PASS_AUDIO_STARTUP', 'samples':0, 'training':False,
        'job':plan['job'], 'elapsed_seconds':time.monotonic()-started,
        'llm_parameters':sample.tensor_count, 'asr_parameters':sample.asr_count,
        'combined_parameters':sample.tensor_count+sample.asr_count,
        'merge_receipt':sample.merge_receipt, 'sample_cache_enabled':sample.backend.prefix_cache is not None,
        'peak_allocated_gib':torch.cuda.max_memory_allocated()/1024**3,
        'peak_reserved_gib':torch.cuda.max_memory_reserved()/1024**3,
        'plan_sha256':hashlib.sha256(args.plan.read_bytes()).hexdigest(),
        'spec_sha256':hashlib.sha256((stage/'spec.json').read_bytes()).hexdigest(),
        'file_pins':plan['pins'], 'evaluation_labels_uploaded':False, 'final_states_uploaded':False,
    }
    (work/'startup.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='file_pins'}),flush=True)


if __name__ == '__main__':
    main()
