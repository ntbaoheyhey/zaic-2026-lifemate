"""Independently verify saved scheduling/source diagnostics, without selection changes."""
import argparse
import ast
import hashlib
import json
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('inspection', type=Path)
work = parser.parse_args().inspection.resolve()
assert work.is_relative_to(repo / 'work/v27')
source = load(work / 'summary.json')
assert not source['claims_mutated'] and not source['selection_changed']
evidence = {str((work / 'summary.json').relative_to(repo)): sha(work / 'summary.json')}
checks = []
expected = {'v27b-s3-p50-p0-03': 'v27b-s3-p50-p0-02',
            'v27b-s3-p30-p1-03': 'v27b-s3-p30-p1-02',
            'v27b-s2pre-p50-p0-02': 'v27b-s2pre-p50-p0-01'}
assert {pair['queued']['job']: pair['original']['job'] for pair in source['pairs']} == expected
for pair in source['pairs']:
    kind = pair['kind']
    plans, codes, metadata = [], [], []
    for role in ('queued', 'original'):
        item = pair[role]; job = item['job']
        launch = repo / 'outputs/kaggle' / job / 'launch'
        review_path = repo / 'outputs/handoff/v22/C' / (f'v27C-{kind}-rescue-plans-v279.json' if role == 'queued' else f'v27C-{kind}-parity-plans-v278.json')
        review = load(review_path)
        assert review['verdict'] == 'GO'
        checked = next(row for row in review['jobs'] if row['job'] == job)
        assert sha(launch / 'plan.local.json') == checked['plan_sha256'] == item['plan_sha256']
        assert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256'] == item['notebook_sha256']
        plan = load(launch / 'plan.local.json')
        assert plan['source_commit'] == review['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
        code = ''.join(load(launch / 'kernel/notebook.ipynb')['cells'][0]['source'])
        node = next(node for node in ast.parse(code).body if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'plan')
        assert ast.literal_eval(node.value) == plan
        assert repr(plan) in code
        codes.append(code.replace(repr(plan), 'PLAN_PLACEHOLDER', 1))
        plans.append(plan)
        meta_path = work / (job + '.metadata.json')
        assert sha(meta_path) == item['metadata_sha256']
        meta = load(meta_path)
        assert meta['currentVersionNumber'] == 1 and meta['isPrivate'] and meta['enableGpu']
        metadata.append(meta)
        for path in (review_path, launch / 'plan.local.json', launch / 'kernel/notebook.ipynb', meta_path):
            evidence[str(path.relative_to(repo))] = sha(path)
    assert {key for key in plans[0].keys() | plans[1].keys() if plans[0].get(key) != plans[1].get(key)} == {'job'}
    assert codes[0] == codes[1]
    for field in ('datasetDataSources', 'kernelDataSources'):
        assert set(metadata[0][field]) == set(metadata[1][field])
    assert not pair['original_output_metrics_read'] and not pair['selection_changed'] and not pair['new_job_started']
    assert not (repo / 'outputs/kaggle' / pair['original']['job'] / 'collected').exists()
    checks.append({'queued_job': pair['queued']['job'], 'original_job': pair['original']['job'],
                   'source_and_notebook_equal_except_job': True,
                   'saved_remote_observations': {role: {key: pair[role][key] for key in ('status', 'time')} for role in ('queued', 'original')}})
target = repo / 'outputs/handoff/v22/C/v27C-queued-selection-inspection-v279.json'
assert not target.exists()
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'separate_checker': True,
          'scope': 'Saved source/metadata equivalence diagnostics only; provider status is a dated observation',
          'checks': checks, 'evidence_sha256': evidence, 'original_output_metrics_read': False,
          'selection_changed': False, 'new_launch_approved': False, 'full_parity_approved': False, 'image_approved': False}
with target.open('x') as stream:
    json.dump(report, stream, indent=2); stream.write('\n')
print(json.dumps({'verdict': report['verdict'], 'pairs': len(checks), 'evidence_files': len(evidence),
                  'selection_changed': False, 'full_parity_approved': False, 'image_approved': False}))
