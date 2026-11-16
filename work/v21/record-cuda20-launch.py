import datetime,json,subprocess,sys
from pathlib import Path
job=sys.argv[1];e=f'outputs/kaggle/{job}/launch/privacy.json';privacy=json.loads(Path(e).read_text());assert privacy['verified_private'] and privacy['group_editor_verified']
now=datetime.datetime.now().astimezone().isoformat();claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'];claim=next(c for c in claims if c['job']==job);assert claim['status']=='running'
p=Path('outputs/handoff/v20/RESULTS.jsonl');rows=[json.loads(x) for x in p.read_text().splitlines()];assert not any(x.get('run_id')==job and x.get('status')=='LAUNCHED' for x in rows)
p.open('a').write(json.dumps({'time':now,'run_id':job,'status':'LAUNCHED','account':claim['account'],'cap_hours':claim['gpu_hours_estimate'],'evidence':e})+'\n')
Path('research/lifemate/V20-FINDINGS.jsonl').open('a').write(json.dumps({'id':job+'-launched','time':now,'claim':f'{job} first private version launched on{claim["account"]} after fresh idle/quota/source reads and shared claim lock. Competition-group Editor and source attachments verified;cap{claim["gpu_hours_estimate"]}h within cumulativearmbudget. CUDA20 qualification only;retained I22 reference predictions stay local;no BEST promotion or final package.','evidence':e,'status':'confirmed'})+'\n')
p=Path('research/lifemate/V21-NOW.md');s=p.read_text().splitlines();s[1]='RUNNING '+','.join(c['account']+':'+c['job'] for c in claims if c['status']=='running');s[-1]='Updated '+now;p.write_text('\n'.join(s)+'\n')
p=Path('outputs/handoff/v20/BOARD.md');s=p.read_text().splitlines();line=f'| {job} | LAUNCHED {now[11:16]};{claim["account"]};cap{claim["gpu_hours_estimate"]}h;exact checkpoint/source preserved | {e} |'
if any(row.startswith('| '+job+' |') for row in s):s=[line if row.startswith('| '+job+' |') else row for row in s]
else:s.append(line)
p.write_text('\n'.join(s)+'\n')
subprocess.run(['git','add','research/lifemate/V21-NOW.md','research/lifemate/V20-FINDINGS.jsonl'],check=True);subprocess.run(['git','add','-u','outputs/handoff/v20/BOARD.md','outputs/handoff/v20/RESULTS.jsonl'],check=True);subprocess.run(['git','commit','-m','v21: launch '+job],check=True)
print(json.dumps({'job':job,'launched':True,'account':claim['account'],'cap_hours':claim['gpu_hours_estimate']}))
