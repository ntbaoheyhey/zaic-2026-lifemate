"""Restore exact staging duplicates removed by cleanup-v4; no inference or training."""
import argparse,hashlib,json,pathlib,shutil
R=pathlib.Path(__file__).resolve().parents[3];O=pathlib.Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--path',required=True);a=p.parse_args()
def sha(f):
 h=hashlib.sha256()
 for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
rows=json.loads((O/'delete-plan.json').read_text());matches=[x for x in rows if x['path']==a.path];assert len(matches)==1
for x in matches[0]['files']:
 source=pathlib.Path(x['source']);dest=R/x['path'];assert str(dest).startswith(str(R)+'/')
 with source.open('rb') as f:assert sha(f)==x['sha256']
 if dest.exists():
  with dest.open('rb') as f:assert sha(f)==x['sha256']
 else:dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
print('Restored',len(matches[0]['files']),'verified files')
