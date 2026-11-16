"""Reuse the completed noise pairs and retained ASR2 for the approved R1 arm."""
import base64,copy,hashlib,json,sys
from pathlib import Path
repo=Path.cwd();code=repo/'.worktrees/train';sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v208_prepare import seal
from v21_training import recipe
from v21_noise import cached_probe_rows
load=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
decode=lambda p,n:base64.b64decode(p['files'][n])
out=repo/'kaggle/jobs/v21-r1-seg01'
assert not out.exists(),'Preserve prepared R1'
parent=load('kaggle/jobs/v21-c1-seg01-r02/plan.local.json')
cfg=json.loads(decode(parent,'bundle/config.json'))
source=Path('outputs/handoff/v20/v21-noisy-pairs-01/messages.jsonl');data=source.read_bytes()
report=load(source.with_name('report.json'));assert sha(data)==report['messages_sha256']
rows=[json.loads(line) for line in data.splitlines()]
spec=load('outputs/kaggle/v20-i22-heldout-01/collected/g1-spec.json')
for key in ['diagnostic','gold_reuse','epoch_guard_reuse','training_guard_status','training_continuation_eligible']:spec.pop(key,None)
cfg.update(job=out.name,fit_arm='R1',source_ids=[r['id'] for r in rows],messages_sha256=sha(data),warm_start_spec=spec,attempt_cap_seconds=21600)
cfg.pop('prefix_support',None)
recipe(cfg,rows)
files={}
for name,content in parent['files'].items():
 if name.startswith(('scripts/','src/')):files[name]=(code/name).read_bytes()
 elif name.startswith('bundle/evaluation/'):files[name]=base64.b64decode(content)
files['scripts/v21_noise.py']=(code/'scripts/v21_noise.py').read_bytes()
files['bundle/config.json']=json.dumps(cfg).encode();files['bundle/messages.jsonl']=data
# Fixed independently of scores or recognition quality; all history user turns use ASR2.
i22=load('kaggle/jobs/v20-i22-heldout-01/plan.local.json')
manifest=json.loads(decode(i22,'g1-evaluation/manifest.json'))
ordered_ids=sorted(manifest['panels']['A152'],key=lambda sid:sha(('v21-asr20:'+sid).encode()))
visible=[json.loads(line) for line in decode(i22,'g1-evaluation/audio.jsonl').splitlines()]
trace_path=Path('outputs/kaggle/v20-i22-heldout-01/collected/A152.traces.jsonl')
traces=[json.loads(line) for line in trace_path.read_text().splitlines()]
indexed={r['id']:r for r in visible}; by_trace={r['id']:r for r in traces}
available=[]
for sid in ordered_ids:
 r=indexed[sid];refs={r['audio']}|{t['audio'] for t in r['history'] if 'audio' in t}
 cached={part['audio'] for part in by_trace[sid].get('asr_segments',[]) if isinstance(part.get('text'),str)}
 if refs<=cached:available.append(sid)
asr_ids=available[:20]
asr_rows=cached_probe_rows(visible,traces,asr_ids)
ec=json.loads(files['bundle/evaluation/config.json']);ec['panels']['asr20']=asr_ids
ec['initial_state_hashes'].update({sid:manifest['initial_state_hashes'][sid] for sid in asr_ids})
ec['asr20_source']={'job':'v20-i22-heldout-01','traces_sha256':sha(trace_path.read_bytes()),'selection':'sha256(v21-asr20:ID), first20 A152 with every cached ASR turn; no score or text-quality filter; fixed before training','complete_transcript_sources':len(available),'unavailable_sources':len(ordered_ids)-len(available),'new_asr_inference':False}
files['bundle/evaluation/config.json']=json.dumps(ec).encode()
files['bundle/evaluation/asr20.jsonl']=b''.join(json.dumps(r,ensure_ascii=False).encode()+b'\n' for r in asr_rows)
for name,content in i22['files'].items():
 if not name.startswith('g1-evaluation/data/train/train_environment/'):continue
 if name.split('/train_environment/')[1].split('/')[0] not in asr_ids:continue
 target=name.replace('g1-evaluation/','bundle/evaluation/',1)
 value=base64.b64decode(content)
 if target in files:assert files[target]==value
 else:files[target]=value
plan={k:copy.deepcopy(parent[k]) for k in ('model','template_sha256','packages','phase','authorization','initiative','hard_wall_seconds','training_seconds','stability_segment')}
plan.update(job=out.name,files={k:base64.b64encode(v).decode() for k,v in files.items()},pins={k:sha(v) for k,v in files.items()})
for name,value in files.items():
 if name.endswith('.py'):compile(value,name,'exec')
pre=seal(plan,(code/'scripts/v20_g0_worker.py').read_bytes(),out,embedded=False)
pre.update(authorization=cfg['authorization'],arm='R1',required_quota_hours=1.5,worker_file='fit-worker.py')
(out/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
readiness={'passed':True,'job':out.name,'sources':len(rows),'clean_noisy_ratio':'50/50','source_pairs':report['source_pairs'],'checkpoint_interval':240,'warm_start':spec['job'],'arm_budget_hours':6,'segment_budget_hours':1.5,'evaluation_labels_uploaded':False,'messages_sha256':sha(data),'plan_sha256':sha((out/'plan.local.json').read_bytes()),'asr20_ids':asr_ids,'asr20_source':ec['asr20_source'],'asr20_scope':'cached ASR2 text only; no ASR timing; descriptive alongside H20'}
(out/'cpu-preflight.json').write_text(json.dumps(readiness,indent=2)+'\n')
Path('work/v21/r1-readiness.json').write_text(json.dumps(readiness,indent=2)+'\n')
print(json.dumps({k:v for k,v in readiness.items() if k!='asr20_ids'}))
