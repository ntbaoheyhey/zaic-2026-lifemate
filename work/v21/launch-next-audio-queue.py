import datetime,json,subprocess,sys
from pathlib import Path
for account,job in [('acc16','v21-r1-selected-a070-a152-01'),('acc17','v21-c2-selected-a070-a152-01'),('acc7','v21-c3-selected-a152-01')]:
 ready=json.loads((Path('kaggle/jobs')/job/'cpu-preflight.json').read_text());assert ready['passed']
 now=datetime.datetime.now().astimezone();p=Path('research/lifemate/V21-NOW.md');s=p.read_text().splitlines();s[7]=f'Next:launch {account}:{job} selected-checkpoint A152 <=1.5h -> outputs/kaggle/{job};check {(now+datetime.timedelta(minutes=16)).strftime("%H:%M")}VN.';s[-1]='Updated '+now.isoformat();p.write_text('\n'.join(s)+'\n')
 subprocess.run(['git','add','research/lifemate/V21-NOW.md'],check=True);subprocess.run(['git','commit','-m','v21: preregister '+job+' launch'],check=True)
 with (Path('work/v21')/(job+'-launch.log')).open('x') as log:
  subprocess.run([sys.executable,'work/v21/launch-next-audio.py',account,job],stdout=log,stderr=subprocess.STDOUT,check=True)
 subprocess.run(['.venv/bin/python','work/v21/record-launch.py',job],check=True)
 print(json.dumps({'job':job,'account':account,'launched':True}),flush=True)
