import csv
import json
import pathlib
import shlex
import subprocess

root = pathlib.Path.cwd()
out = root / 'outputs/cleanup/2026-11-08'
path = out / 'outside-top15.json'
items = json.loads(path.read_text())
kit = pathlib.Path.home() / 'Downloads/train+public_test'
size = int(subprocess.check_output(['du', '-sk', str(kit)], text=True).split()[0]) * 1024
for item in items:
    if item['path'] == str(pathlib.Path.home() / 'Downloads'):
        item['bytes'] -= size
        item['path'] += ' (excluding protected train+public_test)'
items.sort(key=lambda item: item['bytes'], reverse=True)
path.write_text(json.dumps(items, indent=2) + '\n')
items = json.loads((out / 'user-decisions.json').read_text())
for item in items:
    if item['path'].startswith('outputs/kaggle/'):
        item['command'] = 'python3 outputs/cleanup/2026-11-08/delete_retired_audio.py --confirmed-retired ' + shlex.quote(item['path'])
(out / 'user-decisions.json').write_text(json.dumps(items, indent=2) + '\n')
with (out / 'user-decisions.tsv').open('w') as handle:
    writer = csv.DictWriter(handle, fieldnames=['path', 'bytes', 'reason', 'command'], delimiter='\t')
    writer.writeheader()
    writer.writerows(items)
print('Outside inventory excludes competition data; decision commands prepared.')
