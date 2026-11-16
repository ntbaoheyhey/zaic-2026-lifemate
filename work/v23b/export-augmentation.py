"""Export a passing B7 checkpoint on private Kaggle CPU; no release artifacts."""
import argparse
import base64
import json
from pathlib import Path

from kaggle_common import BUS, authenticate, atomic_json, launch, load, locked, metadata, now, sha

parser = argparse.ArgumentParser()
parser.add_argument('--account', required=True, choices=['acc18', 'acc19', 'acc20'])
args = parser.parse_args()
candidate = load(BUS/'asr-wpm-augmentation-v23.json')
assert candidate['public_run_gate_pass'] and candidate['empty'] == 0
assert candidate['cer'] <= 0.0602 and candidate['dev_threshold'] == 0.0602
assert not (BUS/'B7-dev-public-ready.json').exists()
JOB = 'v23b-wpm-aug-export-01'
job = Path('kaggle/jobs')/JOB
out = Path('outputs/kaggle')/JOB
assert not (out/'launch/push-attempt.json').exists()
root = Path('outputs/kaggle')/candidate['job']/'collected/asr-screen/W-PM'
best = load(root/'best.json')
assert sha(root/'best.json') == candidate['source_best_sha256']
score_path = root/f'epoch-{best["epoch"]:02d}-score.json'
score = load(score_path)
assert score['cer'] == candidate['cer'] and score['empty'] == 0
selection = {k: best[k] for k in ['repo', 'revision', 'epoch', 'cer']}
selection.update(name='W-PM', kind='whisper', best_receipt_sha256=sha(root/'best.json'), local_score_sha256=sha(score_path))
inventory = load('research/lifemate/model-inventory.json')
def entries(item):
    if isinstance(item, dict):
        yield item
        for value in item.values():
            yield from entries(value)
    elif isinstance(item, list):
        for value in item:
            yield from entries(value)
eligible = next(r for r in entries(inventory) if r.get('id') == selection['repo'])
assert eligible['sha'] == selection['revision'] and eligible['license'] == 'bsd-3-clause'
assert eligible['lastModified'][:10] < '2026-10-26'
names = ['scripts/v22_asr_eval_export.py', 'scripts/v22_asr_pair.py', 'scripts/v22_release_qualify.py', 'scripts/count_model_tensors.py', 'src/lifemate/__init__.py', 'src/lifemate/data.py', 'src/lifemate/run_io.py']
sources = {name: base64.b64encode(Path(name).read_bytes()).decode() for name in names}
plan = {'selection': selection, 'checkpoint_sha256': candidate['best_files_sha256'], 'sources': sources,
        'eligibility': eligible, 'source_job': candidate['job'], 't4_seconds_per_sample': candidate['decode_seconds_per_sample_T4']}
code = '''import base64,json,subprocess,sys,time
from pathlib import Path
plan=PLAN_LITERAL
stage=Path('/kaggle/temp/v23b-wpm-aug-export');stage.mkdir(parents=True,exist_ok=False)
for name,encoded in plan['sources'].items():
 p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(encoded))
sys.path[:0]=[str(stage/'scripts'),str(stage/'src')]
with Path('/kaggle/working/install.log').open('x') as log:
 subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'],stdout=log,stderr=subprocess.STDOUT,check=False)
 subprocess.run([sys.executable,'-m','pip','install','transformers==5.13.0','accelerate==1.12.0','safetensors==0.8.0','huggingface-hub==1.10.1','tokenizers==0.22.2'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
from v22_asr_pair import locate_candidate,digest
from v22_asr_eval_export import export_for_eval
checkpoint=locate_candidate('/kaggle/input',plan['selection'])
for name,pin in plan['checkpoint_sha256'].items():
 if name!='train-state.pt':assert digest(checkpoint/name)==pin,'Checkpoint pin changed'
target=Path('/kaggle/working/asr-eval/W-PM')
record=export_for_eval(checkpoint,plan['selection'],target)
assert record['parameters_conservative']+4411424256<6000000000
record.update(status='EXPORTED_INFERENCE_CANDIDATE',licence=plan['eligibility']['license'],release_date=plan['eligibility']['createdAt'][:10],revision_published_before=plan['eligibility']['lastModified'][:10],conservative_total=record['parameters_conservative']+4411424256,source_job=plan['source_job'],training_scope='ASR_TRAIN4502; ASR_DEV534 held out',decode_seconds_per_sample_T4=plan['t4_seconds_per_sample'])
(target/'export.json').write_text(json.dumps(record,indent=2)+'\\n')
print(json.dumps({'status':record['status'],'params':record['parameters_conservative'],'total':record['conservative_total']}),flush=True)
'''.replace('PLAN_LITERAL', repr(plan))
compile(code, JOB, 'exec')
api, owner = authenticate(args.account)
with api.build_kaggle_client() as client:
    assert metadata(client, {'kind': 'kernels', 'ref': candidate['kernel_slug']})['isPrivate']
kernel = job/'kernel'; kernel.mkdir(parents=True, exist_ok=True)
notebook = {'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','language':'python','display_name':'Python 3'}},'cells':[{'cell_type':'code','id':'wpl-export','execution_count':None,'metadata':{},'outputs':[],'source':code.splitlines(True)}]}
atomic_json(kernel/'notebook.ipynb', notebook)
atomic_json(job/'cpu-preflight.json', {'passed':True,'public_gate_pass':True,'source_best_sha256':selection['best_receipt_sha256'],'source_epoch':selection['epoch'],'notebook_sha256':sha(kernel/'notebook.ipynb'),'weights_downloaded':False,'source_sha256':{n:sha(n) for n in names}})
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines=["B7: dev gate passed;export exact augmented checkpoint on private CPU;then C1178 public." if line.startswith('B7:') else line for line in lines];lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
launch(args.account,JOB,api,owner,gpu=False,kernels=[candidate['kernel_slug']],datasets=[],seconds=1800,note='B7 dev-gated W-PM FP16 inference export and conservative tensor count; private CPU; no local weights; no release packaging or public audio.')
