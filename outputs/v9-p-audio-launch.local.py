import datetime as dt,json,os,shutil,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,'scripts')
from autopilot_state import atomic_write,now,update_state
job='v9-p-best-mac-audio152-01';out=Path('outputs')/job
assert shutil.disk_usage('.').free/2**30>=120
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
gold=json.loads(Path('outputs/v9-p-best-mac-gold152-02.run.json').read_text());assert gold['status']=='complete',gold['status']
lock=Path('outputs/handoff/mac-model.lockdir');lock.mkdir()
try:
    assert not out.with_suffix('.launch.local.json').exists()
    cmd=json.loads(Path('outputs/v9-p-best-mac-gold152-02.launch.local.json').read_text())['command']
    cmd[cmd.index('--output')+1]=str(out)+'.jsonl'
    cmd.extend(['--asr-model','models/v7-b-asr2-8bit-01','--asr-backend','mlx','--asr-language','Vietnamese'])
    stamp=now();record=dict(session='P',job=job,status='running',started_at=stamp,deadline=(dt.datetime.fromisoformat(stamp)+dt.timedelta(hours=2)).isoformat(timespec='seconds'),command=cmd,diagnostic_timeout=60,platform='mac-mlx',best_id='C1+L3+E5+L5+ASR2',purpose='V4 matched Mac audio control; no Kaggle BEST promotion')
    with Path(str(out)+'.local.log').open('x') as log:
        p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    record['pid']=p.pid
    atomic_write('outputs/handoff/mac-model.json',record);atomic_write(str(out)+'.launch.local.json',record)
    def update(s):
        assert not s['running_jobs'], 'Reconcile old P jobs before launch'
        s['running_jobs'].append(dict(id=job,platform='mac-mlx',pid=p.pid,status='RUNNING',started_at=stamp,deadline=record['deadline']))
        s['v9_P']['stage']='V2-retry02-monitoring;V4-Mac-audio-running'
        return s
    update_state('outputs/autopilot-state.json',update)
    memory=Path('research/lifemate/P-NOW.md');lines=memory.read_text().splitlines()
    lines[0]='# P-NOW — v9 ACTIVE, '+stamp
    lines[11]='V4 Mac '+job+' RUNNING PID'+str(p.pid)+',start '+stamp+',deadline '+record['deadline']+';ASR2 live audio152 timeout60.'
    lines[18]='Theo dõi V2 cách≥10phút và V4 audio152; xong control audio thì chạy ứng viên r-asrctx-01 context200 trên Mac cùng nền.'
    memory.write_text('\n'.join(lines)+'\n')
    print(json.dumps(record),flush=True)
except BaseException:
    lock.rmdir();raise
