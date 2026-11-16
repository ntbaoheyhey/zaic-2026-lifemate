from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import os,json,subprocess,shutil,signal,hashlib
job='l10-dynamic-gold152-01'
def now(): return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
def atomic(p,d):
 p=Path(p); t=p.with_suffix(p.suffix+'.tmp-L'); t.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n'); t.replace(p)
assert shutil.disk_usage('.').free/2**30>=120
out=Path('outputs')/job
assert not out.with_suffix('.jsonl').exists()
lock=Path('outputs/handoff/mac-model.lockdir'); lock.mkdir()
owner={'session':'L','job':job,'started_at':now().isoformat(timespec='seconds'),'deadline':(now()+timedelta(hours=1)).isoformat(timespec='seconds'),'status':'running'}
atomic(lock/'owner.json',owner)
cmd=['../../.venv-full/bin/python','scripts/l10_dynamic_fewshot.py','infer','--root','data','--manifest','outputs/dev-ab.json','--partition','dev-A','--split','train','--backend','mlx','--controller','native','--model','models/qwen3.5-4b-4bit','--block-repeated-calls','--fewshot-bank','outputs/e5-fewshot-bank-v4-02','--fewshot-token-budget','2048','--min-generation-seconds','3','--timeout','60','--max-steps','10','--max-tokens','256','--context-limit','16384','--output',str(out)+'.jsonl']
env=dict(os.environ,PYTHONPATH='src:scripts',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
try:
 with Path(str(out)+'.local.log').open('x') as log:
  p=subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  owner.update(pid=p.pid,command=cmd,control='v9-p-best-mac-gold152-02',script_sha256=hashlib.sha256(Path(cmd[1]).read_bytes()).hexdigest())
  atomic('outputs/handoff/mac-model.json',owner); atomic(str(out)+'.launch.local.json',owner)
  handoff=Path('outputs/handoff/research-v10.json'); hlock=handoff.with_suffix('.lockdir'); hlock.mkdir()
  try:
   d=json.loads(handoff.read_text()); d['L'].update(stage='L4 dynamic gold152 running; L1/L2 source audit',job=owner,mac_release_expected=owner['deadline']); atomic(handoff,d)
  finally: hlock.rmdir()
  mem=Path('research/lifemate/L-NOW.md'); s=mem.read_text(); s=s.replace('- Đĩa510GiB; không job L, chuẩn bị lấy khóaMac tối đa1h.','- Đĩa510GiB; job '+job+' RUNNING PID'+str(p.pid)+'; khóaMac đến '+owner['deadline']+'.'); s=s.replace('- Bước kế tiếp: claimMac/chạy BM25 gold152; trong lúc chạy hoàn tất literature primary sources.','- Bước kế tiếp: hoàn tất L1/L2 nguồn thật trong khi theo dõi BM25; xong thì score paired control.')
  mem.write_text(s)
  print(json.dumps(owner),flush=True)
  try: rc=p.wait(timeout=3540)
  except subprocess.TimeoutExpired:
   os.killpg(p.pid,signal.SIGINT)
   try: rc=p.wait(timeout=20)
   except subprocess.TimeoutExpired: os.killpg(p.pid,signal.SIGTERM); rc=p.wait(timeout=20)
  atomic(str(out)+'.exit.local.json',{'job':job,'exit_code':rc,'finished_at':now().isoformat(timespec='seconds')})
  print('finished',rc,flush=True)
finally:
 if (lock/'owner.json').exists() and json.loads((lock/'owner.json').read_text()).get('job')==job:
  (lock/'owner.json').unlink(); lock.rmdir()
