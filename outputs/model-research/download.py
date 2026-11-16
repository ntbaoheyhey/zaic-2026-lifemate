import concurrent.futures,hashlib,json,urllib.request
from pathlib import Path
BASE=Path('outputs/model-research')

def one(repo):
 evidence=BASE/'evidence'/repo.replace('/','--');info=json.loads((evidence/'api.json').read_text());rev=info['sha']
 directory=BASE/repo.split('/')[-1];directory.mkdir(exist_ok=True)
 selected=[x for x in info['siblings'] if x['rfilename'] in ['pytorch_model.bin','model.safetensors','config.json','generation_config.json','preprocessor_config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','added_tokens.json','merges.txt','vocab.json','normalizer.json','README.md','LICENSE']]
 records={}
 for f in selected:
  name=f['rfilename'];p=directory/name
  if not p.exists():
   url='https://huggingface.co/'+repo+'/resolve/'+rev+'/'+name
   with urllib.request.urlopen(url,timeout=60) as response, p.with_suffix(p.suffix+'.part').open('wb') as out:
    while chunk:=response.read(4*1024*1024):out.write(chunk)
   p.with_suffix(p.suffix+'.part').rename(p)
  with p.open('rb') as handle:sha=hashlib.file_digest(handle,'sha256').hexdigest()
  if f.get('lfs') and sha!=f['lfs']['sha256']:raise ValueError('LFS checksum mismatch')
  records[name]=sha
 (directory/'download-manifest.json').write_text(json.dumps({'repo_id':repo,'revision':rev,'files_sha256':records,'source':'pinned upstream; LFS SHA-256 verified'},indent=2)+'\n')
 return {'repo':repo,'files':len(records),'bytes':sum((directory/n).stat().st_size for n in records)}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
 for r in pool.map(one,['openai/whisper-large-v3-turbo','vinai/PhoWhisper-medium']):print(json.dumps(r),flush=True)
