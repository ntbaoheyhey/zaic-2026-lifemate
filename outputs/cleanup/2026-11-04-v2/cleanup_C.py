exec(open('outputs/cleanup/2026-11-04-v2/cleanup_fs.py').read().split("if __name__=='__main__':")[0])
datasets={x['ref']:x for x in json.load(open(D/'dataset-audit.json'))}
for j,r in remote.items():
 if r.get('status') in ['RUNNING','QUEUED'] or (r.get('status')=='COMPLETE' and r.get('results_files')==0):
  p=R/'outputs/kaggle'/j
  if p.exists() and p not in active:active.append(p)
(D/'active.txt').write_text('\n'.join(sorted(rel(p) for p in active))+'\n')
for item in inv:
 if item['group']!='C':continue
 p=R/item['path'];j=item['path'].split('/')[2];r=remote.get(j,{})
 if r.get('status')!='COMPLETE' or not r.get('results_files'):skip(item['path'],'remote not confirmed COMPLETE with collected results');continue
 why=check(p)
 if why:skip(item['path'],why);continue
 base=R/'outputs/kaggle'/j;res=None
 if '/results/' in item['path']:
  listing=D/('remote-'+j+'-inventory.txt')
  if listing.exists() and all((R/f).name in listing.read_text() for f in item['files']):res=f'KAGGLE_CONFIG_DIR={q(json.load(open("kaggle/accounts.local.json"))[r["account"]])} kaggle kernels output {r["slug"]} -p outputs/kaggle/{j}/results'
 else:
  for m in list(base.glob('dataset/dataset-metadata.json'))+list(base.glob('upload/dataset-metadata.json')):
   ref=json.load(open(m)).get('id');d=datasets.get(ref,{})
   if d.get('rc')==0 and len(d.get('output',''))>80:res=f'KAGGLE_CONFIG_DIR={q(json.load(open("kaggle/accounts.local.json"))[r["account"]])} kaggle datasets download {ref}; extract original package/bundle at {q(item["path"])}';break
 if not res:skip(item['path'],'source output/dataset availability unverified');continue
 size=0
 for f in item['files']:
  p=R/f
  if p.exists():size+=delete_file(p,'C',res,'Completed Kaggle job with results collected; remote source listing verified')
 print('DELETED C',item['path'],round(size/2**30,3),flush=True)
