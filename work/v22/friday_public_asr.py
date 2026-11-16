"""Resolve B's selected public ASR and its private, pinned source."""
import base64
import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve(bus=None):
    from v208_public_worker import ASR_METADATA_NAMES

    bus = load('outputs/handoff/v22/B2A.json') if bus is None else bus
    selected = bus.get('asr_final') or bus['asr_for_eval']
    claims = load('outputs/handoff/kaggle-claims.json')['claims']
    if selected['name'] == 'ASR2':
        plan = load('kaggle/jobs/v22a-c2-c1178-public-p0-01/plan.local.json')
        spec = json.loads(base64.b64decode(plan['files']['spec.json']))
        pins = spec['asr_sha256']
        files = {name: base64.b64decode(plan['files']['asr/' + name])
                 for name in pins if name in ASR_METADATA_NAMES}
        attachment = load('outputs/kaggle/v21-c2-c1178-a152-01/launch/attachment.private.json')
        kernel = next(ref for ref in attachment['kernelDataSources'] if 'asr2' in ref)
        identities = load('work/v208-accounts-14-15/identities.private.json')
        account = next(r['account'] for r in identities if r['username'] == kernel.split('/')[0])
        source = {'kernel': kernel, 'account': account, 'version': 1,
                  'evidence_pattern': r'^asr-lora-result/run[.]json$',
                  'evidence_sha256': None}
        kind = 'qwen'
    else:
        pins = selected['files_sha256']
        kind = selected['kind']
        metadata = Path(selected['metadata_path'])
        exported = load(metadata / 'export.json')
        assert exported['files_sha256'] == pins
        assert exported['name'] == selected['name'] and exported['kind'] == kind
        if 'epoch' in selected:
            assert exported.get('epoch', exported.get('epochs')) == selected['epoch']
        files = {name: (metadata / name).read_bytes()
                 for name in pins if name in ASR_METADATA_NAMES}
        kernel = selected.get('kernel_slug') or selected['kaggle_slug']
        claim = next(c for c in claims if c['kernel_slug'] == kernel)
        assert claim['status'] in {'done', 'failed'}
        if selected.get('source_type') == 'private_dataset':
            dataset = selected['dataset_slug']
            assert dataset.split('/')[0] == kernel.split('/')[0]
            assert selected['dataset_version'] == 1
            source = {'dataset': dataset, 'account': claim['account'],
                      'version': selected['dataset_version'],
                      'evidence_file': 'config.json',
                      'evidence_sha256': pins['config.json'],
                      'export_receipt_sha256': sha(metadata / 'export.json')}
        else:
            import re
            source = {'kernel': kernel, 'account': claim['account'],
                      'version': selected['notebook_version'],
                      'evidence_pattern': '^' + re.escape(selected['model_subdirectory'] + '/export.json') + '$',
                      'evidence_sha256': sha(metadata / 'export.json')}
    assert kind in {'qwen', 'whisper'}
    for name, content in files.items():
        assert Path(name).name == name and hashlib.sha256(content).hexdigest() == pins[name]
    return {'name': selected['name'], 'kind': kind, 'pins': pins,
            'metadata': files, 'source': source}
