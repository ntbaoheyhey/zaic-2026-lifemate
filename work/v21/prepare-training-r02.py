"""Seal C1/C2/C3 from frozen v20 inputs, changing only the authorized recipe."""
import base64,copy,hashlib,json,sys
from pathlib import Path
repo=Path.cwd();code=repo/'.worktrees/train';sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v208_prepare import seal
from v21_training import AUTHORIZATION,PROBE_RULE,ARMS,recipe,heldout_exclusion
load=lambda p:json.loads(Path(p).read_text())
decode=lambda p,n:base64.b64decode(p['files'][n])
sha=lambda b:hashlib.sha256(b).hexdigest()
base=load('kaggle/jobs/v20-i18-seg01/plan.local.json')
basecfg=json.loads(decode(base,'bundle/config.json'))
panels=load('outputs/handoff/v20/g1-manifest-01/manifest.json')['heldout']
panels['T100']=load('outputs/v13-eng/t001-dfit-01/plan.json')['ids']
raw=[json.loads(x) for x in Path(__import__('os').environ['LIFEMATE_DATA_ROOT']).joinpath('train/train.jsonl').read_text().splitlines()]
excluded=heldout_exclusion(panels,raw)
specs={
 'C1':load('outputs/kaggle/v20-i15-heldout-01/collected/g1-spec.json'),
 'C2':load('outputs/kaggle/v20-i15-heldout-01/collected/g1-spec.json'),
 'C3':load('outputs/kaggle/v20-f1-a152-02/collected/g1-spec.json')}
for arm,source in [('C1','v20-i18-seg01'),('C2','v20-s3-seg01-r02'),('C3','v20-g1-b-02')]:
 out=repo/'kaggle/jobs'/('v21-'+arm.lower()+'-seg01-r02')
 if out.exists():print(json.dumps({'job':out.name,'already_prepared':True}));continue
 parent=load(repo/'kaggle/jobs'/source/'plan.local.json')
 rows=[json.loads(line) for line in decode(parent,'bundle/messages.jsonl').splitlines()]
 rows=[r for r in rows if r['id'] not in excluded and r.get('parent_id') not in excluded]
 data=(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows)).encode()
 cfg=copy.deepcopy(basecfg);count,lr,acc=ARMS[arm]
 spec=specs[arm]
 for key in ['diagnostic','gold_reuse','epoch_guard_reuse']:spec.pop(key,None)
 cfg.update(job=out.name,authorization=AUTHORIZATION,initiative='V21',fit_arm=arm,
   epochs=1,learning_rate=lr,gradient_accumulation=acc,collapse_guard=PROBE_RULE,
   heldout_panels=panels,excluded_ancestry=excluded,
   attempt_cap_seconds=28800,hard_wall_seconds=5400,source_ids=[r['id'] for r in rows],
   messages_sha256=sha(data),warm_start_spec=spec)
 if arm!='C1':cfg.pop('prefix_support',None)
 recipe(cfg,rows)
 files={}
 for name,content in base['files'].items():
  if name.startswith(('scripts/','src/')):files[name]=(code/name).read_bytes()
  elif name.startswith('bundle/evaluation/'):files[name]=base64.b64decode(content)
 files['bundle/config.json']=json.dumps(cfg).encode();files['bundle/messages.jsonl']=data
 for name in ['v21_training.py','v2010_score.py']:
  files['scripts/'+name]=(code/'scripts'/name).read_bytes()
 plan={k:copy.deepcopy(base[k]) for k in ('model','template_sha256','packages')}
 plan.update(job=out.name,phase='G1',authorization=AUTHORIZATION,initiative='V21',
   hard_wall_seconds=5400,training_seconds=3800,stability_segment=True,
   files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:sha(v) for k,v in files.items()})
 for name,content in files.items():
  if name.endswith('.py'):compile(content,name,'exec')
 pre=seal(plan,(code/'scripts/v20_g0_worker.py').read_bytes(),out,embedded=False)
 pre.update(authorization=AUTHORIZATION,arm=arm,required_quota_hours=1.5,worker_file='fit-worker.py')
 (out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
 report={'passed':True,'job':out.name,'sources':len(rows),'checkpoint_interval':240,
  'warm_start':spec['job'],'arm_budget_hours':8,'evaluation_labels_uploaded':False,
  'messages_sha256':sha(data),'plan_sha256':sha((out/'plan.local.json').read_bytes())}
 (out/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report),flush=True)
