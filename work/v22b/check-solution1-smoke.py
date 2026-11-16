"""Observe the existing CPU smoke; stop only this attempt on a confirmed failure."""
import datetime
import json
import subprocess
from pathlib import Path

root = Path('outputs/release/v22-solution1')
traces = root / 'cpu3/submission.traces.jsonl'
rows = [json.loads(line) for line in traces.read_text().splitlines()] if traces.exists() else []
report = {'time': datetime.datetime.now().astimezone().isoformat(),
          'completed': len(rows), 'total': 3,
          'errors': sum(bool(row.get('execution_error')) for row in rows),
          'timeouts': sum(bool(row.get('timed_out')) for row in rows)}
receipt = root / 'cpu3-receipt.json'
if receipt.exists():
    report.update(status=json.loads(receipt.read_text())['status'])
else:
    name = 'lifemate-v22-solution1-cpu3'
    inspected = json.loads(subprocess.check_output(['docker', 'inspect', name], text=True))[0]
    report['status'] = inspected['State']['Status']
    if report['status'] == 'running':
        events = subprocess.check_output(['docker', 'exec', name, 'cat',
                                         '/sys/fs/cgroup/memory.events'], text=True)
        report['oom_kills'] = int(dict(line.split() for line in events.splitlines())['oom_kill'])
        memory = subprocess.check_output(['docker', 'exec', name, 'cat', '/proc/meminfo'], text=True)
        report['vm_memory'] = {line.split(':')[0]: line.split(':')[1].strip()
                               for line in memory.splitlines()
                               if line.split(':')[0] in ('MemAvailable', 'SwapTotal', 'SwapFree')}
        if report['errors'] or report['timeouts'] or report['oom_kills']:
            subprocess.run(['docker', 'stop', '--timeout', '5', name], check=True,
                           stdout=subprocess.DEVNULL)
            report['status'] = 'STOPPED_OWN_FAILED_SMOKE'
            (root / 'cpu3-attempt02-failfast.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report), flush=True)
