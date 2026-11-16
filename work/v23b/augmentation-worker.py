"""Run the accepted original-pretrained, held-out W-PM augmentation arm."""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

started = time.monotonic()
payload = PAYLOAD_LITERAL
stage = Path('/kaggle/temp/v23b-asr-wpm-augmentation')
stage.mkdir(parents=True, exist_ok=False)
work = Path('/kaggle/working')
os.environ.update(CUDA_VISIBLE_DEVICES='0', TOKENIZERS_PARALLELISM='false', OMP_NUM_THREADS='2',
                  HF_HUB_DISABLE_XET='1', HF_HUB_DISABLE_TELEMETRY='1')
for name, encoded in payload['sources'].items():
    raw = base64.b64decode(encoded)
    assert hashlib.sha256(raw).hexdigest() == payload['source_sha256'][name]
    target = stage/name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
sys.path[:0] = [str(stage/'scripts'), str(stage/'src')]
from v23_asr_inputs import digest, pinned_asr_data
from v22_asr_train import select_records

manifests = sorted({p.resolve() for p in Path('/kaggle/input').rglob('clips.jsonl')
                    if digest(p) == payload['clips_sha256']})
assert manifests, 'Require the already-expanded original ASR input'
rows = [json.loads(line) for line in manifests[0].read_text().splitlines()]
train, dev = select_records(rows, 'screen')
assert len(train) == 4502 and len(dev) == 534 and len(rows) == 5036
receipts = {}
for name, records in [('ASR_TRAIN', train), ('ASR_DEV', dev)]:
    selection = [{k:r[k] for k in ['clip','source_id','turn']} for r in records]
    root, _, receipts[name] = pinned_asr_data('/kaggle/input', payload['clips_sha256'], selection, name, stage/'unpack')
    if name == 'ASR_TRAIN':
        data = root
    else:
        assert root == data
assert digest(data/'manifest.json') == payload['manifest_sha256']
assert shutil.which('ffmpeg'), 'The accepted pitch-preserving transform requires ffmpeg'
profile = stage/'augmentation-profile.json'
profile.write_text(json.dumps(payload['profile'], indent=2)+'\n')
with (work/'install.log').open('x') as log:
    subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'], stdout=log, stderr=subprocess.STDOUT, check=False)
    subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:',
                    'torch==2.11.0','transformers==5.13.0','accelerate==1.12.0','safetensors==0.8.0',
                    'huggingface-hub==1.10.1','tokenizers==0.22.2','numpy==2.1.3','scipy==1.16.3'],
                   stdout=log, stderr=subprocess.STDOUT, timeout=900, check=True)
deadline = started + 21600 - 120
command = [sys.executable,'-u',str(stage/'scripts/v22_asr_train.py'),
           '--data',str(data),'--output',str(work/'asr-screen/W-PM'),
           '--candidate','W-PM','--mode','screen','--revision',payload['revision'],
           '--epochs','4','--batch-size','4','--save-resume',
           '--augmentation-profile',str(profile),'--smoke-seconds','600',
           '--max-seconds',str(max(1,deadline-time.monotonic()-120))]
environment = dict(os.environ, PYTHONPATH=os.pathsep.join([str(stage/'scripts'),str(stage/'src')]),
                   PYTORCH_CUDA_ALLOC_CONF='expandable_segments:True')
provenance = {k:v for k,v in payload.items() if k != 'sources'}
provenance.update(input_receipts=receipts, command=command, original_pretrained_initialization=True,
                  public_training_audio=False, dev_training_audio=False, training_clips=4502, dev_clips=534)
(work/'augmentation-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
with (work/'training.log').open('x') as log:
    process = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
    try:
        while process.poll() is None:
            if time.monotonic() >= deadline:
                raise TimeoutError('Six-hour augmentation wall budget')
            for name in ['smoke.json','progress.json','best.json','complete.json']:
                path = work/'asr-screen/W-PM'/name
                if path.exists():
                    print('W-PM',name,path.read_text(),flush=True)
            time.sleep(30)
        result = process.returncode
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
(work/'wall-result.json').write_text(json.dumps({'returncode':result,'elapsed':time.monotonic()-started})+'\n')
if result:
    print((work/'training.log').read_text()[-6000:],flush=True)
    raise RuntimeError('Augmentation fit failed; preserve exact state and diagnose')
