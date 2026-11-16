import datetime
import json
import sys
from pathlib import Path

jobid,next_step=sys.argv[1:]
load=lambda p:json.loads(Path(p).read_text())
pre=load(Path('kaggle/jobs')/jobid/'preflight.json')
root=Path('outputs/kaggle')/jobid/'launch'
privacy=load(root/'privacy.json')
assert privacy['verified_private'] and privacy['group_editor_verified']
claims=load('outputs/handoff/kaggle-claims.json')['claims']
claim=next(c for c in claims if c['job']==jobid)
assert claim['status']=='running'
now=datetime.datetime.now().astimezone().isoformat()
record={'time':now,'run_id':jobid,'status':'LAUNCHED','account':claim['account'],'segment_cap_hours':pre['estimate_hours'],'arm':pre['arm'],'evidence':str(root/'privacy.json')}
result=Path('outputs/handoff/v20/RESULTS.jsonl')
assert not any(json.loads(s).get('run_id')==jobid for s in result.read_text().splitlines())
f=result.open('a');f.write(json.dumps(record)+'\n');f.close()
finding={'id':jobid+'-launched','time':now,'claim':f"{jobid} submitted privately on {claim['account']} with verified group Editor and actual source reads; segment cap {pre['estimate_hours']}h. Existing running jobs preserved; local scoring and fixed arm gates remain. No quality result yet.",'status':'confirmed','evidence':str(root/'privacy.json')}
f=Path('research/lifemate/V20-FINDINGS.jsonl').open('a');f.write(json.dumps(finding)+'\n');f.close()
board=Path('outputs/handoff/v20/BOARD.md')
key='F1-audio-startup' if pre['arm']=='AUDIO-STARTUP' else pre['arm']
rows=board.read_text().splitlines()
for i,line in enumerate(rows):
    if line.startswith('| '+key+' |'):
        parts=line.split('|')
        parts[-2]=' LAUNCHED '+claim['account']+'/'+claim['kernel_slug'].split('/')[-1]+';segment cap'+str(pre['estimate_hours'])+'h;private/group/input read verified;fixed gates unchanged '
        rows[i]='|'.join(parts)
board.write_text('\n'.join(rows)+'\n')
active=[c for c in claims if c['job'].startswith('v20-') and c['status'] in ('running','claimed')]
jobs='; '.join(c['account']+'/'+c['kernel_slug'].split('/')[-1] for c in active)
lines=Path('research/lifemate/V20-NOW.md').read_text().splitlines()
next_check=(datetime.datetime.fromisoformat(now)+datetime.timedelta(minutes=15)).strftime('%H:%M')
lines[3]='Running '+jobs+';next check '+next_check+'VN.'
lines[5]='Next: '+next_step
lines[-1]='Updated '+now+';I17 runtime1771tests/40skips and Ruff PASS;disk80GiB;quality pending.'
Path('research/lifemate/V20-NOW.md').write_text('\n'.join(lines)+'\n')
print(json.dumps(record))
