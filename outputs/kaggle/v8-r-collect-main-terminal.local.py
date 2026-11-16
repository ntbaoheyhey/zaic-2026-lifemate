import importlib.util
import json
import sys
from pathlib import Path

job = sys.argv[1]
assert job in {'v8-r-main-merge-s1-01', 'v8-r-main-common-s2-01'}
root = Path('outputs/kaggle') / job
state = json.loads(Path('outputs/train-state.json').read_text())
entry = next(j for j in state['kaggle_jobs'] if j['id'] == job)
assert not state['user_paused'] and entry['session'] == 'R'
assert entry['status'] in {'COMPLETE', 'ERROR', 'CANCELLED'}
target = root / 'results'
assert not target.exists(), 'Preserve existing downloaded output'
meta = json.loads((root / 'kernel/kernel-metadata.json').read_text())
assert meta['is_private'] is True
spec = importlib.util.spec_from_file_location('local_cli', 'outputs/kaggle/v72-b-onboard.local.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
pattern = r'(?:^|/)(?:merged-llm-fp16/(?:run|download-manifest)\.json|heldout-result/(?:run|summary)\.json|[^/]+\.log)$'
r = m.cli(entry['account'], ['kernels', 'output', meta['id'], '-p', str(target), '--file-pattern', pattern, '--page-size', '200', '--quiet'], root / 'collect-main-terminal.local.log')
assert r.returncode == 0, 'Inspect private collection log; do not overwrite output'
print(json.dumps({'job':job,'account':entry['account'],'status':entry['status'],'files':[str(p.relative_to(target)) for p in target.rglob('*') if p.is_file()]}))
