"""Score each preserved training boundary using its sole untouched-probe recovery."""
import datetime
import json
import subprocess
import sys
from pathlib import Path
repo=Path.cwd();sys.path[:0]=[str(repo/'scripts'),str(repo/'src')]
from v2010_score import score
parent=sys.argv[1]
allowed={'v21-c2-seg02-r02':'v21-c2-probe-recovery-01','v21-r1-seg02':'v21-r1-probe-recovery-01','v21-c3-seg03':'v21-c3-probe-recovery-01'}
recovery=allowed[parent]
col=repo/'outputs/kaggle'/recovery/'collected'
receipt=json.loads((col/'collection.json').read_text());assert receipt['remote_status']=='COMPLETE'
results=repo/'outputs/handoff/v20/RESULTS.jsonl'
assert not any(json.loads(s).get('run_id')==recovery and json.loads(s).get('status','').startswith('V21_PROBE_') for s in results.read_text().splitlines())
verdict=repo/'outputs/handoff/v20'/(parent+'-verdict')
assert not verdict.exists()
now=datetime.datetime.now().astimezone().isoformat()
p=repo/'research/lifemate/V21-NOW.md';s=p.read_text().splitlines();s[7]=f'Next:score {recovery} locally from preserved {parent};expected outputs/handoff/v20/{parent}-verdict/report.json;no new inference.';s[-1]='Updated '+now;p.write_text('\n'.join(s)+'\n')
r=score(repo/'kaggle/jobs'/parent/'plan.local.json',repo/'outputs/kaggle'/parent/'collected',Path('/Users/bao/Downloads/train+public_test'),verdict,recovery={'recovery_plan':repo/'kaggle/jobs'/recovery/'plan.local.json','recovery':col,'attempts':repo/'outputs/kaggle'/parent/'recovery-evidence'})
e=str((verdict/'report.json').relative_to(repo))
row={'time':now,'run_id':recovery,'parent_job':parent,'status':'V21_PROBE_'+r['guard_status'],'arm':r['arm'],'sources':r['sources_seen'],'h20':r['h20'],'gpu_hours_actual':receipt['gpu_hours_actual'],'continuation_eligible':r['continuation_eligible'],'best_probe':r['best_probe'],'repeated_training_sources':0,'evidence':e}
if 'asr20' in r:row.update(asr20=r['asr20'],asr20_scope=r['asr20_scope'])
results.open('a').write(json.dumps(row)+'\n')
claim=f"Recovered {r['arm']} at {r['sources_seen']} preserved sources: H20 {r['h20']['score']:.6f}, {r['h20']['timeouts']} timeouts, {r['h20']['execution_errors']} execution errors; {r['guard_status']} under v21. Best probe {r['best_probe']['job']}={r['best_probe']['score']:.6f}. Training was not repeated; recovery cost included; {r['remaining_seconds']} seconds remain."
if 'asr20' in r:claim+=f" Cached ASR2 transcript probe {r['asr20']['score']:.6f}, {r['asr20']['timeouts']} timeouts; descriptive only."
(repo/'research/lifemate/V20-FINDINGS.jsonl').open('a').write(json.dumps({'id':recovery+'-verdict','time':now,'claim':claim,'evidence':e,'status':'confirmed'})+'\n')
p=repo/'outputs/handoff/v20/BOARD.md';s=p.read_text().splitlines();entries={recovery:f"| {recovery} | COMPLETE {r['sources_seen']}sources;H20={r['h20']['score']:.6f}/{r['h20']['timeouts']}timeouts/{r['h20']['execution_errors']}errors;{r['guard_status']};{receipt['gpu_hours_actual']:.6f}GPUh | {e} |",parent:f"| {parent} | TRAINING RETAINED {r['sources_seen']}sources;probe recovered once by {recovery};{r['guard_status']} | {e} |"};s=[next((v for k,v in entries.items() if x.startswith('| '+k+' |')),x) for x in s];p.write_text('\n'.join(s)+'\n')
p=repo/'research/lifemate/V21-NOW.md';s=p.read_text().splitlines();claims=json.loads((repo/'outputs/handoff/kaggle-claims.json').read_text())['claims'];s[1]='RUNNING '+','.join(c['account']+':'+c['job'] for c in claims if c['status']=='running' and c.get('session')=='V21');s[7]=f"Next:{r['arm']} at{r['sources_seen']} H20={r['h20']['score']:.6f}/{r['guard_status']};"+('prepare exact optimizer/cursor continuation and evaluate selected checkpoint.' if r['continuation_eligible'] else 'retain best probe and complete its required audio measurements.');s[-1]='Updated '+now;p.write_text('\n'.join(s)+'\n')
subprocess.run(['git','add','research/lifemate/V21-NOW.md','research/lifemate/V20-FINDINGS.jsonl'],check=True);subprocess.run(['git','add','-u','outputs/handoff/v20/BOARD.md','outputs/handoff/v20/RESULTS.jsonl'],check=True);subprocess.run(['git','commit','-m','v21: score '+recovery+' without replaying training'],check=True)
print(json.dumps(row))
