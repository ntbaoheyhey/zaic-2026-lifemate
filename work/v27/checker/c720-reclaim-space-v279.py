"""Independently constrain the trim command and verify preserved image/archive state."""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
folder = root / 'work/v27/c720-docker-reclaim-v279'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
load = lambda p: json.loads(p.read_text())
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['plan', 'result'])
mode = parser.parse_args().mode
plan = load(folder / 'plan.json')
pin = 'sha256:8b26e45c51632fd78131f3bddca76122bebc1dd8376f16dd26f769c7f33121fd'
assert plan['helper_digest'] == pin
assert plan['command'] == ['docker', 'run', '--rm', '--network', 'none', '--privileged', '--pid=host', 'docker/desktop-reclaim-space@' + pin]
assert sha(root / plan['official_doc']) == plan['official_doc_sha256']
assert 'docker/desktop-reclaim-space' in (root / plan['official_doc']).read_text()
assert sha(folder / 'before.json') == plan['before_sha256']
assert sha(folder / 'helper-inspect.json') == plan['helper_inspect_sha256']
helper, = load(folder / 'helper-inspect.json')
live, = json.loads(subprocess.check_output(['docker', 'image', 'inspect', pin], text=True, timeout=30))
assert live['Id'] == helper['Id'] == pin
assert live['Config'] == helper['Config'] and live['RootFS'] == helper['RootFS']
assert helper['Config']['Entrypoint'] == ['/usr/bin/nsenter1', '/sbin/fstrim', '/var/lib/docker']
assert helper['Config'].get('Cmd') is None and helper['Size'] == 149062
before = load(folder / 'before.json')
assert len(before['archives']) >= 3 and not before['running_containers']
assert all(pin in before['images'] for pin in (
    'sha256:59895c18a4a648bb5285d15b35ada03797b84218e4781e9c9b5a39729d607480',
    'sha256:86865bc6c4dc42f1a7c3da9e729efb9f207bd8c212dc9b64dabaf863072f2fcb',
    'sha256:b5be4d93125f037c4781fb4684222e27a3cd1bf6fd907e1ba8588855bc12f817'))
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'separate_checker': True, 'plan_sha256': sha(folder / 'plan.json'),
          'scope': 'One official free-block trim only; no cleanup deletion or build/image approval.'}
if mode == 'result':
    execution = load(folder / 'execution.json')
    after = load(folder / 'after.json')
    assert execution['returncode'] == 0 and execution['command'] == plan['command']
    assert execution['plan_sha256'] == sha(folder / 'plan.json')
    assert execution['log_sha256'] == sha(folder / 'execution.log')
    assert execution['after_sha256'] == sha(folder / 'after.json')
    assert before['images'] == after['images'] and before['archives'] == after['archives']
    assert not after['running_containers'] and not (root / 'outputs/handoff/disk-cleanup.lockdir').exists()
    report.update(scope='Observed storage outcome and unchanged image IDs/layers/tags/archive stat tuples only; no build/image approval.',
                  free_before_gib=before['free_bytes'] / 2**30, free_after_gib=after['free_bytes'] / 2**30,
                  measured_free_delta_gib=(after['free_bytes'] - before['free_bytes']) / 2**30,
                  raw_allocation_delta_gib=(before['docker_raw_allocated_bytes'] - after['docker_raw_allocated_bytes']) / 2**30,
                  images_preserved=len(after['images']), archives_preserved=len(after['archives']))
target = folder / ('plan-check.json' if mode == 'plan' else 'result-check.json')
with target.open('x') as f:
    json.dump(report, f, indent=2)
    f.write('\n')
print(json.dumps(report))
