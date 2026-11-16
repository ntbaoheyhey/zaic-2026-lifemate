"""Raw metadata bindings for W4b checkpoint reproduction; no model bodies."""
import copy
import sys
from common import ROOT, HERE, REGISTRY, job, load, sha, runtime
from collect_merge import raw_contract
from parity_contract import decode

sys.path.append(str(ROOT / '.worktrees/ship/scripts'))
PRIOR = ROOT / 'outputs/release/v27-g1d-c720/training-dossier-v279'
TRAIN = ROOT / 'outputs/kaggle/v26a-g1d-final-01'
BUS = ROOT / 'outputs/handoff/v22'


def ancestry():
    review = load(BUS / 'C/v27C-c720-training-dossier-v279.json')
    assert review['verdict'] == 'GO' and review['separate_checker']
    assert sha(PRIOR / 'draft.json') == review['draft_sha256']
    assert sha(PRIOR / 'manifest.json') == review['manifest_sha256']
    stages = copy.deepcopy(load(PRIOR / 'draft.json')['stages'])
    assert len(stages) == 13 and stages[-1]['id'] == 'v26a-g1d-final-01'
    return stages


def selected_parents(key, spec):
    assert key in ('s81', 's82', 's83')
    specs = runtime().parent_specs(spec)
    counts = REGISTRY[key]['counts']
    assert len(specs) == len(counts)
    collection = load(TRAIN / 'collected/collection.json')
    assert collection['remote_status'] == 'COMPLETE' and collection['notebook_version'] == 1
    result = []
    for count, parent in zip(counts, specs, strict=True):
        assert parent['job'] == 'v26a-g1d-final-01' and parent['alpha'] == 1
        name = 'c' + str(count).zfill(8)
        prefix = 'fit/checkpoints/' + name + '/'
        folder = TRAIN / 'collected' / prefix
        record = load(folder / 'training.json')
        resume = load(folder / 'resume-receipt.json')
        assert record['state']['sources_seen'] == count and record['state']['skips'] == 0
        assert resume['fingerprint'] == record['state']['fingerprint']
        assert record['adapter_sha256'] == parent['adapter_sha256']
        assert sha(folder / 'training.json') == parent['checkpoint_record_sha256']
        assert sha(folder / 'input-provenance.json') == parent['training_provenance_sha256']
        for name_, pin in parent['adapter_sha256'].items():
            assert resume['files_sha256']['adapter/' + name_] == pin
        metadata = {}
        for filename in ('training.json', 'input-provenance.json', 'resume-receipt.json'):
            pin = sha(folder / filename)
            assert collection['files_sha256'][prefix + filename] == pin
            metadata[filename] = pin
        result.append({'count': count, 'checkpoint': name, 'prefix': prefix,
                       'state': record['state'], 'spec': parent, 'metadata_sha256': metadata,
                       'outputs_sha256': {**{prefix + n: p for n, p in resume['files_sha256'].items()},
                                          prefix + 'resume-receipt.json': metadata['resume-receipt.json']}})
    return result


def export(key):
    name = job(key, 'merge'); remote = HERE / 'exports' / name
    check = load(BUS / 'C' / f'v27C-{name}-export-metadata.json')
    raw = raw_contract(name)
    assert check['verdict'] == 'GO' and check['separate_checker']
    assert all(check[k] == value for k, value in raw.items())
    plan = load(remote / 'plan.local.json')
    payload, embedded = decode(load(remote / 'notebook.ipynb'))
    assert embedded == plan
    source = load(remote / 'source/release.json')
    assert payload['release'].encode() == (remote / 'source/release.json').read_bytes()
    return remote, plan, source, payload, load(remote / 'collected/release/release.json'), raw


def stages_for(key, plan):
    stages = ancestry()
    parents = selected_parents(key, plan['spec'])
    last = stages[-1]
    last.pop('selected_checkpoint'); last.pop('selected_state')
    last['description'] = 'Exact G1d continuation from c360 to2600; select the fixed W4b trajectory checkpoints ' + ','.join(str(p['count']) for p in parents) + ' for uniform merged-weight averaging.'
    last['selected_checkpoints'] = [{k: p[k] for k in ('checkpoint', 'count', 'state')} for p in parents]
    last['output_files_sha256'] = {n: pin for p in parents for n, pin in p['outputs_sha256'].items()}
    last['receipts_sha256'] = {p['checkpoint'] + '/' + n: pin for p in parents for n, pin in p['metadata_sha256'].items()}
    return stages, parents


def export_resources(key, plan, payload, parents):
    snapshot = load(HERE / 'dossier-resources' / (key + '.json'))
    assert snapshot['kernel']['isPrivate'] and snapshot['kernel']['currentVersionNumber'] == 1
    resources = []
    for item in snapshot['resources']:
        kind, ref, meta = item['kind'], item['ref'], item['metadata']
        assert meta['isPrivate'] and meta['currentVersionNumber'] == 1
        if kind == 'datasets':
            assert [v['versionNumber'] for v in meta['versions']] == [1]
            pins = plan['asr']['files_sha256'] if 'wpl-all-inference' in ref else {payload['baseline_plan_name']: payload['baseline_plan_sha256']}
        else:
            assert kind == 'kernels' and ref.endswith('v26a-g1d-final-01')
            pins = {n: pin for p in parents for n, pin in p['outputs_sha256'].items()
                    if '/adapter/' in n or n.endswith(('/training.json', '/input-provenance.json'))}
        resources.append({'url': 'https://www.kaggle.com/' + ('datasets/' if kind == 'datasets' else 'code/') + ref + ('/versions/1' if kind == 'datasets' else ''),
                          'revision': '1', 'files_sha256': pins,
                          'instructions': 'Mount the original private version1 input and verify every selected checkpoint hash before running the recorded uniform soup export.'})
    resources.append({'url': 'https://huggingface.co/' + plan['model']['base_model'] + '/tree/' + plan['model']['base_revision'],
                      'revision': plan['model']['base_revision'], 'files_sha256': plan['spec']['base_sha256'],
                      'instructions': 'Use the exact upstream FP16 base revision with the recorded alpha1 uniform merged-weight export.'})
    return resources
