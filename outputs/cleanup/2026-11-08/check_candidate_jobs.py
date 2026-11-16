import os,json,pathlib,subprocess,concurrent.futures,datetime
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08';refs=json.loads((O/'job-refs.json').read_text());accounts=json.loads((R/'kaggle/accounts.local.json').read_text());audio=json.loads((O/'audio-duplicates.json').read_text());jobs=set(x['path'].split('/')[2] for x in audio)
jobs.update(['v71-a-llm-fast-a152-01','v71-a-llm-fast-a152-02','v71-a-llm-fast-a152-03','v6-ft-main-epoch-01','v8-r-main-merge-fp16-01'])
def check(j):
 x=refs.get(j);p=R/'outputs/kaggle'/j;has=any((p/'results').rglob('*')) if (p/'results').exists() else False
 if not x or x['account'] not in accounts or x['account'] in ['acc5','acc7']:return {'job':j,'status':'UNVERIFIED_OR_PROTECTED','has_results':has}
 folder=pathlib.Path(accounts[x['account']]).expanduser();env=os.environ.copy();env['KAGGLE_CONFIG_DIR']=str(folder)
 if (folder/'access_token').is_file():env['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
 try:
  z=subprocess.run([str(pathlib.Path.home()/'.kaggle-venv/bin/kaggle'),'kernels','status',x['slug']],env=env,capture_output=True,text=True,timeout=45)
  status=z.stdout.strip().rsplit('status ',1)[-1].strip('"') if not z.returncode else 'CHECK_FAILED'
  return {'job':j,'account':x['account'],'status':status,'exit':z.returncode,'has_results':has,'checked_at':datetime.datetime.now().isoformat()}
 except Exception as e:return {'job':j,'status':type(e).__name__,'has_results':has}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(check,sorted(jobs)))
(O/'candidate-job-status.json').write_text(json.dumps(rows,indent=2)+'\n')
for x in rows:print(x['job'],x['status'],'results',x['has_results'])
