import json,re,shutil,subprocess,tarfile
from pathlib import Path
from autopilot_state import atomic_write
from kaggle_preflight import preflight
for job in ['v8-r-main-merge-fp16-02','v8-r-main-common48-01']:
 root=Path('outputs/kaggle')/job;tracked=Path('kaggle/jobs')/job
 if 'common48' in job:
  notebook=json.loads((tracked/'notebook.ipynb').read_text())
  cell,n=re.subn(r'remaining = max\(1, \d+ - \(time\.monotonic\(\) - started\)\)', 'remaining = max(1, 3600 - (time.monotonic() - started))',''.join(notebook['cells'][1]['source']))
  assert n==1
  notebook['cells'][1]['source']=cell.splitlines(keepends=True);atomic_write(tracked/'notebook.ipynb',notebook)
 subprocess.run(['../../.venv/bin/ruff','format',str(tracked)],check=True)
 (root/'kernel').mkdir();(root/'upload').mkdir()
 for name in ['notebook.ipynb','kernel-metadata.json']:shutil.copy2(tracked/name,root/'kernel'/name)
 shutil.copy2(tracked/'dataset-metadata.json',root/'upload/dataset-metadata.json')
 with tarfile.open(root/'upload/training.tar.gz','w:gz',compresslevel=3) as archive:
  for p in sorted((root/'portable').iterdir()):archive.add(p,arcname=p.name)
 report=preflight(root/'kernel/notebook.ipynb',root/'upload');assert len(report['layouts'])==4 and all(r['passed'] for r in report['layouts'])
 atomic_write(root/'preflight.json',report)
 print(json.dumps({'job':job,'preflight_layouts':4,'payload_bytes':(root/'upload/training.tar.gz').stat().st_size}),flush=True)
launcher=Path('outputs/kaggle/v8-r-main-export-launch.local.py').read_text()
a=launcher.index('MODES = {');b=launcher.index('assert JOB in MODES')
launcher=launcher[:a]+'''MODES = {
    'v8-r-main-merge-fp16-02': ('main-merge-full', 3600, 'v8-r-main-merge-s1-01'),
    'v8-r-main-common48-01': ('main-common-full', 3600, 'v8-r-main-common-s2-01'),
}
'''+launcher[b:]
launcher=launcher.replace("assert smoke_run['status'] == 'smoke-complete'", "assert smoke_run['status'] == ('complete' if 'common48' in JOB else 'smoke-complete')\n    if 'common48' in JOB: assert smoke_run['smoke'] and smoke_run['examples'] == 2")
compile(launcher,'next-main-launch','exec')
p=Path('outputs/kaggle/v8-r-next-main-launch.local.py');assert not p.exists();p.write_text(launcher)
