"""Seal Q-X using existing private train audio and the pinned ASR2 output."""
import base64
import hashlib
import json
import sys
from pathlib import Path

repo = Path('.worktrees/ship')
sys.path.insert(0, str(repo / 'scripts'))
from v22_asr_prepare import digest, notebook_source

parent = repo / 'kaggle/jobs/v22b-asr-whisper-small-01'
job = repo / 'kaggle/jobs/v22b-asr-qx-02'
assert not job.exists()
pre = json.loads((parent / 'preflight.json').read_text())
assert pre['train_clips'] == 4502 and pre['dev_clips'] == 534
seconds = 10800
source = notebook_source(pre['source_sha256'], ['Q-X'], seconds)
files = {name: (repo / name).read_bytes() for name in (
    'scripts/v22_asr_train.py', 'scripts/v22_asr_notebook.py',
    'scripts/train_asr_lora_cuda.py', 'scripts/export_completed_asr_lora.py')}
for name, data in files.items():
    compile(data, name, 'exec')
encoded = {name: base64.b64encode(data).decode() for name, data in files.items()}
metadata = {p.name: digest(p) for p in (repo / 'models/v7-b-asr2-fp16-01').iterdir()
            if p.suffix in {'.json', '.jinja'} and p.name != 'run.json'}
patch = f'''import base64
updates={encoded!r}
hashes=json.loads((root/'v22-asr-root.json').read_text())['files_sha256']
for name,encoded in updates.items():
    target=root/name
    if name in hashes and hashlib.sha256(target.read_bytes()).hexdigest()!=hashes[name]:raise ValueError('Original input changed')
    data=base64.b64decode(encoded,validate=True)
    target.write_bytes(data)
    hashes[name]=hashlib.sha256(data).hexdigest()
sys.path.insert(0,str(root/'scripts'))
from v22_asr_notebook import mounted_asr2
asr_source=mounted_asr2(Path('/kaggle/input')).parent
(root/'asr2').mkdir()
for name,expected in {metadata!r}.items():
    source_file=asr_source/name
    if hashlib.sha256(source_file.read_bytes()).hexdigest()!=expected:raise ValueError('ASR2 metadata changed: '+name)
    shutil.copyfile(source_file,root/'asr2'/name)
    hashes['asr2/'+name]=expected
(root/'v22-asr-root.json').write_text(json.dumps({{'files_sha256':hashes}}))
'''
anchor = 'os.environ.update(HF_HUB_DISABLE_XET='
assert source.count(anchor) == 1
source = source.replace(anchor, patch + anchor)
compile(source, 'qx-reuse-notebook', 'exec')
notebook = {'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
    'source':source.splitlines(True)}], 'metadata':{'kernelspec':{'display_name':'Python 3',
    'language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':5}
(job / 'kernel').mkdir(parents=True)
target = job / 'kernel/notebook.ipynb'
target.write_text(json.dumps(notebook,indent=2)+'\n')
receipt = {**pre,'candidates':['Q-X'],'hard_wall_seconds':seconds,
    'notebook_sha256':digest(target),'reuse_private_input':True,
    'source_dataset':json.loads((parent/'kernel/kernel-metadata.json').read_text())['dataset_sources'][0],
    'asr2_metadata_sha256':metadata,'replacement_for':'v22b-asr-qx-01',
    'diagnosis':'Slow redundant upload before any notebook push; reuse exact private sources',
    'prepared_code_sha256':{name:hashlib.sha256(data).hexdigest() for name,data in files.items()}}
(job/'preflight.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({'job':job.name,'notebook_bytes':target.stat().st_size,
    'source_reused':True,'local_weights_copied':False,'physical_gpu_hour_cap':receipt['physical_gpu_hour_cap']}))
