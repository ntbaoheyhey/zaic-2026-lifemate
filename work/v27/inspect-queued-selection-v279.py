"""Read exact queue/start and source evidence without output metrics or launches."""
import ast
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo / path) for path in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1', 'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata

load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
claims = {item['job']: item for item in load(repo / 'outputs/handoff/kaggle-claims.json')['claims']}
owned = load(repo / 'outputs/handoff/v22/LANES.json')['lanes']['A']['accounts']
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
dest = repo / 'work/v27' / ('queued-selection-inspection-' + stamp.strftime('%Y%m%dT%H%M%S'))
dest.mkdir()
pairs = [('S3', 'v27b-s3-p50-p0-03', 'v27b-s3-p50-p0-02'),
         ('S3', 'v27b-s3-p30-p1-03', 'v27b-s3-p30-p1-02'),
         ('S2', 'v27b-s2pre-p50-p0-02', 'v27b-s2pre-p50-p0-01')]
reports = []
for kind, queued, original in pairs:
    assert not (repo / 'outputs/kaggle' / original / 'collected').exists()
    assert not (repo / 'outputs/handoff/v22/C' / ('v27C-' + original + '.json')).exists()
    plans, codes, remote = [], [], []
    for job in (queued, original):
        claim = claims[job]
        assert claim['account'] in owned and claim['session'] == 'V27'
        launch = repo / 'outputs/kaggle' / job / 'launch'
        plan = load(launch / 'plan.local.json')
        code = ''.join(load(launch / 'kernel/notebook.ipynb')['cells'][0]['source'])
        assignments = [node for node in ast.parse(code).body if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'plan']
        assert len(assignments) == 1 and ast.literal_eval(assignments[0].value) == plan
        normalized = code.replace(repr(plan), 'PLAN_PLACEHOLDER', 1)
        assert normalized != code
        plans.append(plan); codes.append(normalized)
        api = authenticate(repo, claim['account'])
        status = api.kernels_status(claim['kernel_slug'])
        with api.build_kaggle_client() as client:
            detail = metadata(client, {'kind': 'kernels', 'ref': claim['kernel_slug']})
        assert detail['currentVersionNumber'] == claim['notebook_version'] == 1
        assert detail['isPrivate'] and detail['enableGpu']
        detail_path = dest / (job + '.metadata.json')
        with detail_path.open('x') as stream:
            json.dump(detail, stream, indent=2, default=str); stream.write('\n')
        remote.append({'job': job, 'account': claim['account'], 'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
                       'status': str(status.status).split('.')[-1], 'submitted_at': claim['submitted_at'],
                       'first_running_observed_at': claim.get('first_running_observed_at'),
                       'plan_sha256': sha(launch / 'plan.local.json'), 'notebook_sha256': sha(launch / 'kernel/notebook.ipynb'),
                       'metadata_sha256': sha(detail_path), 'datasets': detail['datasetDataSources'],
                       'kernels': detail['kernelDataSources']})
    differing = {key: [plans[0].get(key), plans[1].get(key)] for key in plans[0].keys() | plans[1].keys() if plans[0].get(key) != plans[1].get(key)}
    report = {'kind': kind, 'queued': remote[0], 'original': remote[1], 'differing_plan_fields': differing,
              'notebook_code_equal_except_plan': codes[0] == codes[1],
              'same_private_inputs': set(remote[0]['datasets']) == set(remote[1]['datasets']) and set(remote[0]['kernels']) == set(remote[1]['kernels']),
              'source_commit': plans[0]['source_commit'], 'original_source_commit': plans[1]['source_commit'],
              'qualified_release_sha256': plans[0]['qualified_release_sha256'],
              'original_qualified_release_sha256': plans[1]['qualified_release_sha256'],
              'original_output_metrics_read': False, 'selection_changed': False, 'new_job_started': False}
    reports.append(report)
    with (dest / (kind + '-' + plans[0]['mode'] + '.json')).open('x') as stream:
        json.dump(report, stream, indent=2); stream.write('\n')
    print(json.dumps({'kind': kind, 'queued_job': queued, 'queued_status': remote[0]['status'],
                      'original_job': original, 'original_status': remote[1]['status'],
                      'differing_fields': list(differing), 'code_equal_except_plan': codes[0] == codes[1],
                      'private_inputs_equal': report['same_private_inputs']}), flush=True)
with (dest / 'summary.json').open('x') as stream:
    json.dump({'time': stamp.isoformat(), 'pairs': reports, 'claims_mutated': False, 'selection_changed': False}, stream, indent=2); stream.write('\n')
print(json.dumps({'evidence': str(dest.relative_to(repo)), 'output_metrics_read': False, 'selection_changed': False}), flush=True)
