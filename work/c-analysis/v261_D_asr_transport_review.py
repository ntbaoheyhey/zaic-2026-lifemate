import fcntl, hashlib, json, os, subprocess, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
M=Path('/Users/bao/Documents/ChatGPT/zaic'); H=M/'outputs/handoff/v22'
D=Path('/Users/bao/.codex/worktrees/v26d/zaic')
LEG=Path('/Users/bao/.codex/worktrees/lifemate-v25-d/zaic')
sys.path[:0]=[str(LEG/'scripts'),str(D/'src')]
from v25_dependency_copy import validate_mirror
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
request=load(H/'D2C.json')['v261_ASR_mirror_operations']; commit=request['commit']
changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r',commit],cwd=D,text=True).splitlines()
assert sorted(changed)==['scripts/v26_kaggle.py','tests/test_v26_kaggle.py']
source_pins={}
for name in changed:
 raw=subprocess.check_output(['git','show',f'{commit}:{name}'],cwd=D)
 assert (D/name).read_bytes()==raw
 source_pins[name]=hashlib.sha256(raw).hexdigest()
assert sha(M/request['diff_path'])==request['diff_sha256']
job='v26d-f4-a152-recovery-date-01'; L=M/'outputs/kaggle'/job/'launch'
pre=load(L/'cpu-preflight.json'); plan=load(L/'plan.local.json')
assert sha(L/'plan.local.json')==pre['plan_sha256']
pins=pre['checkpoint_spec']['asr_sha256']; assert len(pins)==6
access=load(L/'source-access.json'); assert access['private'] and access['actual_pinned_reads'] and not access['weights_downloaded']
mirrors=[]
for p in (H/'v25D-dependencies').glob('*/mirror.json'):
 record=load(p)
 if record.get('destination') in access['datasets']:
  assert {n:v['sha256'] for n,v in record['files'].items()}==pins
  validate_mirror(record,record['source'],record['files'])
  mirrors.append({'receipt':str(p.relative_to(M)),'receipt_sha256':sha(p),'all_six_pins_match':True,'private_version1_receipt':True,'organizer_editor_receipt':True})
assert len(mirrors)==1
configs=[p for p in (L/'source-read').rglob('config.json') if sha(p)==pins['config.json']]
assert configs
read=load(M/request['read_receipt'])
assert read['http_status']==403 and read['job_started'] is False
for name,pin in pre['source_overlay_sha256'].items():
 raw=subprocess.check_output(['git','show','453ae9f1f3cafd4485cefbbfa2f75db458786f77:'+name],cwd=D)
 assert hashlib.sha256(raw).hexdigest()==pin
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')); deadline=datetime.fromisoformat(request['time'])+timedelta(minutes=15)
report={'time':now.isoformat(),'request_time':request['time'],'deadline':deadline.isoformat(),'within_deadline':now<=deadline,'status':'GO_EXISTING_PINNED_ASR_TRANSPORT_ONLY','commit':commit,'changed_files':changed,'changed_source_sha256':source_pins,'helper_sha256':{n:sha(LEG/'scripts'/n) for n in ('v25_dependency_copy.py','v25_launch.py')},'tests':{'v26_kaggle':8,'v25_dependency_copy':5,'v25_launch':13,'total':26,'result':'PASS','changed_files_ruff':'PASS'},'checks':{'original_source_attempted_first':True,'fallback_only_HTTP403':True,'all_six_sealed_ASR_pins_required':True,'mirror_receipt_source_version_private_editor_and_sizes_validated':True,'live_access_code_requires_same_resource_private_version1_and_matching_config_bytes':True,'retained_config_bytes_match':True,'sealed_plan_unchanged':True,'controller_source_original_GO_unchanged':True},'retained_mirrors':mirrors,'plan_sha256':pre['plan_sha256'],'source_access_sha256':sha(L/'source-access.json'),'scope':'Operations-only read fallback to an existing pinned private mirror. C reviewed code and retained access evidence; C did not authenticate, perform a fresh remote check, upload, run inference, or launch a job. Remote runtime must still verify all mounted model hashes. No new controller, G1 result, CN-5 selection or final package approval.','auditor_sha256':sha(Path(__file__))}
out=H/'C/v261D-asr-mirror-operations-review.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
entry={'time':report['time'],'status':'GO_OPERATIONS_ONLY','commit':commit,'request_time':request['time'],'deadline':report['deadline'],'within_deadline':report['within_deadline'],'report':str(out.relative_to(M)),'report_sha256':sha(out),'scope':report['scope']}
p=H/'C2D.json'
with p.with_suffix('.json.lock').open('a+') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX);d=load(p);d['v261_ASR_mirror_operations_review']=entry;d['updated_at']=report['time']
 with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:json.dump(d,f,indent=2);f.write('\n');tmp=f.name
 os.replace(tmp,p)
print(json.dumps(entry,indent=2))
