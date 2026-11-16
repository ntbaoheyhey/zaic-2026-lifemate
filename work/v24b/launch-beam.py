"""Push the preregistered held-out decode pilot after B4 releases its account."""
import json
from pathlib import Path
from kaggle_common import BUS, authenticate, atomic_json, launch, load, locked, metadata, now, sha

job = 'v24b-wpl-beam534-01'
plan = load(Path('kaggle/jobs') / job / 'cpu-preflight.json')
assert plan['status'] == 'CPU_PREPARED'
assert plan['notebook_sha256'] == sha(Path('kaggle/jobs') / job / 'kernel/notebook.ipynb')
assert all(sha(name) == value for name, value in plan['source_sha256'].items())
assert now().isoformat() < '2026-11-14T18:00:00+07:00'
assert (BUS / 'v23B-B4.done').exists(), 'Collect the existing public job first'
api, owner = authenticate('acc20')
datasets = load('kaggle/jobs/v23b-wpl-low-lr-pilot-01/kernel/kernel-metadata.json')['dataset_sources']
with api.build_kaggle_client() as client:
    assert metadata(client, {'kind': 'kernels', 'ref': plan['model_kernel']})['isPrivate']
    for dataset in datasets:
        assert metadata(client, {'kind': 'datasets', 'ref': dataset})['isPrivate']
with locked(BUS / 'B-NOW.md'):
    path = BUS / 'B-NOW.md'; lines = path.read_text().splitlines()
    lines[6] = 'Beam INTENT acc20:heldoutWPL e4;534paired greedy/beam5;30min wall<=1physicalGPUh;local C quality+separate T4 gate.'
    lines[-1] = 'Updated: ' + now().isoformat(); path.write_text('\n'.join(lines) + '\n')
slug = launch('acc20', job, api, owner, gpu=True, kernels=[plan['model_kernel']],
              datasets=datasets, seconds=1800,
              note='v24-B B10 paired heldout WPL4502 e4 ASR_DEV534 greedy/beam5;oneGPU/process;30min cap<=1physicalGPUh;no optimization/test labels;CER or literal-argument improvement with no empty rise AND <=14 full-sample T4 deadlines required. No public file on quality alone.')
with locked(BUS / 'B2A.json'):
    path = BUS / 'B2A.json'; doc = load(path)
    doc['beam_pilot'].update(status='RUNNING', kernel_slug=slug, time=now().isoformat())
    atomic_json(path, doc)
with locked(BUS / 'B-NOW.md'):
    path = BUS / 'B-NOW.md'; path.write_text(path.read_text().replace('Beam INTENT', 'Beam RUNNING'))
print(json.dumps({'job': job, 'kernel_slug': slug, 'status': 'RUNNING'}))
