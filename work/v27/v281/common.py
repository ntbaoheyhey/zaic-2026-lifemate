"""Host-only contracts for the four user-authorized v28.1 trajectory soups."""
import base64,copy,hashlib,importlib.util,json,sys,zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B=ROOT/'.worktrees/lb/work/v27lb'
VIEW=B/'evidence-view'
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'src'),str(B)]
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
now=lambda:datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
def write(p,obj):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x') as f:json.dump(obj,f,indent=2);f.write('\n')
REGISTRY={
 's81':{'counts':[720,1080],'public_account':'acc21','export_account':'acc15'},
 's82':{'counts':[720,2600],'public_account':'acc18','export_account':'acc1'},
 's83':{'counts':[720,1080,1440,2600],'public_account':'acc16','export_account':'acc3'},
 's84':{'counts':[360,720,1080,1440,2600],'public_account':'acc2','export_account':'acc20'}}
AUTH='USER-APPROVED v28.1 W4b'
FINISH='2026-11-16T17:30:00+07:00'
def job(key,kind='public'):return f'v27b-{key}-{kind}-01'
def runtime():
 spec=importlib.util.spec_from_file_location('v281_soup',HERE/'runtime/v23_soup.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def parent(count):
 from v26a_kaggle import sealed
 from transport import sealed_b
 if count in (720,1080):
  name=f'v27lb-g1d-c{count}-public-01';path=VIEW/'outputs/kaggle'/name/'launch';plan,pre,_=sealed_b(path)
  check=ROOT/f'outputs/handoff/v22/C/v27C-v27lb-g1d-c{count}-checkpoint.json'
 else:
  stage={360:'first',1440:'c1440',2600:'final'}[count]
  name=f'v26a-g1d-{stage}-public-01';path=ROOT/'outputs/kaggle'/name/'launch';plan,pre,_=sealed(path)
  check=ROOT/f'outputs/handoff/v22/C/v27C-g1d-{stage}-checkpoint.json'
 review=load(check)
 assert review['verdict']=='GO' and review['binding']==plan['g1_checkpoint']
 assert plan['g1_checkpoint']['sources_seen']==count and plan['g1_checkpoint']['arm']=='G1d'
 spec=json.loads(base64.b64decode(plan['files']['spec.json'],validate=True))
 assert spec==pre['checkpoint_spec']
 training,_,_=sealed(ROOT/'outputs/kaggle'/spec['job']/'launch')
 assert training['init_spec']['job']=='v22a-f5-seg02-r02'
 record={'count':count,'job':name,'launch':str(path.relative_to(ROOT)),'plan_sha256':sha(path/'plan.local.json'),
         'checker':str(check.relative_to(ROOT)),'checker_sha256':sha(check)}
 return plan,pre,spec,record,training['init_spec']

def combine(specs):
 result=copy.deepcopy(specs[0]);n=len(specs)
 result['soup']={'method':'uniform-merged-weights','coefficients':[1.0/n]*n,
                 'second':copy.deepcopy(specs[1]),'additional':copy.deepcopy(specs[2:])}
 assert runtime().parent_specs(result)==specs
 return result

def base_inputs():
 original=(ROOT/load(ROOT/'work/v27/final-wave/d.json')['original_path']).parent
 return original,load(original/'kernel-metadata.json')['dataset_sources']

def public_plan(key):
 from v26a_measure import bind_public_inputs
 from v208_public import fit_receipt
 from v208_prepare_public import seal
 from v208_public_worker import validate_plan
 config=REGISTRY[key];ps=[parent(c) for c in config['counts']]
 assert all(p[4]==ps[0][4] for p in ps)
 plan=copy.deepcopy(ps[0][0]);spec=combine([p[2] for p in ps]);name=job(key)
 plan.update(job=name,session='V27',v281_authorization=AUTH,finish_by=FINISH,hard_wall_seconds=9000,
             g1_soup={'parents':[p[3] for p in ps]},v281_candidate=key)
 plan.pop('v27lb_authorization',None)
 for filename in ('v23_soup.py','v20_g1_evaluate.py'):
  rel='scripts/'+filename;raw=(HERE/'runtime'/filename).read_bytes();plan['files'][rel]=base64.b64encode(raw).decode();plan['pins'][rel]=hashlib.sha256(raw).hexdigest()
 reference=json.loads(base64.b64decode(plan['files']['reference.json']))
 for rel in ('scripts/v23_soup.py','scripts/v20_g1_evaluate.py'):
  reference['source_sha256'][rel]=plan['pins'][rel]
 raw=(json.dumps(spec)+'\n').encode();plan['files']['spec.json']=base64.b64encode(raw).decode();plan['pins']['spec.json']=hashlib.sha256(raw).hexdigest()
 reference.update(spec_sha256=plan['pins']['spec.json'],fit_receipt=fit_receipt(spec))
 raw=(json.dumps(reference)+'\n').encode();plan['files']['reference.json']=base64.b64encode(raw).decode();plan['pins']['reference.json']=hashlib.sha256(raw).hexdigest()
 for field in ('files','pins','g1_soup','session','v281_authorization','finish_by','hard_wall_seconds','v281_candidate'):
  plan['paired_shard'][field]=copy.deepcopy(plan[field])
 plan['paired_shard']['job']=name+'-p1';plan['paired_shard'].pop('v27lb_authorization',None)
 blueprint=load(ROOT/'work/v27/final-wave/d.json')
 bindings=bind_public_inputs(plan,[ROOT/p for p in blueprint['input_manifests']])
 validate_plan(plan)
 origin=ROOT/'outputs/kaggle'/name/'launch';assert not origin.exists()
 worker=ROOT/ps[0][3]['launch']/'input/public-worker.py'
 pre=seal(plan,worker.read_bytes(),origin)
 pre.update(passed=True,panel='public',variant='v281-'+key,samples=634,flags=plan['v26_flags'],
            checkpoint_spec=spec,g1_checkpoint=plan['g1_checkpoint'],g1_soup=plan['g1_soup'],input_bindings=bindings,
            controller_freeze=ps[0][1]['controller_freeze'],original_plan_sha256=ps[0][1]['original_plan_sha256'],
            evaluation_labels_uploaded=False,final_states_uploaded=False,physical_gpu_hour_cap=5.0)
 (origin/'cpu-preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
 return plan,pre

def sealed_public(key):
 origin=ROOT/'outputs/kaggle'/job(key)/'launch';plan=load(origin/'plan.local.json');pre=load(origin/'cpu-preflight.json')
 assert plan['job']==job(key) and plan['session']=='V27' and plan['v281_authorization']==AUTH
 assert plan['training'] is False and pre['passed'] and pre['panel']=='public'
 assert plan['hard_wall_seconds']==9000 and pre['estimate_hours']==2.5 and plan['finish_by']==FINISH
 assert sha(origin/'plan.local.json')==pre['plan_sha256']
 assert sha(origin/'kernel/notebook.ipynb')==pre['notebook_sha256']
 assert sha(origin/'input/public-worker.py')==pre['worker_sha256']
 assert zlib.decompress((origin/'input/public-plan.zlib').read_bytes())==(origin/'plan.local.json').read_bytes()
 for name,encoded in plan['files'].items():assert hashlib.sha256(base64.b64decode(encoded,validate=True)).hexdigest()==plan['pins'][name]
 assert not any('scoring' in n or n.startswith('pools/') for n in plan['pins'])
 return plan,pre,{n:origin/'input'/n for n in ('public-plan.zlib','public-worker.py')}

def check_public(key,raw=True):
 from v26a_kaggle import current_review,checkpoint_reads,sealed
 from v26a_public import checkpoint_evidence
 from v26a_score import checked_collection
 from retained_middle import evidence
 from v27a_retained import retained_evidence
 from v208_public_worker import validate_plan
 plan,pre,files=sealed_public(key);validate_plan(plan);ps=[parent(c) for c in REGISTRY[key]['counts']]
 assert plan['g1_soup']=={'parents':[p[3] for p in ps]}
 assert pre['checkpoint_spec']==combine([p[2] for p in ps])
 for parent_plan,parent_pre,spec,record,init in ps:
  if raw:
   count=record['count'];train=ROOT/'outputs/kaggle'/spec['job'];tp,_,_=sealed(train/'launch');collection=checked_collection(train/'collected',spec['job'])
   if count in (720,1080):rs,binding=evidence(ROOT,count)
   elif count==1440:rs,binding=retained_evidence(ROOT,spec['job'])
   else:rs,binding=checkpoint_evidence(tp,train/'collected',collection,verified_gate=parent_plan['g1_checkpoint'].get('pilot_gate'))
   assert all(parent_plan['g1_checkpoint'][k]==v for k,v in binding.items())
   assert {k:v for k,v in rs.items() if k!='controller'}=={k:v for k,v in spec.items() if k!='controller'}
  assert init==ps[0][4]
 reference=json.loads(base64.b64decode(plan['files']['reference.json']))
 spec=pre['checkpoint_spec'];ctrl=spec['controller']
 assert ctrl['recover_empty_search'] and ctrl['date_table'] and not ctrl['untranslated_fallback'] and ctrl['max_recovery_calls']==3
 assert spec['alpha']==1.0
 changes={'scripts/v23_soup.py','scripts/v20_g1_evaluate.py','spec.json','reference.json'}
 for name,value in ps[0][0]['files'].items():
  if name not in changes:assert plan['files'][name]==value,name
 for name in ('v23_soup.py','v20_g1_evaluate.py'):assert plan['pins']['scripts/'+name]==sha(HERE/'runtime'/name)
 for name,pin in reference['source_sha256'].items():assert plan['pins'][name]==pin
 assert plan['paired_shard']['files']==plan['files'] and plan['paired_shard']['pins']==plan['pins']
 assert plan['paired_shard']['hard_wall_seconds']==9000
 plain=copy.deepcopy(plan);plain.pop('g1_soup');current_review(ROOT,plain)
 claims=load(ROOT/'outputs/handoff/kaggle-claims.json')['claims'];kernels=[]
 for p in ps:
  c=next(c for c in claims if c['job']==p[2]['job']);assert c['status']=='done' and c['notebook_version']==1
  if c['kernel_slug'] not in kernels:kernels.append(c['kernel_slug'])
 return plan,pre,files,ps,kernels
