import json,os,subprocess,datetime,pathlib
r=pathlib.Path.cwd();o=r/'outputs/cleanup/2026-11-08'
a=json.loads((r/'kaggle/accounts.local.json').read_text());claims=json.loads((r/'outputs/handoff/kaggle-claims.json').read_text())['claims'];records=[]
for c in claims:
 if c.get('account') in ['acc5','acc7'] or c.get('status') not in ['running','queued','claimed']:continue
 p=pathlib.Path(a[c['account']]).expanduser();env=os.environ.copy();env['KAGGLE_CONFIG_DIR']=str(p)
 if (p/'access_token').is_file():env['KAGGLE_API_TOKEN']=(p/'access_token').read_text().strip()
 try:
  v=subprocess.run([str(pathlib.Path.home()/'.kaggle-venv/bin/kaggle'),'kernels','status',c['kernel_slug']],env=env,capture_output=True,text=True,timeout=50)
  status=v.stdout.strip().rsplit('status ',1)[-1].strip('"') if v.returncode==0 else 'CHECK_FAILED'
  records.append({'account':c['account'],'job':c['job'],'slug':c['kernel_slug'].split('/')[-1],'exit':v.returncode,'status':status,'checked_at':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat()})
 except Exception as e:records.append({'account':c['account'],'job':c['job'],'error':type(e).__name__})
(o/'kaggle-status.json').write_text(json.dumps(records,indent=2)+'\n');print(json.dumps(records,indent=2))
