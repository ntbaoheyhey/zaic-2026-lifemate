"""Reuse retained visible inputs and checkpoints for the authorized v21 queue."""
import base64,copy,hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
repo=Path.cwd();code=repo/'.worktrees/train'
sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v208_g1_eval_worker import validate_plan,evaluation_modes,stage_files
from v208_prepare_g1_eval import seal as seal_audio
from v208_prepare_public import seal as seal_public
from v208_public_worker import asr_metadata,validate_plan as public_validate
load=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
summary=[]
for source,alpha,job in [('v20-i22-heldout-01',.5,'v21-i22-a050-a152-01'),('v20-i22-heldout-01',.7,'v21-i22-a070-a152-01'),('v20-i15-heldout-01',.7,'v21-i15-a070-a152-01')]:
 out=repo/'kaggle/jobs'/job
 if out.exists():
  print(json.dumps({'job':job,'status':'ALREADY_PREPARED'}));continue
 old=load(repo/'kaggle/jobs'/source/'plan.local.json')
 plan={k:copy.deepcopy(old[k]) for k in ('model','template_sha256','packages','files','pins')}
 spec=load(repo/'outputs/kaggle'/source/'collected/g1-spec.json')
 for key in ['diagnostic','gold_reuse','epoch_guard_reuse']:spec.pop(key,None)
 spec['alpha']=alpha
 def put(name,data):
  plan['files'][name]=base64.b64encode(data).decode();plan['pins'][name]=sha(data)
 put('spec.json',json.dumps(spec).encode())
 for name in ['scripts/v20_g1_evaluate.py','scripts/v208_g1_eval_worker.py']:put(name,(code/name).read_bytes())
 plan.update(job=job,parent_job=spec['job'],authorization='USER-APPROVED v21',training=False,audio_only=True,evaluation_labels_uploaded=False,final_states_uploaded=False,panels={'A152':152},hard_wall_seconds=5400)
 assert evaluation_modes(plan,spec)==(('audio','A152'),)
 pre=seal_audio(plan,(code/'scripts/v208_g1_eval_worker.py').read_bytes(),out)
 pre.update(worker_file='eval-worker.py',arm='P1',required_quota_hours=1.5)
 (out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
 # The parent already passed the full input audit. Only changed runtime/spec bytes are new.
 for name,data in plan['files'].items():
  raw=base64.b64decode(data,validate=True);assert sha(raw)==plan['pins'][name]
  if name.endswith('.py'):compile(raw,name,'exec')
 assert asr_metadata(plan)
 report={'passed':True,'job':job,'alpha':alpha,'samples':152,'parent':spec['job'],'no_labels':True,'plan_sha256':sha((out/'plan.local.json').read_bytes())}
 (out/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');summary.append(report)
# Repair the two failed public jobs without rebuilding their frozen audio archives.
measured=load(repo/'kaggle/jobs/v20-i22-heldout-01/plan.local.json')
metadata=asr_metadata(measured)
for index in (0,1):
 original=repo/'kaggle/jobs'/f'v20-i22-public-p{index}'
 out=repo/'kaggle/jobs'/f'v21-i22-public-p{index}-r02'
 if out.exists():
  print(json.dumps({'job':out.name,'status':'ALREADY_PREPARED'}));continue
 plan=load(original/'plan.local.json');plan['job']=out.name
 for name,data in metadata.items():
  plan['files'][name]=base64.b64encode(data).decode();plan['pins'][name]=sha(data)
 public_validate(plan)
 pre=seal_public(plan,(code/'scripts/v208_public_worker.py').read_bytes(),out)
 subprocess.run(['cp','-c',str(original/'input/public-input.tar.gz'),str(out/'input/public-input.tar.gz')],check=True)
 (out/'public-input').symlink_to(os.path.relpath(original/'public-input',out),target_is_directory=True)
 pre.update(worker_file='public-worker.py',arm='P0-I22-PUBLIC-RETRY',required_quota_hours=4)
 (out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
 assert sha((out/'input/public-input.tar.gz').read_bytes())==plan['input_archive_sha256']
 assert all(plan['pins'][name]==pin for name,pin in load(original/'plan.local.json')['pins'].items())
 report={'passed':True,'job':out.name,'samples':317,'diagnosed_retry_of':original.name,'changed_inference_sources':0,'asr_metadata_files_added':len(metadata),'public_archive_reused':True,'plan_sha256':sha((out/'plan.local.json').read_bytes())}
 (out/'cpu-preflight.json').write_text(json.dumps(report,indent=2)+'\n');summary.append(report)
(repo/'work/v21/inference-prepared.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
