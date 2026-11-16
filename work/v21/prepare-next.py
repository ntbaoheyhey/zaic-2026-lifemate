import base64,json,sys
from pathlib import Path
repo=Path.cwd();sys.path[:0]=[str(repo/'scripts'),str(repo/'src')]
from v2010_score import prepare_resume
import v208_prepare
original_seal=v208_prepare.seal
def seal_with_download_fix(plan,worker,output):
    name='scripts/v20_model_download.py'
    raw=(repo/name).read_bytes()
    plan['files'][name]=base64.b64encode(raw).decode()
    plan['pins'][name]=__import__('hashlib').sha256(raw).hexdigest()
    if cap_limit is not None:
        cap=min(plan['hard_wall_seconds'],cap_limit)
        cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
        cfg['hard_wall_seconds']=cap
        raw=json.dumps(cfg).encode()
        plan['files']['bundle/config.json']=base64.b64encode(raw).decode()
        plan['pins']['bundle/config.json']=__import__('hashlib').sha256(raw).hexdigest()
        plan['hard_wall_seconds']=cap
        plan['training_seconds']=min(plan['training_seconds'],cap-1600)
    return original_seal(plan,worker,output)
v208_prepare.seal=seal_with_download_fix
from v21_training import recipe
from v20_score_g0 import sha
parent,child=sys.argv[1:3]
cap_limit=int(sys.argv[3]) if len(sys.argv)==4 else None
verdict=repo/'outputs/handoff/v20'/(parent+'-verdict');out=repo/'kaggle/jobs'/child
assert not out.exists()
report=json.loads((verdict/'report.json').read_text());assert report['job']==parent
pre=prepare_resume(repo,repo/'kaggle/jobs'/parent/'plan.local.json',verdict,out)
pre.update(authorization='USER-APPROVED v21',arm=report['arm'],required_quota_hours=pre['estimate_hours'],worker_file='fit-worker.py')
(out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
plan=json.loads((out/'plan.local.json').read_text());cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
recipe(cfg,[json.loads(x) for x in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()])
assert plan['continuation']['next_position']==report['next_position']
assert plan['continuation']['charged_seconds']==report['charged_seconds']
assert plan['continuation']['probe_history']==report['probe_history']
for name,content in plan['files'].items():
 if name.endswith('.py'):compile(base64.b64decode(content),name,'exec')
ready={'passed':True,'job':child,'arm':report['arm'],'plan_sha256':sha(out/'plan.local.json'),'next_position':report['next_position'],'optimizer_resume':True,'checkpoint_interval':240,'prior_charged_seconds':report['charged_seconds'],'cap_hours':pre['estimate_hours'],'training_repeated':False}
(out/'cpu-preflight.json').write_text(json.dumps(ready,indent=2)+'\n');print(json.dumps(ready))
