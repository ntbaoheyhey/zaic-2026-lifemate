"""Seal the I08 repaired transport without changing its measured comparison."""
import base64, hashlib, json, lzma
from pathlib import Path
oldjob = Path('kaggle/jobs/v20-i08-merge-b-01')
job = Path('kaggle/jobs/v20-i08-merge-b-02')
assert not job.exists()
sha = lambda b: hashlib.sha256(b).hexdigest()
oldraw = (oldjob/'plan.local.json').read_bytes()
old = json.loads(oldraw)
plan = json.loads(oldraw)
plan['job'] = job.name
config_key = 'bundle/config.json'
config = json.loads(base64.b64decode(plan['files'][config_key]))
config['job'] = job.name
content = json.dumps(config).encode()
plan['files'][config_key] = base64.b64encode(content).decode()
plan['pins'][config_key] = sha(content)
assert all(v == plan['files'][k] for k,v in old['files'].items() if k != config_key)
assert plan['adapter_sha256'] == old['adapter_sha256'] and plan['base_pins'] == old['base_pins']
raw = json.dumps(plan).encode()
packed = lzma.compress(raw, preset=6)
notebook = json.loads((oldjob/'kernel/notebook.ipynb').read_text())
code = ''.join(notebook['cells'][0]['source'])
oldpack = base64.b64encode(lzma.compress(oldraw,preset=6)).decode()
assert oldpack in code and sha(oldraw) in code
code = code.replace(oldpack,base64.b64encode(packed).decode()).replace(sha(oldraw),sha(raw))
compile(code, 'i08-repaired-bootstrap', 'exec')
notebook['cells'][0]['source'] = code.splitlines(keepends=True)
(job/'kernel').mkdir(parents=True)
(job/'input').mkdir()
(job/'plan.local.json').write_bytes(raw)
(job/'kernel/notebook.ipynb').write_text(json.dumps(notebook))
(job/'input/fit-plan.lzma').write_bytes(packed)
worker = (oldjob/'input/fit-worker.py').read_bytes()
(job/'input/fit-worker.py').write_bytes(worker)
pre = json.loads((oldjob/'preflight.json').read_text())
pre.update(job=job.name, plan_sha256=sha(raw), notebook_sha256=sha((job/'kernel/notebook.ipynb').read_bytes()),
           attempt=2, repair='Private hash-identical dataset replaces rejected B03 kernel attachment')
(job/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
preflight = Path('work/v208-i08/preflight.py').read_text().replace("v20-i08-merge-b-01",job.name)
Path('work/v208-i08/preflight_dataset_retry.py').write_text(preflight)
print(json.dumps({'job':job.name,'changed_bundle_files':[config_key],'adapter_unchanged':True,'worker_unchanged':True,'cap_hours':0.75}))
