import datetime as dt,json,os,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,'scripts')
from autopilot_state import atomic_write,append_experiment,update_state,now
job=sys.argv[1];base=Path('outputs')/job
r=json.loads(Path(str(base)+'.run.json').read_text());assert r['status']=='complete'
claim=json.loads(Path('outputs/handoff/mac-model.json').read_text());assert claim['session']=='P' and claim['job']==job
proc=subprocess.run(['ps','-p',str(claim['pid']),'-o','command='],capture_output=True,text=True)
assert not proc.stdout.strip(),'Wait for process to exit before releasing lock'
metrics=Path(str(base)+'.metrics.local.json')
if not metrics.exists():
 with Path(str(base)+'.score.local.log').open('x') as log:
  subprocess.run(['.venv-full/bin/lifemate','evaluate','--root','../../../Downloads/train+public_test','--manifest','outputs/dev-ab.json','--partition','dev-A','--predictions',str(base)+'.jsonl','--traces',str(base)+'.traces.jsonl','--output',str(metrics)],stdout=log,stderr=subprocess.STDOUT,check=True)
m=json.loads(metrics.read_text());assert m['samples']==152 and not m['missing_predictions']
summary={k:m[k] for k in ('samples','score_with_recorded_timeouts','timeouts','execution_errors')}
summary['zero_call']=sum(d['predicted_calls']==0 for d in m['details'])
summary['empty_full_score']=sum(d['gold_calls']==0 and d['score_with_recorded_timeouts']==1 for d in m['details'])
stamp=now();claim.update(status='done',finished_at=stamp,exit_code=0,metrics=str(metrics),summary=summary)
completion=Path(str(base)+'.completion.local.json');assert not completion.exists()
atomic_write(completion,claim)
append_experiment('research/lifemate/experiments.jsonl',dict(id=job,partition='dev-A',commit=r['commit'],decision='mac-control-complete' if 'best-mac' in job else 'mac-screen-complete',reason='Local train proxy timeout60; no Kaggle BEST promotion',session='P',at=stamp,**summary))
atomic_write('outputs/handoff/mac-model.json',claim);Path('outputs/handoff/mac-model.lockdir').rmdir()
def update(s):
 s['running_jobs']=[x for x in s['running_jobs'] if x['id']!=job]
 s['v9_P']['last_mac_result']=dict(id=job,**summary)
 return s
update_state('outputs/autopilot-state.json',update)
p=Path('research/lifemate/P-NOW.md');lines=p.read_text().splitlines();lines[0]='# P-NOW — v9 ACTIVE, '+stamp
lines[11]=f"V4 gold152 proxy32,250418/0timeout/21zero-call;{job} COMPLETE score{summary['score_with_recorded_timeouts']:.6f},timeout{summary['timeouts']},zero{summary['zero_call']};khóaMacđãnhả."
lines[18]='Control Mac audio đã chấm;tiếp sàng lọc r-asrctx-01 context200, rồi postproc R nếu khóa rảnh và đĩa≥120GiB.'
fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.P-NOW-');os.write(fd,('\n'.join(lines)+'\n').encode());os.close(fd);os.replace(tmp,p)
print(json.dumps(dict(job=job,**summary)),flush=True)
