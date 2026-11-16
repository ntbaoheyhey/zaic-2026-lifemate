import pathlib,json,os,subprocess,concurrent.futures,datetime,re
R=pathlib.Path.cwd();D=R/'outputs/cleanup/2026-11-04-v2';cli=str(pathlib.Path.home()/'.kaggle-venv/bin/kaggle');acc=json.load(open('kaggle/accounts.local.json'))
claims=json.load(open('outputs/handoff/kaggle-claims.json'))['claims'];old=json.load(open('outputs/cleanup/2026-11-04/run-1448/jobs-account-map.json'))
inv=json.load(open(D/'inventory.json'));jobs={p['path'].split('/')[2] for p in inv if p['path'].startswith('outputs/kaggle/')};jobs|={c['job'] for c in claims if c.get('status') in ['running','claimed']}
jobs.add('v6-ft-fast-epoch-01')
configs={};owners={}
for a,c in acc.items():
 p=pathlib.Path(c).expanduser();env=os.environ.copy();env['KAGGLE_CONFIG_DIR']=str(p);token=p/'access_token'
 if token.exists():env['KAGGLE_API_TOKEN']=token.read_text().strip()
 configs[a]=env
 if (p/'kaggle.json').exists():owners[json.load(open(p/'kaggle.json')).get('username')]=a

def check(j):
 cs=[c for c in claims if c.get('job')==j];account=cs[-1]['account'] if cs else old.get(j,{}).get('account');slug=cs[-1].get('kernel_slug') if cs else None
 metas=list((R/'outputs/kaggle'/j).glob('**/kernel-metadata.json'))+list((R/'kaggle/jobs'/j).glob('**/kernel-metadata.json'))
 if metas:
  m=json.load(open(metas[0]));slug=m.get('id',slug);account=account or owners.get((slug or '').split('/')[0])
 if not slug or '/' not in slug or not account:return {'job':j,'account':account,'slug':slug,'status':'UNKNOWN','reason':'no verified account or slug'}
 out=subprocess.run([cli,'kernels','status',slug],env=configs[account],text=True,capture_output=True,timeout=60)
 status=next((s for s in ['COMPLETE','RUNNING','QUEUED','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'] if re.search(r'\b'+s+r'\b',out.stdout)), 'UNKNOWN')
 rec={'job':j,'account':account,'slug':slug,'status':status,'status_rc':out.returncode,'checked_at':datetime.datetime.now().astimezone().isoformat(),'results_files':sum(1 for p in (R/'outputs/kaggle'/j/'results').rglob('*') if p.is_file())}
 (D/('remote-'+j+'-status.txt')).write_text(out.stdout+out.stderr)
 if status=='COMPLETE':
  q=subprocess.run([cli,'kernels','output',slug,'--file-pattern','(?!)','--page-size','200','-p',str(D/'remote-no-download')],env=configs[account],capture_output=True,text=True,timeout=90)
  (D/('remote-'+j+'-files.txt')).write_text(q.stdout+q.stderr);rec['output_list_rc']=q.returncode;rec['output_list_bytes']=len(q.stdout)
 print(j,status,flush=True);return rec
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 results=list(ex.map(check,sorted(jobs)))
(D/'remote-audit.json').write_text(json.dumps(results,indent=2))
print('DONE',len(results),flush=True)
