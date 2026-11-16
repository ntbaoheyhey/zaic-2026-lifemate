import datetime as dt,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from autopilot_state import atomic_write,now,update_state
job='v9-p-asrctx-mac-audio152-01';out=Path('outputs')/job
assert shutil.disk_usage('.').free/2**30>=120
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
control=json.loads(Path('outputs/v9-p-best-mac-audio152-01.run.json').read_text());assert control['status']=='complete'
assert Path('outputs/v9-p-best-mac-audio152-01.completion.local.json').exists()
candidate=next(x for x in json.loads(Path('outputs/handoff/candidates.json').read_text())['candidates'] if x['id']=='r-asrctx-01');assert candidate['v9_gate']['passed'] and candidate['context_token_budget']==200
assert not out.with_suffix('.launch.local.json').exists()
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['running_jobs']
assert json.loads(Path('outputs/handoff/mac-model.json').read_text())['status']!='running'
p=None
lock=Path('outputs/handoff/mac-model.lockdir');lock.mkdir()
try:
 cmd=json.loads(Path('outputs/v9-p-best-mac-audio152-01.launch.local.json').read_text())['command']
 cmd[cmd.index('--output')+1]=str(out)+'.jsonl';cmd+=['--asr-context-from-env']
 stamp=now();record=dict(session='P',job=job,status='running',started_at=stamp,deadline=(dt.datetime.fromisoformat(stamp)+dt.timedelta(hours=2)).isoformat(timespec='seconds'),command=cmd,diagnostic_timeout=60,platform='mac-mlx',best_id='C1+L3+E5+L5+ASR2',purpose='V5 r-asrctx-01 context200 matched control; no BEST promotion',candidate='r-asrctx-01',control='v9-p-best-mac-audio152-01')
 with Path(str(out)+'.local.log').open('x') as log:p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 record['pid']=p.pid;atomic_write('outputs/handoff/mac-model.json',record);atomic_write(str(out)+'.launch.local.json',record)
 def update(s):
  assert not s['running_jobs']
  s['running_jobs'].append(dict(id=job,platform='mac-mlx',pid=p.pid,status='RUNNING',started_at=stamp,deadline=record['deadline']))
  s['v9_P']['stage']='V2-retry03-monitor;V5-ASRcontext-audio-screen'
  return s
 update_state('outputs/autopilot-state.json',update)
 memory=Path('research/lifemate/P-NOW.md');lines=memory.read_text().splitlines();lines[0]='# P-NOW — v9 ACTIVE, '+stamp
 lines[11]='V5 Mac '+job+' RUNNING PID'+str(p.pid)+',deadline '+record['deadline']+';ASRcontext200 audio152 timeout60,control V4 cùng nền.'
 lines[18]='Theo dõi V2 cách≥10phút và V5 context;chấm so cặp control Mac audio sau khi xong;giữ khóa≤2h.'
 memory.write_text('\n'.join(lines)+'\n');print(json.dumps(record),flush=True)
except BaseException:
 if p is None or p.poll() is not None:lock.rmdir()
 raise
