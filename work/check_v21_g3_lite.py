"""Exercise conditional preparation with synthetic public evidence; never launch."""
import base64,json,subprocess,sys,tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

code=Path.cwd();repo=code.parents[1];sys.path[:0]=[str(code/'scripts'),str(code/'src')]
import v21_g3_lite as g3
from v20_g0_worker import validate_budget
from v21_training import fingerprint
load=lambda p:json.loads(p.read_text())
parent=repo/'kaggle/jobs/v21-c2-seg01-r02/plan.local.json'
measured=repo/'kaggle/jobs/v21-c2-selected-a070-a152-01/plan.local.json'
spec=json.loads(base64.b64decode(load(measured)['files']['spec.json']))
validate_start=g3.validate_start
checks={}
with tempfile.TemporaryDirectory(dir=code/'work') as tmp:
 root=Path(tmp);spec_path=root/'spec.json';spec_path.write_text(json.dumps(spec))
 score=root/'synthetic-public-fixture.json'
 score.write_text(json.dumps({'reported_by_user':True,'validated_samples':634,'s2_disaster_pass':True,'spec_digest':g3.digest(spec),'submission_sha256':'a'*64,'public_score':33.25,'baseline_public':32.65,'reported_at':'2026-11-13T08:00:00+07:00'}))
 with patch.object(g3,'validate_start',lambda p,c:validate_start(p,c,now=datetime.fromisoformat('2026-11-13T08:00:00+07:00'))):
  pre=g3.prepare(parent,repo/'outputs/kaggle/v21-c2-seg01-r02/collected',spec_path,score,repo/'outputs/handoff/v20/v21-g3-lite-data-01',code,root/'job')
 plan=load(root/'job/plan.local.json');cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
 rows=[json.loads(s) for s in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()]
 assert validate_budget(plan)=='G3'
 g3.recipe(cfg,rows)
 assert pre['heldout_overlap']==402 and not pre['clean_heldout_evaluation_available']
 assert cfg['learning_rate']==1.25e-5 and len(rows)==6941
 assert not any(r.get('function_masked') for r in rows)
 stage=root/'staged'
 for name,encoded in plan['files'].items():
  if name.endswith('.py'):
   raw=base64.b64decode(encoded);compile(raw,name,'exec');p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
 subprocess.run([sys.executable,'-I','-c',"import sys;sys.path[:0]=[sys.argv[1]+'/scripts',sys.argv[1]+'/src'];import v21_g3_lite,v21_training,v2010_runtime;assert 'v20_score_g0' not in sys.modules",str(stage)],check=True)
 checks={'conditional_preparation_pass':True,'actual_staged_training_imports_pass':True,'sources':len(rows),'heldout_overlap':pre['heldout_overlap'],'parent_alpha':cfg['warm_start_spec']['alpha'],'learning_rate':cfg['learning_rate'],'initial_segment_seconds':cfg['hard_wall_seconds'],'arm_seconds':cfg['attempt_cap_seconds'],'synthetic_public_fixture_only':True,'real_public_qualification':False,'gpu_launches':0,'current_time_launch_allowed':False,'fingerprint':fingerprint(cfg)}
(code/'work/v21-g3-lite-dry-run.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks))
