import pathlib,json,os,subprocess,concurrent.futures
R=pathlib.Path.cwd();D=R/'outputs/cleanup/2026-11-04-v2';acc=json.load(open('kaggle/accounts.local.json'));remote={x['job']:x for x in json.load(open(D/'remote-audit.json'))};inv=json.load(open(D/'inventory.json'));queries={}
for x in inv:
 if x['group']!='C' or x['active'] or x['recent2h']:continue
 job=x['path'].split('/')[2];r=remote.get(job,{})
 if r.get('status')!='COMPLETE' or not r.get('results_files'):continue
 base=R/'outputs/kaggle'/job
 for m in list(base.glob('dataset/dataset-metadata.json'))+list(base.glob('upload/dataset-metadata.json')):
  ref=json.load(open(m)).get('id')
  if ref:queries[ref]=r['account']
def query(arg):
 ref,a=arg;p=pathlib.Path(acc[a]).expanduser();env=os.environ.copy();env['KAGGLE_CONFIG_DIR']=str(p)
 if (p/'access_token').exists():env['KAGGLE_API_TOKEN']=(p/'access_token').read_text().strip()
 z=subprocess.run([str(pathlib.Path.home()/'.kaggle-venv/bin/kaggle'),'datasets','files',ref,'--page-size','200'],env=env,capture_output=True,text=True,timeout=60)
 (D/('dataset-'+ref.replace('/','--')+'.txt')).write_text(z.stdout+z.stderr);return {'ref':ref,'account':a,'rc':z.returncode,'output':z.stdout[:4000]}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:out=list(ex.map(query,queries.items()))
(D/'dataset-audit.json').write_text(json.dumps(out,indent=2));print('DATASETS',len(out),'PASS',sum(x['rc']==0 for x in out))
