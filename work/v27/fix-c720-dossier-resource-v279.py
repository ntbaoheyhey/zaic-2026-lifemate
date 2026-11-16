"""Make one diagnosed dossier continuation; preserve failed producer and output."""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
raw = (root / 'work/v27/complete-c720-dossier-v279.py').read_text()
raw = raw.replace("out = BASE / 'dossier-complete-v279'", "out = BASE / 'dossier-complete-v279-r02'")
start = raw.index("api = authenticate(ROOT, 'acc4')")
end = raw.index('shutil.copytree(prior, out)', start)
raw = raw[:start] + '''saved_metadata = load(BASE / 'dossier-complete-v279/receipts' / JOB / 'remote-resources.json')
kernel, resources_meta = saved_metadata['kernel'], saved_metadata['resources']
assert kernel['isPrivate'] and kernel['currentVersionNumber'] == 1
assert saved_metadata['observing_account'] == 'acc4' and not saved_metadata['B_files_written']
''' + raw[end:]
old = "        for name, pin in pins.items():\n            assert sha(ROOT / 'outputs/kaggle/v26a-g1d-final-01/collected' / name) == pin"
new = "        resume = load(ROOT / 'outputs/kaggle/v26a-g1d-final-01/collected/fit/checkpoints/c00000720/resume-receipt.json')\n        for name, pin in pins.items():\n            if name.startswith(prefix + 'adapter/'):\n                assert resume['files_sha256'][name.removeprefix(prefix)] == pin\n            else:\n                assert sha(ROOT / 'outputs/kaggle/v26a-g1d-final-01/collected' / name) == pin"
assert raw.count(old) == 1
raw = raw.replace(old, new)
target = root / 'work/v27/complete-c720-dossier-v279-r02.py'
assert not target.exists()
target.write_text(raw)
print('Prepared diagnosed remote-resource membership continuation; no producer executed.')
