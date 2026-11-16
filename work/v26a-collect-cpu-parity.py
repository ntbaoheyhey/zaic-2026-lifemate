import hashlib,json,sys
from datetime import datetime,timedelta
from pathlib import Path
ROOT=Path('/Users/bao/Documents/ChatGPT/zaic');JOB='v26a-offload-cpu-parity-01'
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts'),str(ROOT/'outputs/handoff/v22/A/g1/operations-source-v1')]
from v25_collect import authenticate
from kaggle_claims import edit_claims
from lifemate.run_io import atomic_json
api=authenticate(ROOT,'acc10')
claim=next(c for c in json.loads((ROOT/'outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job']==JOB)
if claim['session']!='V26A' or claim['resource']!='CPU' or claim['notebook_version']!=1: raise RuntimeError('claim identity differs')
status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
now=datetime.now().astimezone();row={'job':JOB,'remote_status':status,'time':now.isoformat(),'resource':'CPU'}
if status in ['COMPLETE','ERROR','CANCELLED']:
    dest=ROOT/'outputs/kaggle'/JOB/'collected';dest.mkdir(parents=True,exist_ok=True)
    paths,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=r'^(?:parity-result[.]json|parity-test[.]log|parity-install[.]log)$',quiet=True,force=False,page_size=100)
    if cursor: raise RuntimeError('unexpected pagination')
    allowed={'parity-result.json','parity-test.log','parity-install.log',claim['kernel_slug'].split('/')[1]+'.log'}
    for p in paths:
        f=Path(p).resolve()
        if not f.is_relative_to(dest.resolve()) or str(f.relative_to(dest.resolve())) not in allowed: raise RuntimeError('unexpected output')
    row.update(files_sha256={str(Path(p).relative_to(dest)):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths},weights_downloaded=False,gpu_hours_actual=0)
    result_path=dest/'parity-result.json'
    if result_path.exists():
        raw=result_path.read_text()
        try: result=json.loads(raw)
        except json.JSONDecodeError:
            if not raw.endswith('\\n'): raise
            result=json.loads(raw[:-2]);row['result_had_literal_newline_suffix']=True
        row['parity_status']=result['status']
        pre=json.loads((dest.parent/'launch/cpu-preflight.json').read_text())
        if result['source_sha256']!=pre['source_sha256']: raise RuntimeError('tested source differs')
        if result['status']=='PASS':
            if result['tests']!=1 or result['skipped']!=0 or result['failures'] or result['errors']: raise RuntimeError('invalid PASS')
            if hashlib.sha256((dest/'parity-test.log').read_bytes()).hexdigest()!=result['log_sha256']: raise RuntimeError('test log differs')
        row['parity_result']=result
    atomic_json(dest/'collection.json',row)
with edit_claims(ROOT/'outputs/handoff/kaggle-claims.json',timeout=30,handoff=str(ROOT/'outputs/handoff/v22/A-NOW.md')) as document:
    c=next(c for c in document['claims'] if c['job']==JOB)
    c.update(last_remote_status=status,last_verified_at=now.isoformat(),next_status_after=(now+timedelta(minutes=2)).isoformat())
    if status in ['COMPLETE','ERROR','CANCELLED']: c.update(status='done' if status=='COMPLETE' else 'failed',collected_at=now.isoformat(),gpu_hours_actual=0)
print(json.dumps({k:v for k,v in row.items() if k not in ['files_sha256','parity_result']}))
if row.get('parity_result'): print(json.dumps(row['parity_result']))
