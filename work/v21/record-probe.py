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
p=Path('research/lifemate/V21-NOW.md');s=p.read_text().splitlines();s[4]='P2 C1 recovery03/C2seg02r02 prepared;full suite running;C3 at480 H20=37.5/0timeouts CONTINUE;best42.833333 at240.';s[5]='P3 R1 at208 sources:H20=63.166667/2timeouts;cached ASR20=40/0timeouts;CONTINUE on new account,acc1 quota1.359h.';s[7]='Next:prepare R1seg02/C3seg03 exact cursor;C1/C2 retry full suite pending;CUDA20 acc11 check16:02VN.';s[-1]='Updated '+now;p.write_text('\n'.join(s)+'\n')
subprocess.run(['git','add','research/lifemate/V21-NOW.md','research/lifemate/V20-FINDINGS.jsonl'],check=True);subprocess.run(['git','add','-u','outputs/handoff/v20/BOARD.md','outputs/handoff/v20/RESULTS.jsonl'],check=True);subprocess.run(['git','commit','-m','v21: retain '+job+' probe verdict'],check=True)
print(json.dumps(row))
