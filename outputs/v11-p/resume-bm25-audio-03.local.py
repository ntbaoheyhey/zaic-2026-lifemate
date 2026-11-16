import copy,hashlib,json,os,shutil,sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
sys.path[:0]=['src','scripts']
from autopilot_state import update_state,locked,atomic_write,now
from lifemate import cli
from lifemate.data import select_rows
from l10_dynamic_fewshot import DynamicBank
base=Path('outputs/v11-p');old=base/'v11-p-main-bm25-audio152-01.jsonl'
stop=json.loads((base/'pause-20261105-0834.json').read_text())
def sha(path):
 with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for p,expected in stop['preserved_files_sha256'].items():assert sha(p)==expected,p
run=json.loads(old.with_suffix('.run.json').read_text());control=json.loads(Path('outputs/v10-d/main-audio152-01.run.json').read_text())
assert run['source_sha256']==control['source_sha256'] and run['models']==control['models']
for name,expected in run['source_sha256'].items():assert sha(Path('src/lifemate')/name)==expected,name
assert DynamicBank('outputs/e5-fewshot-bank-v4-02').pin==run['config']['fewshot_provenance']
for field,kind in [('model','llm'),('asr_model','asr')]:
 for name,expected in run['models'][kind]['conversion']['output_sha256'].items():assert sha(Path(run['config'][field])/name)==expected,(kind,name)
today=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()
for part in [old,*map(Path,control['parts'])]:
 meta=json.loads(part.with_suffix('.run.json').read_text())
 assert datetime.fromisoformat(meta['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date()==today
root=Path('../../../Downloads/train+public_test');rows=select_rows(root,'train','outputs/dev-ab.json','dev-A');ids=[r['id'] for r in rows]
assert len(ids)==152 and sha(root/'train/train.jsonl')==run['dataset_sha256']
assert sha('outputs/dev-ab.json')==run['manifest_sha256']
pred=[json.loads(l) for l in old.read_text().splitlines()];trace=[json.loads(l) for l in old.with_suffix('.traces.jsonl').read_text().splitlines()]
assert [r['id'] for r in pred]==[r['id'] for r in trace]==ids[:118]
assert shutil.disk_usage('.').free>=120*2**30
part=base/'v11-p-main-bm25-audio-part1-02.jsonl';remaining=base/'v11-p-main-bm25-audio-part2-02.jsonl'
for p,subset in [(base/'bm25-prefix118-02.manifest.json',ids[:118]),(base/'bm25-remaining34-02.manifest.json',ids[118:])]:
 assert not p.exists();atomic_write(p,{'version':1,'dataset_sha256':run['dataset_sha256'],'source':'outputs/dev-ab.json','partitions':{'dev-A':subset}})
for ext in ['.jsonl','.traces.jsonl','.asr.json']:
 target=part.with_suffix(ext);assert not target.exists();target.write_bytes(old.with_suffix(ext).read_bytes())
meta=copy.deepcopy(run);meta.update(status='complete',samples=118,selection_sha256=hashlib.sha256('\n'.join(ids[:118]).encode()).hexdigest(),manifest_sha256=sha(base/'bm25-prefix118-02.manifest.json'),completed_at=stop['time'],materialization={'kind':'verified paired prefix of interrupted run','source':str(old),'stop_report':str(base/'pause-20261105-0834.json'),'source_hashes':stop['preserved_files_sha256'],'no_inference_repeated':True})
meta['config'].update(output=str(part),manifest=str(base/'bm25-prefix118-02.manifest.json'))
assert not part.with_suffix('.run.json').exists();atomic_write(part.with_suffix('.run.json'),meta)
plan=json.loads((base/'bm25-audio-supervised-plan-02.json').read_text());command=plan['command']
command[command.index('--output')+1]=str(remaining);command[command.index('--manifest')+1]=str(base/'bm25-remaining34-02.manifest.json')
assert not remaining.exists();captured=[]
def check(args,selected,*rest):
 assert [r['id'] for r in selected]==ids[118:] and args.timeout==60 and args.asr_model and not args.transcripts
 captured.append(len(selected))
with patch.object(sys,'argv',['lifemate',*command[2:]]),patch.object(cli,'run_inference',side_effect=check):cli.main()
assert captured==[34]
job='v11-p-main-bm25-audio-part2-02'
supervised=['.venv-full/bin/python','scripts/p11_mac_job.py','--job',job,'--output',str(base/(job+'-supervisor')),'--seconds','2700','--',*command]
plan={'job':job,'status':'prepared-waiting-R-lock','created_at':now(),'prefix':str(part),'remaining':str(remaining),'aggregate':str(base/'v11-p-main-bm25-audio152-02.jsonl'),'command':command,'supervisor_command':supervised,'environment':{'PYTHONPATH':'src:scripts'},'preflight':{'paired_prefix':118,'remaining':34,'same_day':str(today),'source_files_verified':len(run['source_sha256']),'model_and_asr_hashes_verified':True,'no_model_loaded':True},'next_mac_owner':'R'}
atomic_write(base/'bm25-audio-resume-plan-02.json',plan)
def resume(s):
 s.update(user_paused=False,status='running',resumed_at=now(),next_step='Finish34remaining BM25 audio, merge immutable118+34,score152; then yield Mac toR')
 s['v11'].update(user_paused=False,resumed_at=now(),current_step='P2 BM25 audio resume34 prepared',mac_job=job,next_step=s['next_step'])
 return s
update_state('outputs/autopilot-state.json',resume)
with locked('outputs/handoff/candidates.json'):
 p=Path('outputs/handoff/candidates.json');s=json.loads(p.read_text());s['P_v11'].update(user_paused=False,status='resumed-waiting-R-lock',updated_at=now(),mac_job=job,next_mac_owner='R',note='User resumed P; completing34remaining in fresh output after118 verified prefix. Same-day/source/model hashes pass. R currently owns part0; P waits for release, then bounds its own remaining34 to2700s.');atomic_write(p,s)
p=Path('research/lifemate/P-NOW.md');s=p.read_text().replace('# P-NOW — v11 PAUSED by user','# P-NOW — v11 ACTIVE').replace('user_paused=true; người dùng mang Mac ra ngoài; không tự tiếp tục đến khi có lệnh.','user_paused=false; người dùng tiếp tục09:41VN; đã kiểm4outputSHA,19core/model/ASR,controlcùngngày.').replace('P supervisor43159/worker43160/queue39883 đã dừng08:34:24VN; khóa Mac đã nhả.','R3part0 giữMac09:42→deadline10:27;P chờ BM25audio34 mới:outputs/v11-p/bm25-audio-resume-plan-02.json; supervisor2700s.').replace('Chờ người dùng resume. Cùng ngày:kiểm hash/control rồi chạy34còn lại ở output mới,aggregate mới;không ghiđè.','Chạy34còn lại→ghép118+34 thành audio152-02→score-mac-retrieval.local.py audio→trảMacchoR.').replace('Khác ngày:renew control/screen cùng ngày;không qualify mixed-day partial. Trả lượt Mac choR theo handoff khiresume.','Prefix118 được materialize với provenance riêng; không sửa output cũ; khôngchấmpartial.')
assert len(s.splitlines())<=30
t=p.with_suffix('.tmp');t.write_text(s);os.replace(t,p)
entry={'id':'P11-044','time':now(),'claim':'User resumes P same-day09:41VN. Verified interrupted118paired outputs and4SHA,19core/model/ASR/bank/data/control identities. Fresh prefix118 materialized without rerunning;34remaining CLIpreflightPASS in newoutput,2700s supervisor plan. R claimed Mac09:42 during preparation, so P waits; no R changes. No openKaggleclaims,disk456GiB; originaloutputs immutable.','evidence':'outputs/v11-p/bm25-audio-resume-plan-02.json','status':'confirmed'}
p=Path('research/lifemate/P-FINDINGS.jsonl');assert entry['id'] not in p.read_text();f=p.open('a');f.write(json.dumps(entry,ensure_ascii=False)+'\n');f.close()
print(json.dumps(plan['preflight']))
