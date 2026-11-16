"""Score each completed v21 audio job once and record its audio-led decision."""
import datetime,json,subprocess,sys
from pathlib import Path
repo=Path.cwd();sys.path[:0]=[str(repo/'scripts'),str(repo/'src')]
from v21_audio import score
job=sys.argv[1]
collected=repo/'outputs/kaggle'/job/'collected'
verdict=repo/'outputs/handoff/v20'/(job+'-verdict')
results=repo/'outputs/handoff/v20/RESULTS.jsonl'
assert not any(json.loads(s).get('run_id')==job and json.loads(s).get('status','').startswith('V21_AUDIO_') for s in results.read_text().splitlines())
collection=json.loads((collected/'collection.json').read_text());assert collection['remote_status']=='COMPLETE'
report=score(repo/'kaggle/jobs'/job/'plan.local.json',collected,repo/'outputs/handoff/v20/g1-evaluation-input-02',Path('/Users/bao/Downloads/train+public_test'),verdict)
now=datetime.datetime.now().astimezone().isoformat();panel=report['panels']['A152'];e=str((verdict/'report.json').relative_to(repo))
p=repo/'research/lifemate/V21-NOW.md';lines=p.read_text().splitlines();claims=json.loads((repo/'outputs/handoff/kaggle-claims.json').read_text())['claims'];running=[c['account']+':'+c['job'] for c in claims if c['status'] in {'claimed','running'} and c.get('session')=='V21'];lines[1]='RUNNING '+','.join(running);lines[7]=f"Next:latest {job} A152={panel['score']:.6f}/{panel['execution_errors']}errors;"+('prepare public shards;validate S2 before handoff.' if report['public_candidate'] else 'below34.4;collect remaining audio jobs and recover untouched training probes.');lines[-1]='Updated '+now;p.write_text('\n'.join(lines)+'\n')
row={'time':now,'run_id':job,'status':report['status'],'A152':{k:panel[k] for k in ['score','complete','expected','timeouts','execution_errors']},'alpha':report['alpha'],'public_candidate':report['public_candidate'],'s2_disaster_pending':report['s2_disaster_pending'],'gpu_hours_actual':report['gpu_hours_actual'],'evidence':e}
results.open('a').write(json.dumps(row)+'\n')
claim=f"First complete152-sample audio measurement {job}: {panel['score']:.6f}, {panel['timeouts']} timeouts, {panel['execution_errors']} execution errors, alpha{report['alpha']}; "+('eligible for public under v21, S2 disaster checks still required; no promotion.' if report['public_candidate'] else 'below34.4, no public measurement under v21. No previous inference replayed.')
(repo/'research/lifemate/V20-FINDINGS.jsonl').open('a').write(json.dumps({'id':job+'-audio-verdict','time':now,'claim':claim,'evidence':e,'status':'confirmed'})+'\n')
p=repo/'outputs/handoff/v20/BOARD.md';lines=p.read_text().splitlines();entry=f"| {job} | COMPLETE A152{panel['score']:.6f}/{panel['timeouts']}timeouts/{panel['execution_errors']}errors;"+('PUBLIC eligible,S2pending' if report['public_candidate'] else 'NO PUBLIC below34.4')+f";{report['gpu_hours_actual']:.6f}GPUh | {e} |";assert any(s.startswith('| '+job+' |') for s in lines);p.write_text('\n'.join(entry if s.startswith('| '+job+' |') else s for s in lines)+'\n')
subprocess.run(['git','add','research/lifemate/V21-NOW.md','research/lifemate/V20-FINDINGS.jsonl'],check=True);subprocess.run(['git','add','-u','outputs/handoff/v20/BOARD.md','outputs/handoff/v20/RESULTS.jsonl'],check=True);subprocess.run(['git','commit','-m','v21: score '+job+' audio'],check=True);print(json.dumps(row))
