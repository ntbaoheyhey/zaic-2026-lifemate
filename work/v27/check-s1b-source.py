import hashlib,json,os,subprocess
from pathlib import Path
from datetime import datetime
root=Path.cwd();old=root/'outputs/release/v24-solution1-c21-013/context';new=root/'outputs/release/v27-s1b/context'
def hashes(base):
 result={}
 for p in sorted(base.rglob('*')):
  assert not p.is_symlink(),str(p.relative_to(base))
  if p.is_file():
   with p.open('rb') as f:result[str(p.relative_to(base))]=hashlib.file_digest(f,'sha256').hexdigest()
 return result
a,b=hashes(old),hashes(new);assert set(a)==set(b)
changed=sorted(k for k in a if a[k]!=b[k]);assert changed==['Dockerfile','release.json'],changed
x,y=(json.loads((p/'release.json').read_text()) for p in [old,new])
assert {k:v for k,v in x.items() if k!='source_sha256'}=={k:v for k,v in y.items() if k!='source_sha256'}
for doc,actual in [(x,a),(y,b)]:
 for name,pin in doc['source_sha256'].items():assert actual[name]==pin,name
 for model,record in doc['models'].items():
  for name,pin in record['files_sha256'].items():assert actual['package/models/'+model+'/'+name]==pin,name
assert {k:v for k,v in x['source_sha256'].items() if k!='Dockerfile'}=={k:v for k,v in y['source_sha256'].items() if k!='Dockerfile'}
old_recipe=(old/'Dockerfile').read_text();recipe=(new/'Dockerfile').read_text();prefix=old_recipe.split('COPY package/',1)[0]
assert recipe.startswith(prefix+'WORKDIR /code\nCOPY package/')
assert 'ln -s' not in recipe and 'FROM --platform=linux/amd64 ${RUNTIME_IMAGE}' in recipe
assert recipe.count('COPY ["Dockerfile", "Dockerfile"]')==1
assert 'chmod 755 /code/predict.sh /code/start_jupyter.sh' in recipe
p=old.parent/'parity.json';parity=json.loads(p.read_text())
assert parity['status']=='PASS' and parity['p50']['identical']==634 and parity['p50']['differences']==[]
assert parity['p30']['production_evidence_pass'] and parity['notebook']['predictions_identical']==317
report={'time':datetime.now().astimezone().isoformat(),'verdict':'GO','scope':'S1b source equality and parity inheritance; not an archive or K4 approval','checker_input':'Direct complete filesystem hashes of original S1 and S1b; source/model pins independently verified','files_checked_each':len(a),'changed_files':changed,'unchanged_files':len(a)-len(changed),'release_sha256':b['release.json'],'dockerfile_sha256':b['Dockerfile'],'all_weights_and_runtime_bytes_identical':True,'dependency_prefix_identical':True,'p50_inherited':634,'p30_inherited':True,'notebook_inherited':317,'qualification_source_commit':x['source_commit']}
out=root/'outputs/handoff/v22/C/v27C-S1b-source.json';out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
