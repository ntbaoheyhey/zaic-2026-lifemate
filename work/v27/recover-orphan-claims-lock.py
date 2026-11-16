"""Remove an empty orphan claims lock only after proving no Python owner lives."""
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
lock = root / 'outputs/handoff/kaggle-claims.lockdir'
rows = subprocess.check_output(['ps', '-axo', 'pid=,comm='], text=True).splitlines()
owners = []
unrelated = []
for row in rows:
    pid, command = row.strip().split(None, 1)
    if int(pid) != os.getpid() and re.search(r'(python|kaggle)', command, re.I):
        cwd = subprocess.check_output(['lsof', '-a', '-p', pid, '-d', 'cwd', '-Fn'], text=True)
        directories = [line[1:] for line in cwd.splitlines() if line.startswith('n')]
        assert len(directories) == 1
        if 'zaic' not in directories[0] and 'lifemate' not in directories[0].lower():
            unrelated.append(int(pid))
        else:
            owners.append({'pid': int(pid), 'command': command})
assert not owners, owners
assert lock.is_dir() and not any(lock.iterdir())
receipt = {'time': datetime.now().astimezone().isoformat(),
           'lock_mtime': lock.stat().st_mtime, 'live_python_owners': owners,
           'unrelated_python_pids_excluded_by_cwd': unrelated,
           'diagnosis': 'Prior local launchers ended; empty lock remained. Two collectors timed out without mutation.'}
out = root / 'work/v27/orphan-claims-lock-1824.json'
assert not out.exists()
out.write_text(json.dumps(receipt, indent=2) + '\n')
lock.rmdir()
print(json.dumps({'empty_orphan_lock_removed': True, 'receipt': str(out.relative_to(root))}))
