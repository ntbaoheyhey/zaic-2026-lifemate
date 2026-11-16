"""Preserve terminal CPU attempt two before the diagnosed resource-only retry."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now, sha
from v22_results import append_results

root = Path('outputs/release/v24-solution1-c21-013')
dest = root / 'cpu-smoke-memory-retry/attempt2'
stamp = now().isoformat()
prior = load(root / 'finish-watch.json')
assert prior['status'] == 'STOPPED_NEEDS_REVIEW'
try:
    os.kill(prior['pid'], 0)
except ProcessLookupError:
    pass
else:
    raise RuntimeError('Preserve the prior live continuation')
assert not dest.exists()
assert not Path('outputs/handoff/mac-model.lockdir').exists()
assert not subprocess.check_output(['docker', 'ps', '-q'], text=True).strip()
assert not (BUS / 'v24B-B11.done').exists() and not (BUS / 'v24B-B12.done').exists()
assert load(root / 'cpu3-vm-memory-adjustment.json')['status'] == 'RESTORED'
settings = load(Path.home() / 'Library/Group Containers/group.com.docker/settings-store.json')
assert settings.get('MemoryMiB') == 24576 and settings.get('SwapMiB') is None
assert shutil.disk_usage(root).free / 2**30 >= 95
container = 'lifemate-v24-solution1-c21-013-cpu3'
ci = json.loads(subprocess.check_output(['docker', 'inspect', container], text=True))[0]
assert not ci['State']['Running'] and ci['State']['OOMKilled']
assert ci['Image'] == prior['image_id']
with locked(BUS / 'B-NOW.md'):
    lines = (BUS / 'B-NOW.md').read_text().splitlines()
    lines[3] = 'Current action: preserve terminal CPU OOM attempt2, then same-image CPU smoke attempt3 at32GiB/8GiB swap.'
    lines[5] = 'No collector or live continuation;attempt2 terminal/restored;third CPU attempt authorized.'
    lines[6] = 'Image/runtime/full634 PASS;CPU3 attempt2 FAILED OOM;export blocked;B11/B12 not DONE.'
    lines[-1] = 'Updated: ' + stamp
    (BUS / 'B-NOW.md').write_text('\n'.join(lines) + '\n')
dest.mkdir()
atomic_json(dest / 'container-inspect.json', ci)
paths = ['cpu3', 'cpu3.log', 'cpu3-run.json', 'cpu3-vm-memory-adjustment.json',
         'finish-watch.json', 'finish-runtime.log', 'finish-vm_prepare.log',
         'finish-smoke.log', 'finish-vm_restore.log',
         'continuation-payloadfix-20261115T055522.log']
if (root / 'cpu3-kit.log').exists():
    paths.append('cpu3-kit.log')
assert all((root / name).exists() for name in paths)
for name in paths:
    shutil.move(str(root / name), str(dest / name))
subprocess.run(['docker', 'rename', container, container + '-oom28g'], check=True)
files = {str(p.relative_to(dest)): sha(p) for p in dest.rglob('*') if p.is_file()}
atomic_json(dest / 'preservation.json', {
    'time': stamp, 'status': 'TERMINAL_FAILED_ATTEMPT_PRESERVED',
    'container': container + '-oom28g', 'files_sha256': files,
    'original_VM_restored': True,
})
traces = [json.loads(x) for x in (dest / 'cpu3/submission.traces.jsonl').read_text().splitlines()]
assert len(traces) == 3
result = {
    'session': 'B', 'time': stamp, 'model': 'F5-c1646 alpha1 + W-PL all5036e4',
    'checkpoint': 'F5-c1646', 'metric': 's1_cpu_smoke', 'value': 'FAIL_OOM',
    'job': 'v24b-s1-c21-013-cpu3-attempt2', 'samples': 3,
    'successful_samples': sum(not (t.get('execution_error') or t.get('timed_out')) for t in traces),
    'execution_errors': sum(bool(t.get('execution_error')) for t in traces),
    'timeouts': sum(bool(t.get('timed_out')) for t in traces),
    'elapsed_seconds': [t['elapsed_seconds'] for t in traces],
    'vm_memory_mib': 28672, 'vm_swap_mib': 4096,
    'container_OOMKilled': ci['State']['OOMKilled'],
    'container_exit_code': ci['State']['ExitCode'], 'image_id': prior['image_id'],
    'source_commit': prior['source_commit'], 'receipt': str(dest / 'preservation.json'),
    'receipt_sha256': sha(dest / 'preservation.json'), 'VM_restored': True,
    'tar_export_allowed': False,
}
append_results(BUS / 'RESULTS.jsonl', [result])
with locked(BUS / 'B2C.json'):
    data = load(BUS / 'B2C.json')
    data['s1_cpu_smoke_resource_blocker'].update(
        time=stamp, status='ATTEMPT2_TERMINAL_PRESERVED_RETRY3_READY', terminal_result=result,
        retry_driver='work/v24b-c21-013/finish-verified-s1-cpu32.py',
    )
    atomic_json(BUS / 'B2C.json', data)
with (root / 'STATE.md').open('a') as stream:
    stream.write('\n' + stamp + ': attempt2 terminal FAIL_OOM; 2/3 successful, one worker_exit, no timeout. '
                 'Terminal container OOMKilled=true, exit0. Original24GiB VM settings restored and live-verified. '
                 'Full attempt preserved under cpu-smoke-memory-retry/attempt2; stopped container renamed -oom28g. '
                 'Attempt3 will run same image/inputs/watchdog at32GiB RAM/8GiB swap, then restore. '
                 'No collector or GPU launch.\n')
print(json.dumps({'status': 'PRESERVED_READY_TO_START_ATTEMPT3', 'failed_result': result,
                  'free_gib': shutil.disk_usage(root).free / 2**30}))
