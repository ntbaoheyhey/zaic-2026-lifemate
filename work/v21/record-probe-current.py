import datetime,json,subprocess,sys
from pathlib import Path
job=sys.argv[1];relative=f'outputs/handoff/v20/{job}-verdict/report.json';r=json.loads(Path(relative).read_text());c=json.loads((Path('outputs/kaggle')/job/'collected/collection.json').read_text());now=datetime.datetime.now().astimezone().isoformat()
p=Path('outputs/handoff/v20/RESULTS.jsonl');assert not any(json.loads(x).get('run_id')==job and json.loads(x).get('status','').startswith('V21_PROBE') for x in p.read_text().splitlines())
row={'time':now,'run_id':job,'status':'V21_PROBE_'+r['guard_status'],'arm':r['arm'],'sources':r['sources_seen'],'h20':r['h20'],'gpu_hours_actual':c['gpu_hours_actual'],'continuation_eligible':r['continuation_eligible'],'best_probe':r['best_probe'],'evidence':relative}
if 'asr20' in r:row.update(asr20=r['asr20'],asr20_scope=r['asr20_scope'])
p.open('a').write(json.dumps(row)+'\n')
claim=f"{r['arm']} at {r['sources_seen']} sources: H20 {r['h20']['score']:.6f}, {r['h20']['timeouts']} timeouts, {r['h20']['execution_errors']} errors; {r['guard_status']} under v21. Best probe is {r['best_probe']['job']} at {r['best_probe']['score']:.6f}. Exact optimizer/RNG/cursor retained; {r['remaining_seconds']} seconds remain."
if 'asr20' in r:claim+=f" Cached ASR2 text probe is {r['asr20']['score']:.6f}, {r['asr20']['timeouts']} timeouts, {r['asr20']['execution_errors']} errors; descriptive, not end-to-end A152."
Path('research/lifemate/V20-FINDINGS.jsonl').open('a').write(json.dumps({'id':job+'-probe-verdict','time':now,'claim':claim,'evidence':relative,'status':'confirmed'})+'\n')
p=Path('outputs/handoff/v20/BOARD.md');s=p.read_text().splitlines();entry=f"| {job} | COMPLETE {r['sources_seen']} sources;H20 {r['h20']['score']:.6f}/{r['h20']['timeouts']} timeouts/{r['h20']['execution_errors']} errors;{r['guard_status']};{c['gpu_hours_actual']:.6f} GPUh | {relative} |";s=[entry if x.startswith('| '+job+' |') else x for x in s];p.write_text('\n'.join(s)+'\n')
p=Path('research/lifemate/V21-NOW.md');s=p.read_text().splitlines()
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
s[1]='RUNNING '+','.join(c['account']+':'+c['job'] for c in claims if c['status']=='running' and c.get('session')=='V21')
latest={}
for raw in Path('outputs/handoff/v20/RESULTS.jsonl').read_text().splitlines():
 item=json.loads(raw)
 if item.get('status','').startswith('V21_PROBE_') and item.get('arm') in {'C2','C3','R1'}:
  latest[item['arm']]=item
def brief(arm):
 item=latest[arm]
 return f'{arm}cursor{item["sources"]} H20={item["h20"]["score"]:.6f}/{item["status"].removeprefix("V21_PROBE_")}'
s[4]='P2 C1closed;'+brief('C2')+';'+brief('C3')+'.'
if r['arm']=='R1':
 s[5]='P3 '+brief('R1')+';best='+latest['R1']['best_probe']['job']+f'/H20={latest["R1"]["best_probe"]["score"]:.6f};audio selection remains A152/public.'
s[7]='Next:continue eligible exact optimizer/cursor within remaining arm budget;collect scheduled public/audio outputs;measure new selected checkpoints once.'
s[-1]='Updated '+now;p.write_text('\n'.join(s)+'\n')
subprocess.run(['git','add','research/lifemate/V21-NOW.md','research/lifemate/V20-FINDINGS.jsonl'],check=True);subprocess.run(['git','add','-u','outputs/handoff/v20/BOARD.md','outputs/handoff/v20/RESULTS.jsonl'],check=True);subprocess.run(['git','commit','-m','v21: retain '+job+' probe verdict'],check=True)
print(json.dumps(row))
