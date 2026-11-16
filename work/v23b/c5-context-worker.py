"""Kaggle-only staging for C's frozen ASR_DEV context-bias probe."""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

os.environ.update(CUDA_VISIBLE_DEVICES='0', TOKENIZERS_PARALLELISM='false', OMP_NUM_THREADS='2')
started = time.monotonic()
payload = PAYLOAD_LITERAL
stage = Path('/kaggle/temp/v23b-c5-context534')
stage.mkdir(parents=True, exist_ok=False)
work = Path('/kaggle/working')

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

for name, encoded in payload['sources'].items():
    p = stage/name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(base64.b64decode(encoded))
clips = stage/'clips.jsonl'
clips.write_bytes(base64.b64decode(payload['clips']))
for name, encoded in payload['runtime_inputs'].items():
    raw = base64.b64decode(encoded)
    assert hashlib.sha256(raw).hexdigest() == payload['request']['inputs'][name]['sha256']
    (stage/name).write_bytes(raw)
sys.path.insert(0, str(stage/'scripts'))
from v23_asr_inputs import pinned_asr_data
data, selected, mount_receipt = pinned_asr_data('/kaggle/input', payload['manifest_sha256'], list(map(json.loads, clips.read_text().splitlines())), 'ASR_DEV', stage/'train-source')
by_clip = {r['clip']:r for r in selected}
print(json.dumps({'input_mount':mount_receipt}),flush=True)
audio_root = stage/'runtime-audio'
audio_root.mkdir()
for requested in map(json.loads, clips.read_text().splitlines()):
    r = by_clip[requested['clip']]
    assert r['split'] == 'ASR_DEV' and set(requested) == {'clip', 'source_id', 'turn'}
    assert all(r[k] == v for k, v in requested.items())
    source = (data/r['audio']).resolve()
    assert source.is_relative_to(data.resolve()) and sha(source) == r['sha256']
    target = audio_root/r['clip']
    assert target.resolve().is_relative_to(audio_root.resolve())
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
receipts = [p for p in Path('/kaggle/input').rglob('export.json') if sha(p) == payload['export_sha256']]
assert len(receipts) == 1, 'Require the selected e4 inference export'
model = receipts[0].parent
for name, pin in payload['model_files'].items():
    assert sha(model/name) == pin
with (work/'install.log').open('x') as log:
    subprocess.run([sys.executable, '-m', 'pip', 'uninstall', '-y', 'torchao'], stdout=log, stderr=subprocess.STDOUT, check=False)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--only-binary=:all:', 'torch==2.11.0', 'transformers==5.13.0', 'accelerate==1.12.0', 'safetensors==0.8.0', 'huggingface-hub==1.10.1', 'tokenizers==0.22.2', 'numpy==2.1.3', 'scipy==1.17.0'], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
assert shutil.which('ffmpeg'), 'C requires installed ffmpeg'
env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(stage/'scripts'), str(stage/'src')]))
r = payload['request']
command = [sys.executable, '-u', str(stage/r['entrypoint']), '--model', str(model), '--model-sha256', r['model_sha256'], '--clips', str(clips), '--samples', str(stage/'samples.jsonl'), '--catalog', str(stage/'train_tools_catalog.json'), str(stage/'public_test_tools_catalog.json'), '--audio-root', str(audio_root), '--output', str(work/'c5-context-gpu-01'), '--flag', 'context_bias', '--paired-control', '--budget-seconds', '1740']
provenance = {'request':r['id'], 'commit':r['commit'], 'leak_check':'pass', 'gold_loaded':False, 'data_scope':'ASR_DEV534 inference only', 'clips_sha256':sha(clips), 'model_sha256':r['model_sha256'], 'source_sha256':{name:sha(stage/name) for name in payload['sources']}, 'input_mount':mount_receipt, 'command':command}
(work/'input-provenance.json').write_text(json.dumps(provenance, indent=2)+'\n')
with (work/'probe.log').open('x') as log:
    result = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=max(1, int(1740-(time.monotonic()-started))), check=False)
(work/'wall-result.json').write_text(json.dumps({'returncode':result.returncode, 'elapsed':time.monotonic()-started})+'\n')
assert result.returncode == 0, 'Inspect bounded probe log; partial variants cannot pass'
metrics = json.loads((work/'c5-context-gpu-01/metrics.json').read_text())
assert metrics['gold_labels_loaded'] is False and all(metrics[v]['clips'] == 534 for v in ['off','context_bias'])
print(json.dumps({'status':'COMPLETE', 'request':r['id'], 'clips':534, 'variants':2, 'wall_seconds':metrics['wall_seconds']}), flush=True)
